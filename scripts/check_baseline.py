#!/usr/bin/env python3
"""
Tarihsel veri koruması: data/raw/weekly.xlsx ve monthly.xlsx içindeki kilitli
gözlemlerin değişmediğini doğrular.

data/baseline/<tür>.json, kilit tarihine kadarki her satırın her hücresini
(boş hücreler dahil) tutar. Kontrol şunları arar:
  - başlık satırı (sütun adları ve sırası) değişmiş mi,
  - kilitli satırlardan biri silinmiş, araya satır girmiş ya da sırası değişmiş mi,
  - kilitli bir hücrenin değeri değişmiş ya da boş bir hücre doldurulmuş mu,
  - tarihler tekrar ediyor ya da aralarında boşluk var mı (haftalık 7 gün, aylık 1 ay).
Herhangi biri bulunursa çıkış kodu 1'dir; GitHub Actions iş akışı bu durumda durur
ve hiçbir şey commit'lenmez.

Kullanım (repo kök dizininde):
    python scripts/check_baseline.py                    # iki dosyayı da doğrular
    python scripts/check_baseline.py weekly             # yalnızca haftalık
    python scripts/check_baseline.py weekly --lock-through 20-11-2026
        # kilidi bilerek yeniden oluşturur (yalnızca elle; Actions içinde çalışmaz)

Kilit yalnızca bilinçli bir kararla, yerelde yenilenir: örneğin EVDS geçmişi
revize ettiğinde ve yeni dosyayı bilerek yüklediğinizde.
"""
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from xlsx_sheet import Sheet  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BASE = ROOT / "data" / "baseline"

KINDS = {
    "weekly": {"file": RAW / "weekly.xlsx", "date_re": r"\d{2}-\d{2}-\d{4}"},
    "monthly": {"file": RAW / "monthly.xlsx", "date_re": r"\d{4}-\d{2}"},
}


def parse_date(kind, s):
    if kind == "weekly":
        return datetime.strptime(s, "%d-%m-%Y").date()
    y, m = map(int, s.split("-"))
    return date(y, m, 1)


def next_date(kind, d):
    if kind == "weekly":
        return date.fromordinal(d.toordinal() + 7)
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def read(kind):
    """(başlık, [(tarih metni, [değerler])]) — değerlerin ilki tarih metnidir."""
    spec = KINDS[kind]
    sh = Sheet(spec["file"])
    rows = [(vals[0], vals) for _, _, vals in sh.data_rows(spec["date_re"])]
    return sh.header(), rows


def digest(columns, rows):
    blob = json.dumps([columns, rows], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def baseline_path(kind):
    return BASE / f"{kind}.json"


def load_baseline(kind):
    p = baseline_path(kind)
    if not p.exists():
        return None
    b = json.loads(p.read_text(encoding="utf-8"))
    if digest(b["columns"], b["rows"]) != b["sha256"]:
        raise SystemExit(f"{p.relative_to(ROOT)}: özet (sha256) tutmuyor; kilit dosyası elle değiştirilmiş.")
    return b


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    return a == b


def continuity_errors(kind, rows):
    errs = []
    seen = set()
    prev = None
    for t, _ in rows:
        d = parse_date(kind, t)
        if t in seen:
            errs.append(f"tekrarlanan tarih: {t}")
        seen.add(t)
        if prev is not None and d != next_date(kind, prev):
            errs.append(f"tarih sırası/aralığı bozuk: {prev} → {t}")
        prev = d
    return errs


def verify(kind, header=None, rows=None):
    """Hata listesi döndürür (boşsa sorun yok)."""
    b = load_baseline(kind)
    if b is None:
        return [f"{baseline_path(kind).relative_to(ROOT)} yok: önce kilit oluşturulmalı"]
    if header is None:
        header, rows = read(kind)
    errs = []
    if header != b["columns"]:
        errs.append(f"başlık değişmiş: {b['columns']} → {header}")
    errs += continuity_errors(kind, rows)
    if len(rows) < len(b["rows"]):
        errs.append(f"kilitli satır sayısı azalmış: {len(b['rows'])} → {len(rows)}")
    for k, locked in enumerate(b["rows"]):
        if k >= len(rows):
            break
        cur = rows[k][1]
        if cur[0] != locked[0]:
            errs.append(f"{k + 2}. satır: tarih {locked[0]} → {cur[0]} (satır silinmiş ya da araya girmiş)")
            break
        for j, (old, new) in enumerate(zip(locked, cur + [None] * (len(locked) - len(cur)))):
            if not same(old, new):
                col = b["columns"][j] if j < len(b["columns"]) else f"#{j}"
                errs.append(f"{locked[0]} {col}: {old!r} → {new!r}")
    return errs


def lock(kind, through):
    if os.environ.get("GITHUB_ACTIONS"):
        sys.exit("Kilit GitHub Actions içinde yenilenemez; yerelde, bilerek çalıştırın.")
    header, rows = read(kind)
    cut = parse_date(kind, through)
    locked = [vals for t, vals in rows if parse_date(kind, t) <= cut]
    if not locked or locked[-1][0] != through:
        sys.exit(f"{through} tarihli satır bulunamadı.")
    errs = continuity_errors(kind, rows)
    if errs:
        sys.exit("Kilit oluşturulmadı:\n  " + "\n  ".join(errs))
    BASE.mkdir(parents=True, exist_ok=True)
    out = {
        "file": str(KINDS[kind]["file"].relative_to(ROOT)),
        "created": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "locked_through": through,
        "columns": header,
        "rows": locked,
        "sha256": digest(header, locked),
    }
    p = baseline_path(kind)
    # Okunabilir ve git'te satır satır izlenebilir olsun: her gözlem tek satırda
    head = {k: v for k, v in out.items() if k != "rows"}
    lines = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in locked)
    text = json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "rows": [\n' + lines + "\n ]\n}\n"
    json.loads(text)  # biçim doğrulaması
    p.write_text(text, encoding="utf-8")
    print(f"Kilit yazıldı: {p.relative_to(ROOT)} ({len(locked)} satır, {locked[0][0]} → {through})")


def main():
    args = sys.argv[1:]
    kinds = [a for a in args if a in KINDS] or list(KINDS)
    if "--lock-through" in args:
        if len(kinds) != 1:
            sys.exit("--lock-through ile tek bir tür verin: weekly ya da monthly")
        lock(kinds[0], args[args.index("--lock-through") + 1])
        return
    failed = False
    for kind in kinds:
        errs = verify(kind)
        b = load_baseline(kind)
        if errs:
            failed = True
            print(f"HATA {kind}: kilitli tarihsel veri değişmiş ({len(errs)} sorun)")
            for e in errs[:25]:
                print("   ", e)
            if len(errs) > 25:
                print(f"    … ve {len(errs) - 25} sorun daha")
        else:
            print(f"OK {kind}: {len(b['rows'])} kilitli satır değişmemiş (≤ {b['locked_through']})")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
