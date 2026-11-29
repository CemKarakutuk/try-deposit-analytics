"""
EVDS Excel dosyalarını (data/raw/weekly.xlsx, monthly.xlsx) okumak ve yalnızca
yeni satır eklemek / boş hücre doldurmak için küçük, bağımlılıksız yardımcı.

Neden openpyxl değil: openpyxl dosyayı baştan yazar; boş metin hücrelerini ('')
silinmiş hücreye çevirir ve yazı tipi tanımlarını değiştirir. Burada yalnızca
çalışma sayfasının XML'i değişir; stiller, paylaşılan metinler, sütun genişlikleri
ve sayfanın altındaki EVDS açıklama bloğu bayt bayt korunur. Mevcut satırların
XML'ine dokunulmaz (yalnızca açıklama bloğu satır numarası kayar).

Veri bölümü: 1. satır başlık, 2. satırdan itibaren A sütunu tarih olan ardışık
satırlar. İlk boş/tarih olmayan satırda veri biter, altı açıklama bloğudur.
"""
import re
import zipfile
from pathlib import Path

NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
ROW_RE = re.compile(r"<row\b[^>]*?(?:/>|>.*?</row>)", re.S)
CELL_RE = re.compile(r"<c\b[^>]*?(?:/>|>.*?</c>)", re.S)
ATTR_RE = re.compile(r'([\w:]+)="([^"]*)"')


def col_letter(i):
    """0 → A, 20 → U"""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def col_index(ref):
    """'Q1285' → 16"""
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _unescape(s):
    return (s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
             .replace("&apos;", "'").replace("&amp;", "&"))


def _escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _text(fragment):
    """<si>/<is> içindeki tüm <t> düğümlerinin metni"""
    return _unescape("".join(re.findall(r"<t\b[^>]*>(.*?)</t>", fragment, re.S)))


def fmt_number(x):
    """Excel'in sayı yazımı: tam sayılar ondalıksız, diğerleri en kısa kesin gösterim."""
    x = float(x)
    return str(int(x)) if x.is_integer() and abs(x) < 1e15 else repr(x)


class Sheet:
    """Bir xlsx dosyasının ilk çalışma sayfası."""

    def __init__(self, path):
        self.path = Path(path)
        with zipfile.ZipFile(self.path) as z:
            self._infos = z.infolist()
            self._blobs = {i.filename: z.read(i.filename) for i in self._infos}
        self.sheet_name = self._first_sheet()
        self.xml = self._blobs[self.sheet_name].decode("utf-8")
        self.shared = self._shared_strings()
        self._parse()

    # ── okuma ──────────────────────────────────────────────────────────────
    def _first_sheet(self):
        wb = self._blobs["xl/workbook.xml"].decode("utf-8")
        rid = re.search(r"<sheet\b[^>]*\br:id=\"([^\"]+)\"", wb) or re.search(r"<sheet\b[^>]*\bid=\"([^\"]+)\"", wb)
        rels = self._blobs["xl/_rels/workbook.xml.rels"].decode("utf-8")
        for m in re.finditer(r"<Relationship\b[^>]*>", rels):
            a = dict(ATTR_RE.findall(m.group(0)))
            if a.get("Id") == rid.group(1):
                t = a["Target"].lstrip("/")
                return t if t.startswith("xl/") else "xl/" + t
        raise ValueError(f"{self.path.name}: çalışma sayfası bulunamadı")

    def _shared_strings(self):
        raw = self._blobs.get("xl/sharedStrings.xml")
        if raw is None:
            return []
        return [_text(si) for si in re.findall(r"<si>(.*?)</si>|<si/>", raw.decode("utf-8"), re.S)]

    def _parse(self):
        sd0 = self.xml.index("<sheetData")
        sd0 = self.xml.index(">", sd0) + 1
        sd1 = self.xml.index("</sheetData>")
        self._head, self._body, self._tail = self.xml[:sd0], self.xml[sd0:sd1], self.xml[sd1:]
        # Satırları ve aralarındaki boşlukları (satır sonu karakterleri) ayrı tut
        self.rows = []          # [{r, xml}]
        self._gaps = []         # satırdan önceki metin
        pos = 0
        for m in ROW_RE.finditer(self._body):
            self._gaps.append(self._body[pos:m.start()])
            r = int(re.search(r'\br="(\d+)"', m.group(0)).group(1))
            self.rows.append({"r": r, "xml": m.group(0)})
            pos = m.end()
        self._end_gap = self._body[pos:]

    def cells(self, row_xml):
        """{sütun indeksi: (hücre xml, değer)}; boş metin ve değersiz hücre → None"""
        out = {}
        for m in CELL_RE.finditer(row_xml):
            c = m.group(0)
            tag = c[:c.index(">") + 1]
            a = dict(ATTR_RE.findall(tag))
            out[col_index(a["r"])] = (c, self._value(c, a))
        return out

    def _value(self, c, a):
        t = a.get("t", "n")
        if t == "inlineStr":
            m = re.search(r"<is>(.*?)</is>", c, re.S)
            v = _text(m.group(1)) if m else ""
            return v if v.strip() != "" else None
        m = re.search(r"<v>(.*?)</v>", c, re.S)
        if not m:
            return None
        v = m.group(1)
        if t == "s":
            s = self.shared[int(v)]
            return s if s.strip() != "" else None
        if t in ("str", "e"):
            v = _unescape(v)
            return v if v.strip() != "" else None
        if t == "b":
            return bool(int(v))
        x = float(v)
        return int(x) if x.is_integer() and "." not in v and "E" not in v.upper() else x

    def header(self):
        first = self.rows[0]
        cells = self.cells(first["xml"])
        return [cells[i][1] if i in cells else None for i in range(max(cells) + 1)]

    def data_rows(self, date_re):
        """Başlıktan sonraki ardışık tarih satırları: [(liste indeksi, satır no, değerler)]"""
        ncol = len(self.header())
        out = []
        for k, row in enumerate(self.rows[1:], 1):
            cells = self.cells(row["xml"])
            a = cells.get(0, (None, None))[1]
            if not isinstance(a, str) or not re.fullmatch(date_re, a.strip()):
                break
            out.append((k, row["r"], [cells[i][1] if i in cells else None for i in range(ncol)]))
        return out

    def column_styles(self, upto_k, ncol):
        """Her sütun için, en yakın üst sayısal hücrenin stil (ve t) öznitelikleri"""
        styles = {}
        for k in range(upto_k, 0, -1):
            for i, (c, v) in self.cells(self.rows[k]["xml"]).items():
                if i in styles or i >= ncol or not isinstance(v, (int, float)) or isinstance(v, bool):
                    continue
                a = dict(ATTR_RE.findall(c[:c.index(">") + 1]))
                styles[i] = {k2: a[k2] for k2 in ("s", "t") if k2 in a}
            if len(styles) >= ncol - 1:
                break
        return styles

    # ── yazma ──────────────────────────────────────────────────────────────
    @staticmethod
    def _num_cell(ref, x, st):
        attrs = f' r="{ref}"' + (f' s="{st["s"]}"' if "s" in st else "") + (' t="n"' if st.get("t") == "n" else "")
        return f"<c{attrs}><v>{fmt_number(x)}</v></c>"

    @staticmethod
    def _str_cell(ref, s, style=None):
        sa = f' s="{style}"' if style else ""
        return f'<c r="{ref}"{sa} t="inlineStr"><is><t>{_escape(s)}</t></is></c>'

    def set_cells(self, k, values, styles):
        """k. satırdaki boş hücrelere değer yazar. values: {sütun: sayı}. Dolu hücreye yazmaz
        (yalnızca `overwrite` kümesindeki sütunlar hariç; çağıran karar verir)."""
        row = self.rows[k]
        r = row["r"]
        cells = self.cells(row["xml"])
        for i, x in values.items():
            new = self._num_cell(f"{col_letter(i)}{r}", x, styles.get(i, {}))
            if i in cells:
                row["xml"] = row["xml"].replace(cells[i][0], new, 1)
            else:
                # Sütun sırasına göre doğru yere ekle
                later = [j for j in cells if j > i]
                if later:
                    anchor = cells[min(later)][0]
                    row["xml"] = row["xml"].replace(anchor, new + anchor, 1)
                elif row["xml"].endswith("/>"):
                    row["xml"] = row["xml"][:-2] + ">" + new + "</row>"
                else:
                    row["xml"] = row["xml"][:-len("</row>")] + new + "</row>"
            cells = self.cells(row["xml"])

    def insert_rows_after(self, k, new_rows, styles, date_style=None):
        """k. satırdan sonra yeni satırlar ekler; alttaki satırların numaraları kayar.
        new_rows: [(tarih metni, {sütun: sayı})]"""
        n = len(new_rows)
        if not n:
            return
        tmpl = self.rows[k]["xml"]
        open_tag = tmpl[:tmpl.index(">") + 1]
        if open_tag.endswith("/>"):
            open_tag = open_tag[:-2] + ">"
        base_r = self.rows[k]["r"]
        # Alttaki satırları kaydır
        for row in self.rows[k + 1:]:
            old, newr = row["r"], row["r"] + n
            row["xml"] = re.sub(r'(<row\b[^>]*?\br=")%d(")' % old, r"\g<1>%d\g<2>" % newr, row["xml"], count=1)
            row["xml"] = re.sub(r'(<c\b[^>]*?\br="[A-Z]+)%d(")' % old, r"\g<1>%d\g<2>" % newr, row["xml"])
            row["r"] = newr
        gap = self._gaps[k] if k < len(self._gaps) else ""
        added = []
        for j, (date_txt, vals) in enumerate(new_rows, 1):
            r = base_r + j
            tag = re.sub(r'\br="\d+"', f'r="{r}"', open_tag, count=1)
            body = self._str_cell(f"A{r}", date_txt, date_style)
            body += "".join(self._num_cell(f"{col_letter(i)}{r}", x, styles.get(i, {}))
                            for i, x in sorted(vals.items()) if x is not None)
            added.append({"r": r, "xml": tag + body + "</row>"})
        self.rows[k + 1:k + 1] = added
        self._gaps[k + 1:k + 1] = [gap] * n
        # dimension ref="A1:U1404" → son satır
        m = re.search(r'<dimension ref="([A-Z]+\d+):([A-Z]+)(\d+)"', self._head)
        if m:
            self._head = self._head.replace(m.group(0), f'<dimension ref="{m.group(1)}:{m.group(2)}{int(m.group(3)) + n}"', 1)

    def save(self, path=None):
        body = "".join(g + row["xml"] for g, row in zip(self._gaps, self.rows)) + self._end_gap
        xml = (self._head + body + self._tail).encode("utf-8")
        out = Path(path or self.path)
        tmp = out.with_suffix(out.suffix + ".tmp")
        with zipfile.ZipFile(tmp, "w") as z:
            for info in self._infos:
                data = xml if info.filename == self.sheet_name else self._blobs[info.filename]
                z.writestr(info, data, compress_type=info.compress_type)
        tmp.replace(out)
