"""Kainų leidinių PDF -> prekės. Pirma bandoma teksto ištraukimas (pdftotext), jei PDF yra paveikslėlių – OCR (tesseract)."""
import glob, pathlib, re, subprocess, tempfile
from common import PRICE_RE, near_date

LET = re.compile(r"[^\W\d_]")
DATE_RES = [re.compile(r"(20\d{2})[-./](\d{1,2})[-./](\d{1,2})"), re.compile(r"iki\s+(\d{1,2})[-./](\d{1,2})", re.I)]

import shutil

def _run(cmd, timeout=300):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout).stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""

def pdf_text(path, max_pages=60):
    """Tekstas iš PDF: pdftotext (Linux) -> pypdf (Windows be poppler) -> OCR (jei yra tesseract)."""
    txt = ""
    if shutil.which("pdftotext"):
        txt = _run(["pdftotext", "-raw", "-l", str(max_pages), str(path), "-"], 180)
    else:
        try:
            from pypdf import PdfReader
            txt = "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages[:max_pages])
        except Exception as e:
            print("   pypdf klaida:", e)
    if len(LET.findall(txt)) >= 400 or not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return txt, "text"
    out = []
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", "170", "-l", str(max_pages), "-png", str(path), d + "/p"], timeout=900)
        for img in sorted(glob.glob(d + "/p*.png")):
            out.append(_run(["tesseract", img, "stdout", "-l", "lit+eng", "--psm", "6"], 120))
    return "\n".join(out), "ocr"

RANGE_RE = re.compile(r"(20\d{2})\s*[-./ ]\s*(\d{1,2})\s*[-./ ]\s*(\d{1,2})\s*(?:d\.?)?\s*[–—-]\s*(?:(20\d{2})\s*[-./ ]\s*)?(\d{1,2})\s*[-./ ]\s*(\d{1,2})")
UNIT_RE = re.compile(r"(\d{1,3}[.,]\d{2})\s*(?:Eur|EUR|eur|€)\s*/\s*(kg|l|vnt)", re.I)

def valid_range(text, year):
    """-> (nuo, iki) ISO datos arba ('' , '')."""
    head = text[:8000]
    for m in RANGE_RE.finditer(head):
        y1, m1, d1, y2, m2, d2 = m.groups()
        y1 = int(y1); y2i = int(y2) if y2 else y1
        if int(m2) < int(m1) and not y2: y2i += 1
        if 1 <= int(m1) <= 12 and 1 <= int(m2) <= 12 and 1 <= int(d1) <= 31 and 1 <= int(d2) <= 31:
            return "%04d-%02d-%02d" % (y1, int(m1), int(d1)), "%04d-%02d-%02d" % (y2i, int(m2), int(d2))
    best = ""
    for m in DATE_RES[0].finditer(head):
        best = max(best, "%04d-%02d-%02d" % tuple(map(int, m.groups())))
    if not best:
        for m in DATE_RES[1].finditer(head):
            mo, d = int(m.group(1)), int(m.group(2))
            if 1 <= mo <= 12 and 1 <= d <= 31:
                try: best = max(best, near_date(mo, d).isoformat() if year == datetime.date.today().year else "%04d-%02d-%02d" % (year, mo, d))
                except ValueError: pass
    return "", best

def valid_until(text, year):
    return valid_range(text, year)[1]

JUNK = re.compile(r"vnt\.\s*=|lidl\s*plus|nuopirmadienio|remiantis|nuolaida|prekių kiekis|galioja|www\.|\bkaina\b|kaina perkant|pasiūlymas|^[/*\d\W]|=\s*/|€\s*/|\bišpardav|verta[.!]|sutaupyk|darbo laikas|iki pat kalėd|pažymėtoms|netaikoma|informacija-klientui|parduodama ir|neljapäev|kuni\b|^(arba|su|ir|bei)\s|pasilepinti|džiuginanti kaina|sukurti mėgautis|nevartoti", re.I)
NOISE = re.compile(r"\s*(Ieškoti šaldytuve|NAUJA!|NAUJIENA!?|\bTIK\b|\bH\b|\bIKI\b(?= -)|Įvairių rūšių|\(\s*\))\s*")

def clean(n):
    n = NOISE.sub(" ", n)
    n = re.sub(r"\s+", " ", n).strip(" ,;-–")
    return n

def good_name(n, minw=2):
    words = [w for w in re.findall(r"[^\W\d_]{3,}", n) if w.lower() not in ("vnt", "rink", "pak", "kaina")]
    return len(words) >= minw and not JUNK.search(n)

def parse_text(text, year=None):
    """Eilutė su kaina -> pavadinimas iš tos eilutės arba iš 1-3 ankstesnių.
    Kaina už kg/l (pvz. '3,99 Eur/kg') išsaugoma kaip prekė '<vardas> 1 kg'. Pagrindinė kaina - mažiausia ne-vieneto kaina."""
    import datetime
    year = year or datetime.date.today().year
    frm, until = valid_range(text, year)
    text = "\n".join(x for x in text.splitlines() if not re.search(r"viewBox|xmlns|<path|<svg|\{|\}", x))
    text = re.sub(r"</?[a-zA-Z][^>]*>", " ", text)
    items, prev = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line: continue
        if RANGE_RE.search(line) or re.search(r"galioja|pasiūlymai galioja", line, re.I): continue
        units = UNIT_RE.findall(line)
        plain = UNIT_RE.sub(" ", line)
        prices = PRICE_RE.findall(plain)
        words = PRICE_RE.sub("", plain).strip(" -–€*:;")
        if prices or units:
            name = words if len(LET.findall(words)) >= 4 else " ".join(prev[-3:])
            if prev and len(LET.findall(words)) >= 4 and len(words) < 14: name = " ".join(prev[-3:] + [words])
            name = re.sub(r"\s+", " ", name).strip()
            if len(name) >= 4:
                for p, u in units:
                    u = u.lower(); pv = round(float(p.replace(",", ".")), 2)
                    if u in ("kg", "l") and 0.05 < pv < 300 and not re.search(r"\b1\s*(kg|l)\b", name, re.I):
                        items.append((f"{name[:110]} 1 {u}", pv, until, frm, None))
                if prices:
                    price = min(float(p.replace(",", ".")) for p in prices)
                    if 0.05 < price < 300: items.append((name[:120], round(price, 2), until, frm, None))
            prev = []
        elif len(LET.findall(line)) >= 3:
            prev.append(line); prev = prev[-3:]
    return list(dict.fromkeys(x for x in items if good_name(x[0])))

def parse_pdf(path, year=None, store=None):
    if store == "Lidl" and shutil.which("pdftotext"):
        try:
            import lidl
            res = lidl.parse(path)
            if len(res) >= 15: return res, "bbox"
        except Exception as e:
            print("   lidl bbox klaida:", e)
    text, mode = pdf_text(path)
    return parse_text(text, year), mode


IP_PAT = re.compile(r"(?:(-\d{1,2})\s?%\s+|TIK\s+)?(\d{1,3},\d{2})(?:\s+(\d{1,3},\d{2}))?\s+(?=[A-ZĄČĘĖĮŠŲŪŽ])")
UNIT_PAREN = re.compile(r"\(\d[\d,.]*\s*€\s*/\s*(?:kg|l|vnt\.?)\)")
UNIT_TOK = re.compile(r"^(.*?\b\d+(?:[.,]\d+)?\s?(?:g|kg|ml|l|vnt\.?|rit\.?)(?![\wąčęėįšųūž]))")

def is_ipaper_text(text):
    return len(IP_PAT.findall(text)) >= 5 and "€ / " in text

IP_ITEM = re.compile(r"(?:(-\d{1,2})\s?%\s+|TIK\s+)?(\d{1,3},\d{2})(?:\s+(\d{1,3},\d{2}))?\s+(?P<name>[A-ZĄČĘĖĮŠŲŪŽ](?:(?!-\d{1,2}\s?%|\bTIK\b|\d,\d{2} )[^€]){3,110}?(?<![\w,.])(?:(?P<k>\d+)\s?[x×]\s?)?(?P<q>\d+(?:[.,]\d+)?)\s?(?P<u>kg|g|ml|l|vnt\.?))(?:\s*\([^()€]{1,30}\))?\s*\((?P<up>\d{1,4},\d{2})\s*€\s*/\s*(?P<uu>kg|l|vnt\.?)\)")

def parse_ipaper(text, year=None):
    """iPaper SEO tekstas: '-35% 1,29 1,99 Pavadinimas, 500 g (2,58 € / kg)' -> (vardas, akcijos kaina, iki, nuo).
    Tekste kainos ir pavadinimai dažnai susimaišo (dvi kainos iš eilės, po jų du pavadinimai), todėl imamos tik poros, kurias patvirtina
    vieneto kaina: 1,29 = 0,5 kg × 2,58 €. Be patikros „Virtas jautienos liežuvis, 1 kg“ (18,99 €) gaudavo gretimos prekės 2,99 €."""
    import datetime
    year = year or datetime.date.today().year
    frm, until = valid_range(text, year)
    text = re.sub(r"</?[a-zA-Z][^>]*>", " ", text)
    text = re.sub(r"\s+", " ", text); out = []
    for m in IP_ITEM.finditer(text):
        name, f = m.group("name"), lambda x: float(x.replace(",", "."))
        p, old, u = f(m.group(2)), f(m.group(3)) if m.group(3) else None, m.group("u").rstrip(".")
        if re.search(r"\d,\d{2}\s*$", text[:m.start()]): continue      # kelios kainos iš eilės – ir pavadinimai greičiausiai susimaišę
        if (u in ("g", "kg")) != (m.group("uu") == "kg") or (u in ("ml", "l")) != (m.group("uu") == "l"): continue
        q = f(m.group("q")) * int(m.group("k") or 1) / (1000 if u in ("g", "ml") else 1)
        if not q or abs(q * f(m.group("up")) - p) > max(0.015, p * 0.015): continue
        if old is not None and old <= p: old = None
        if good_name(name, 1) and 0.05 < p < 500: out.append((clean(name)[:120], round(p, 2), until, frm, old))
    return list(dict.fromkeys(out))


LT_MONTHS = {"sausio":1,"vasario":2,"kovo":3,"balandžio":4,"gegužės":5,"birželio":6,"liepos":7,"rugpjūčio":8,"rugsėjo":9,"spalio":10,"lapkričio":11,"gruodžio":12}
LT_RANGE = re.compile(r"(20\d{2})\s*m\.?\s*(" + "|".join(LT_MONTHS) + r")\s+(\d{1,2})\s*[–-]\s*(?:(" + "|".join(LT_MONTHS) + r")\s+)?(\d{1,2})")

def lt_range(text):
    m = LT_RANGE.search(text)
    if not m: return "", ""
    y, m1, d1, m2, d2 = m.groups()
    a, b = LT_MONTHS[m1], LT_MONTHS[m2] if m2 else LT_MONTHS[m1]
    y = int(y); yb = y + 1 if b < a else y
    return "%04d-%02d-%02d" % (y, a, int(d1)), "%04d-%02d-%02d" % (yb, b, int(d2))

_UN = r"(?:g|kg|ml|l|vnt\.?)"
MX_REC = re.compile(r"(?P<name>[^€]{4,220}?\b\d+(?:[.,]\d+)?\s?" + _UN + r"(?![\wąčęėįšųūž])(?:\s*[,;]?\s*sveriamas,?\s*1 kg)?)\s*(?:1 (?:kg|l) [–≤≤-]+ (?P<unit>\d+,\d{2}) €\s*)?(?P<e>\d{1,3}) (?P<c>\d{1,2}) €(?:\s+(?P<reg>\d+,\d{2}) €)?")
MX_LEAD = re.compile(r"^(?:(?:Kai pigu – Kalėdos be ribų|SALDUMYNŲ IR UŽKANDŽIŲ DIENOS|GARDŪS GAMINIAI, sukurti mėgautis|Šventinis skonis\. Džiuginanti kaina\.|-\d+\s?%|Iki \d+ kg|Perkant \d+ ar daugiau|\d+ vnt\.|ĮPRASTA KAINA|PIGIAUSIAS\* PASIRINKIMAS MAXIMOJE|KASDIEN PIGIAU! Sunku patikėti, lengva palyginti!|NAUJIENA!?|\*+)\s*)+")
MX_CUT = re.compile(r"^.*(?:Page number \d+|Page \d+|MAXIMA\.|MAXIMOJE|Lietuva“|Vilnius\.|\d+-\d+ / \d+|\.\.\.)\s+", re.S)

def _qty_kg(name):
    """Paskutinis kiekis pavadinime kg/l („2 × 500 ml“ -> 1.0)."""
    ms = list(re.finditer(r"(?:(\d+)\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s?(kg|g|ml|l)(?![\wąčęėįšųūž])", name))
    if not ms: return None
    m = ms[-1]; q = float(m.group(2).replace(",", ".")) * (int(m.group(1)) if m.group(1) else 1)
    return q / 1000 if m.group(3) in ("g", "ml") else q

def _mx_fix(p, e, c, name, unit, old):
    """Kalėdų leidinyje stambi kaina kartais perskaitoma atvirkščiai: „99 39 €“ = 39,99 €, „89 9 €“ = 9,89 €.
    Teisingą variantą renkamės pagal kainą už kg/l × kiekį (arba seną kainą)."""
    alt = round(int(c) + int(e) / 100, 2) if len(e) == 2 else None
    if len(c) == 1 and alt is None: return p
    if alt is None or alt == p: return p
    q = _qty_kg(name); u = float(unit.replace(",", ".")) if unit else None
    if q and u:
        return min((p, alt), key=lambda x: abs(x - q * u))
    if old: return alt if alt < old and (p >= old or p < old * 0.3) else p
    return alt if len(c) == 1 or p >= 50 else p

def is_maxima_text(text):
    return len(MX_REC.findall(re.sub(r"\s+", " ", text))) >= 5 and "ĮPRASTA KAINA" in text

def parse_maxima(text, year=None):
    """Maxima iPaper: 'Pavadinimas, 500 g [1 kg – 2,98 €] 1 49 € 2,19 € -31 %' -> kaina 1,49 (centai atskirti tarpu)."""
    frm, until = lt_range(text)
    if not until: frm, until = valid_range(text, year or 2026)
    t = re.sub(r"</?[a-zA-Z][^>]*>", " ", text).replace("&#215;", "×")
    t = re.sub(r"\s+", " ", t); out = []
    for m in MX_REC.finditer(t):
        n = MX_CUT.sub("", m.group("name")).strip()
        n = MX_LEAD.sub("", n).strip(" ,;")
        n = n.replace("**", "").strip()
        p = round(int(m.group("e")) + int(m.group("c")) / 100, 2)
        old = float(m.group("reg").replace(",", ".")) if m.group("reg") else None
        p = _mx_fix(p, m.group("e"), m.group("c"), n, m.group("unit"), old)
        if old is not None and old <= p: old = None
        if good_name(n, 1) and 0.05 < p < 500: out.append((clean(n)[:120], p, until, frm, old))
    return list(dict.fromkeys(out))
