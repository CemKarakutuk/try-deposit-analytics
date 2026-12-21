#!/usr/bin/env python3
"""
TCMB EVDS API'sinden yeni gözlemleri çeker ve data/raw/weekly.xlsx ya da
data/raw/monthly.xlsx dosyasının sonuna ekler. Yalnızca ekleme yapar:

  - Kilitli tarihsel satırlara (data/baseline/<tür>.json) hiçbir koşulda dokunulmaz;
    boş hücreler de boş kalır. İşlemden önce ve sonra scripts/check_baseline.py
    kontrolü çalışır.
  - Kilit tarihinden sonraki "açık" satırlarda yalnızca boş hücreler doldurulur
    (yayın gecikmesi nedeniyle sonradan açıklanan veriler). Haftalık dosyada satır
    tamamlanana kadar kur sütunları da EVDS'nin hafta ortalamasıyla güncellenir;
    böylece yarım haftalık kur ortalaması kalıcı olmaz. Bütün sütunları dolan satır
    bir daha değişmez.
  - Yeni satır yalnızca bitmiş dönemler için eklenir (cuması geçmiş hafta, bitmiş ay).
  - KKM sona erdiği için hiçbir kaynaktan çekilmez; yeni haftalık satırlarda Q sütununa 0 yazılır.
  - Arşiv yeniden indirilmez: istek, açık satırların başlangıcından birkaç dönem öncesinden
    başlar. Bu örtüşme yalnızca doğrulama içindir: EVDS'nin döndürdüğü değerler kilitli
    satırlarla karşılaştırılır; sistematik fark (yanlış kod, birim, toplama ya da tarih
    kayması) varsa hiçbir şey yazılmadan çıkılır.
    On binde birden küçük farklar EVDS revizyonu sayılır: uyarı yazılır, kilitli değerler
    korunur ve güncelleme sürer (REV_TOL).

Seriler ve EVDS meta verisi (evds3.tcmb.gov.tr, 30.11.2026 itibarıyla doğrulandı):
  weekly   TP.TRYTAS.MT01–06   TL tasarruf mevduatı faizi, akım, %    haftalık (cuma), ortalama
           TP.DK.{USD,EUR,GBP}.{A,S}.YTL  döviz alış/satış, TL          günlük → haftalık ortalama
           TP.HPBITABLO2.2/.3/.6/.4/.5/.7/.8  yurt içi yerleşik mevduatı,
                               bin TL                                 haftalık (cuma), dönem sonu
  monthly  seri kodları monthly.xlsx başlığından okunur (TÜFE, Yİ-ÜFE: ortalama; politika faizi: dönem sonu)

API anahtarı EVDS_API_KEY ortam değişkeninden okunur (GitHub: repo secret). Anahtar
hiçbir dosyaya ya da çıktıya yazılmaz.

Kullanım (repo kök dizininde):
    python scripts/evds_update.py weekly
    python scripts/evds_update.py monthly
    python scripts/evds_update.py weekly --dry-run     # yazmadan, yapılacakları gösterir
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_baseline as cb  # noqa: E402
from xlsx_sheet import Sheet  # noqa: E402

BASE_URL = "https://evds3.tcmb.gov.tr/igmevdsms-dis/"
WEEKLY_FREQ, MONTHLY_FREQ = 3, 5
OVERLAP = {"weekly": 8, "monthly": 3}         # doğrulama için geriye bakılan dönem sayısı
REL_TOL = 1e-6
# Örtüşme doğrulamasında bu orandan küçük farklar EVDS revizyonu sayılır (ör. TCMB'nin mevduat
# stokunu yüz binde birkaç düzeltmesi): kilitli değerler korunur, güncelleme sürer. Kod, birim,
# toplama yöntemi ya da tarih kayması bundan çok büyük fark yaratır ve yine durdurur.
REV_TOL = 1e-4

RATES = [f"TP.TRYTAS.MT0{i}" for i in range(1, 7)]
FX = [f"TP.DK.{c}.{s}.YTL" for c in ("USD", "EUR", "GBP") for s in ("A", "S")]
DEPOSITS = ["TP.HPBITABLO2.2", "TP.HPBITABLO2.3", "TP.HPBITABLO2.6",
            "TP.HPBITABLO2.4", "TP.HPBITABLO2.5", "TP.HPBITABLO2.7", "TP.HPBITABLO2.8"]
KKM_COL = "KKM"
# Sütun sırası (B–U) dosyadakiyle birebir aynı olmalı
WEEKLY_HEADER = (["Tarih"] + [c.replace(".", "_") for c in RATES + FX + DEPOSITS[:3]]
                 + [KKM_COL] + [c.replace(".", "_") for c in DEPOSITS[3:]])
WEEKLY_GROUPS = [(RATES, "avg"), (FX, "avg"), (DEPOSITS, "last")]
# Aylık: EVDS varsayılan toplama yöntemleri (dönem sonu olanlar); diğerleri ortalama
MONTHLY_AGG = {"TP.BISPOLFAIZ.TUR": "last"}


def today():
    t = os.environ.get("EVDS_TODAY")          # yalnızca test için
    return date.fromisoformat(t) if t else date.today()


def col(code):
    return code.replace(".", "_")


# ── API ──────────────────────────────────────────────────────────────────
def api_key():
    k = os.environ.get("EVDS_API_KEY", "").strip()
    if not k:
        sys.exit("EVDS_API_KEY tanımlı değil (GitHub: Settings → Secrets and variables → Actions).")
    return k


class SeriesRejected(Exception):
    """EVDS isteği reddetti (HTTP 400/404): seri kodu ya da parametre geçersiz; tekrar denemek işe yaramaz."""


def http_get(url, key, retries=4):
    req = urllib.request.Request(url, headers={"key": key, "User-Agent": "evds-data-update/1.0"})
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit(f"EVDS isteği reddedildi (HTTP {e.code}); API anahtarını kontrol edin.")
            if e.code in (400, 404):
                raise SeriesRejected(f"HTTP {e.code}")
            err = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError) as e:
            err = str(getattr(e, "reason", e))
        if attempt == retries:
            sys.exit(f"EVDS'ye ulaşılamadı ({err}); hiçbir dosya değiştirilmedi.")
        time.sleep(5 * attempt)


def fetch(codes, aggs, start, end, key, frequency):
    q = (f"series={'-'.join(codes)}&startDate={start:%d-%m-%Y}&endDate={end:%d-%m-%Y}"
         f"&type=json&frequency={frequency}"
         f"&aggregationTypes={'-'.join(aggs)}&formulas={'-'.join(['0'] * len(codes))}")
    body = http_get(BASE_URL + q, key)
    try:
        items = json.loads(body).get("items")
    except (ValueError, AttributeError):
        sys.exit(f"EVDS yanıtı JSON değil: {body[:160]!r}")
    if items is None:
        sys.exit(f"EVDS yanıtında 'items' yok: {', '.join(codes)}")
    return items


def num(v):
    if v is None:
        return None
    s = str(v).strip().replace(",", ".") if isinstance(v, str) else v
    if s in ("", "null", "None", "ND", "-"):
        return None
    try:
        x = float(s)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def friday(d):
    """Pazartesi–pazar haftasının cuması (EVDS haftalık serileri cuma tarihlidir)."""
    return d + timedelta(days=4 - d.weekday())


def week_key(t):
    return friday(datetime.strptime(t.strip(), "%d-%m-%Y").date())


def month_key(t):
    y, m = t.strip().split("-")[:2]
    return date(int(y), int(m), 1)


def collect(items, codes, keyfn, into, conflicts):
    for it in items:
        t = it.get("Tarih")
        if not t:
            continue
        try:
            k = keyfn(t)
        except ValueError:
            sys.exit(f"EVDS beklenmeyen tarih biçimi döndürdü: {t!r} ({', '.join(codes)})")
        row = into.setdefault(k, {})
        for c in codes:
            v = num(it.get(col(c)))
            if v is None:
                continue
            if col(c) in row and abs(row[col(c)] - v) > REL_TOL * max(1, abs(v)):
                conflicts.append(f"{k} {c}: {row[col(c)]} / {v}")
            row[col(c)] = v


# ── Ana akış ─────────────────────────────────────────────────────────────
def series_codes_from_sheet(sh, header):
    """monthly.xlsx: kodlar dosyanın 'Seri Açıklamaları' bloğundan (noktalı biçim) okunur."""
    dotted = set()
    for row in sh.rows:
        cells = sh.cells(row["xml"])
        a = cells.get(0, (None, None))[1]
        if isinstance(a, str) and a.startswith("TP.") and " " not in a:
            dotted.add(a.strip())
    codes = []
    for h in header[1:]:
        match = [d for d in dotted if col(d) == h]
        if len(match) != 1:
            sys.exit(f"{h}: seri kodu dosyanın açıklama bloğunda bulunamadı.")
        codes.append(match[0])
    return codes


def main():
    args = sys.argv[1:]
    kind = next((a for a in args if a in cb.KINDS), None)
    if not kind:
        sys.exit("Kullanım: python scripts/evds_update.py weekly|monthly [--dry-run]")
    dry = "--dry-run" in args
    spec = cb.KINDS[kind]
    path = spec["file"]
    rel = path.relative_to(cb.ROOT)

    # 1) Önce mevcut dosya kilide uyuyor mu?
    errs = cb.verify(kind)
    if errs:
        print(f"{rel}: kilitli tarihsel veri zaten değişmiş; güncelleme yapılmadı.")
        for e in errs[:15]:
            print("   ", e)
        sys.exit(1)
    base = cb.load_baseline(kind)
    lock_d = cb.parse_date(kind, base["locked_through"])

    sh = Sheet(path)
    header = sh.header()
    if kind == "weekly":
        if header != WEEKLY_HEADER:
            sys.exit(f"{rel}: sütunlar beklenen sırada değil.\n  beklenen: {WEEKLY_HEADER}\n  dosyada:  {header}")
        groups, freq, keyfn = WEEKLY_GROUPS, WEEKLY_FREQ, week_key
        fmt = lambda d: d.strftime("%d-%m-%Y")  # noqa: E731
    else:
        codes = series_codes_from_sheet(sh, header)
        groups = [([c], MONTHLY_AGG.get(c, "avg")) for c in codes]
        freq, keyfn = MONTHLY_FREQ, month_key
        fmt = lambda d: d.strftime("%Y-%m")  # noqa: E731

    rows = sh.data_rows(spec["date_re"])
    if not rows:
        sys.exit(f"{rel}: veri satırı bulunamadı.")
    dates = [cb.parse_date(kind, vals[0]) for _, _, vals in rows]
    col_of = {h: i for i, h in enumerate(header)}
    api_cols = [col(c) for g, _ in groups for c in g]
    fx_cols = {col(c) for c in FX} if kind == "weekly" else set()
    zero_cols = {KKM_COL} if kind == "weekly" else set()
    expected = [h for h in header[1:]]

    # 2) Hangi dönemler gerekli?
    now = today()
    open_idx = [k for k, d in enumerate(dates) if d > lock_d]
    if kind == "weekly":
        last_closed = friday(now) - timedelta(days=7) if now <= friday(now) else friday(now)
    else:
        last_closed = date(now.year - (now.month == 1), (now.month - 2) % 12 + 1, 1)
    first_needed = dates[open_idx[0]] if open_idx else cb.next_date(kind, dates[-1])
    start = first_needed
    for _ in range(OVERLAP[kind]):
        start = date.fromordinal(start.toordinal() - 7) if kind == "weekly" else \
            date(start.year - (start.month == 1), (start.month - 2) % 12 + 1, 1)

    if first_needed > last_closed and not open_idx:
        print(f"{rel}: eklenecek bitmiş dönem yok (son satır {fmt(dates[-1])}).")
        return

    # 3) EVDS
    key = api_key()
    api, conflicts, rejected = {}, [], []
    for codes, agg in groups:
        print(f"EVDS: {', '.join(codes)} ({fmt(start)} → {now:%d-%m-%Y})")
        try:
            items = fetch(codes, [agg] * len(codes), start, now, key, freq)
        except SeriesRejected as e:
            # Tek bir seri grubu reddedilirse diğerleri yine güncellenir; bu grubun hücreleri boş
            # kalır ve sonraki çalıştırmada doldurulur. GitHub'da sarı uyarı olarak görünür.
            rejected.append(codes)
            print(f"::warning::EVDS {', '.join(codes)} isteğini reddetti ({e}); bu seriler bu çalıştırmada "
                  "atlandı. Seri kodu değişmiş olabilir, EVDS'de kontrol edin.")
            continue
        collect(items, codes, keyfn, api, conflicts)
    if rejected and len(rejected) == len(groups):
        sys.exit("EVDS tüm istekleri reddetti (HTTP 400/404); hiçbir dosya değiştirilmedi.")
    if conflicts:
        sys.exit("EVDS aynı dönem için birden çok farklı değer döndürdü (beklenmeyen frekans/tarih):\n  "
                 + "\n  ".join(conflicts[:10]))

    # 4) Örtüşen kilitli satırlarla doğrulama
    stats = {}
    for k, d in enumerate(dates):
        if d < start or d > lock_d or d not in api:
            continue
        vals = rows[k][2]
        for c in api_cols:
            old, new = vals[col_of[c]], api[d].get(c)
            if not isinstance(old, (int, float)) or new is None:
                continue
            s = stats.setdefault(c, [0, 0, [], 0])   # [ortak, farklı, örnekler, büyük fark]
            s[0] += 1
            diff = abs(old - new)
            if diff > REL_TOL * max(1.0, abs(old)):
                s[1] += 1
                s[2].append(f"{fmt(d)}: dosya {old} / EVDS {new}")
                if diff > REV_TOL * max(1.0, abs(old)):
                    s[3] += 1
    bad = {c: s for c, s in stats.items() if s[0] >= 3 and s[3] / s[0] > 0.5}
    for c, s in stats.items():
        if s[1] and c not in bad:
            print(f"  ! {c}: {s[1]}/{s[0]} örtüşen gözlemde EVDS revizyonu var; kilitli değerler korunuyor "
                  f"({'; '.join(s[2][:3])})")
    if bad:
        sys.exit("EVDS değerleri kilitli geçmişle sistematik olarak uyuşmuyor (kod, birim, toplama "
                 "yöntemi ya da tarih etiketi değişmiş olabilir). Hiçbir şey yazılmadı:\n  "
                 + "\n  ".join(f"{c}: {s[3]}/{s[0]} büyük fark, ör. {s[2][0]}" for c, s in bad.items()))
    missing_overlap = [c for c in api_cols if c not in stats]
    if missing_overlap:
        print(f"  ! Doğrulanamayan sütunlar (örtüşen dönemde ortak gözlem yok): {', '.join(missing_overlap)}")

    # 5) Değişiklik planı
    styles = sh.column_styles(rows[-1][0], len(header))
    changes = []                              # açık satırlar: (liste indeksi, {sütun: değer})
    log = []
    for k in open_idx:
        d, vals = dates[k], rows[k][2]
        incomplete = any(vals[col_of[c]] is None for c in expected)
        upd = {}
        for c in expected:
            i, old = col_of[c], vals[col_of[c]]
            new = 0 if c in zero_cols else api.get(d, {}).get(c)
            if new is None:
                continue
            if old is None:
                upd[i] = new
            elif c in fx_cols and incomplete and abs(old - new) > REL_TOL * max(1.0, abs(old)):
                upd[i] = new                  # yarım haftalık kur ortalaması → hafta ortalaması
                log.append(f"  {fmt(d)} {c}: {old} → {new} (hafta tamamlandı)")
        if upd:
            changes.append((rows[k][0], upd))
            log.append(f"  {fmt(d)}: {len(upd)} hücre dolduruldu ({', '.join(header[i] for i in sorted(upd))})")

    new_rows = []
    d = cb.next_date(kind, dates[-1])
    while d <= last_closed:
        vals = {col_of[c]: api.get(d, {}).get(c) for c in api_cols}
        vals.update({col_of[c]: 0 for c in zero_cols})
        new_rows.append((d, vals))
        d = cb.next_date(kind, d)
    # Sondaki, EVDS'de henüz hiç verisi olmayan dönemler sonraki çalıştırmaya bırakılır
    anchor = fx_cols or set(api_cols)
    while new_rows and not any(new_rows[-1][1].get(col_of[c]) is not None for c in anchor):
        log.append(f"  {fmt(new_rows[-1][0])}: EVDS'de henüz veri yok, eklenmedi")
        new_rows.pop()
    for d, vals in new_rows:
        filled = [header[i] for i, v in vals.items() if v is not None]
        log.append(f"  + {fmt(d)}: {len(filled)}/{len(expected)} sütun")

    print("\n".join(log) if log else "  Değişiklik yok.")
    if not changes and not new_rows:
        print(f"{rel}: güncel, değişiklik yok.")
        return
    if dry:
        print("(--dry-run: dosya yazılmadı)")
        return

    # 6) Yaz (önce geçici dosyaya), sonra doğrula
    for k, upd in changes:
        sh.set_cells(k, upd, styles)
    date_style = None
    sh.insert_rows_after(rows[-1][0], [(fmt(d), v) for d, v in new_rows], styles, date_style)
    tmp = path.with_name(path.stem + ".new.xlsx")
    sh.save(tmp)
    try:
        check = Sheet(tmp)
        after = check.data_rows(spec["date_re"])
        new_header = check.header()
        err = cb.verify(kind, new_header, [(v[0], v) for _, _, v in after])
        # Açık satırlar: yalnızca boş hücre doldurulmuş ya da tamamlanmamış satırda kur güncellenmiş olmalı
        for k in open_idx:
            before, now_vals = rows[k][2], after[k][2]
            incomplete = any(before[col_of[c]] is None for c in expected)
            for c in header:
                i = col_of[c]
                if before[i] is not None and not cb.same(before[i], now_vals[i]) and not (c in fx_cols and incomplete):
                    err.append(f"açık satır {before[0]} {c}: dolu hücre değişmiş")
        if len(after) != len(rows) + len(new_rows):
            err.append(f"satır sayısı beklenmiyor: {len(rows)} + {len(new_rows)} ≠ {len(after)}")
        if err:
            sys.exit("Yazılan dosya doğrulamadan geçmedi; orijinal dosya korunuyor:\n  " + "\n  ".join(err[:15]))
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink()
    print(f"Yazıldı: {rel} ({len(changes)} açık satır tamamlandı, {len(new_rows)} yeni satır)")


if __name__ == "__main__":
    main()
