"""Biedronka: kainos skelbiamos tik leidinio puslapių paveikslėliuose (biedronka.pl/pl/gazetki).
Atpažįstame (OCR, lenkų k.):
  * baltą tekstą ant spalvoto fono – prekių pavadinimai („WSZYSTKIE MAJONEZY WINIARY“) ir dienų juostos („WTOREK 15.12“);
  * geltonas akcijos lenteles – „2+2 GRATIS“, „DRUGI ZA 1 zł“, „50% TANIEJ“ arba kaina „4,99“.
Lentelė priskiriama artimiausiam pavadinimui dešinėje/viršuje, galiojimas – artimiausiai dienų juostai virš jos."""
import io, re, subprocess, datetime
import numpy as np
from PIL import Image

DAYS = r"PONIEDZIA[ŁL]|WTOR[EK]|[ŚS]ROD|CZWART|PI[ĄA]T[EK]|SOBOT|NIEDZIEL"
DATE_RX = re.compile(r"(\d{1,2})\.(\d{1,2})(?:[^\d]{1,14}?(\d{1,2})\.(\d{1,2}))?")
NOISE = re.compile(r"^(MOJ[AĄ]|Z KART|LUB APK|MIESZAJ|DOWOLNIE|LIMIT|CENA|\*|RABAT)", re.I)


def _tsv(img, psm="11"):
    b = io.BytesIO(); img.save(b, "PNG")
    out = subprocess.run(["tesseract", "stdin", "stdout", "-l", "pol", "--psm", psm, "tsv"], input=b.getvalue(), capture_output=True, timeout=180).stdout.decode("utf-8", "replace")
    words = []
    for ln in out.splitlines()[1:]:
        p = ln.split("\t")
        if len(p) < 12 or not p[11].strip() or float(p[10]) < 40: continue
        words.append(dict(b=int(p[2]), par=int(p[3]), ln=int(p[4]), x=int(p[6]), y=int(p[7]), w=int(p[8]), h=int(p[9]), t=p[11].strip()))
    lines = {}
    for w in words: lines.setdefault((w["b"], w["par"], w["ln"]), []).append(w)
    res = []
    for ws in lines.values():
        ws.sort(key=lambda w: w["x"])
        res.append(dict(t=" ".join(w["t"] for w in ws), x0=min(w["x"] for w in ws), y0=min(w["y"] for w in ws),
                        x1=max(w["x"] + w["w"] for w in ws), y1=max(w["y"] + w["h"] for w in ws), h=max(w["h"] for w in ws)))
    return res


def _ocr(img, psm="6"):
    b = io.BytesIO(); img.save(b, "PNG")
    return " ".join(subprocess.run(["tesseract", "stdin", "stdout", "-l", "pol", "--psm", psm], input=b.getvalue(), capture_output=True, timeout=120).stdout.decode("utf-8", "replace").split())


def _date(s, year):
    m = DATE_RX.search(s)
    if not m: return "", ""
    d1, m1 = int(m.group(1)), int(m.group(2)); d2, m2 = (int(m.group(3)), int(m.group(4))) if m.group(3) else (d1, m1)
    try:
        a = datetime.date(year, m1, d1); b = datetime.date(year + (m2 < m1), m2, d2)
        return a.isoformat(), b.isoformat()
    except ValueError:
        return "", ""


def _deal(t):
    """Geltonos lentelės tekstas -> (kaina, akcija lietuviškai)."""
    u = t.upper().replace("|", "1").replace("O", "0") if re.search(r"\d", t) else t.upper()
    u = re.sub(r"(?<=\+)\s*[\]\[lIi!\)]", "1", re.sub(r"[\]\[lIi!]\s*(?=\+)", "1", u))
    m = re.search(r"(\d)\s*\+\s*(\d)\s*GRAT", u)
    if m: return None, f"{m.group(1)}+{m.group(2)} gratis"
    m = re.search(r"DRUGI\s*ZA\s*(\d+(?:[,.]\d{2})?)\s*Z", u)
    if m or re.search(r"DRUGI\s*ZA\s*1?\s*Z[ŁL]", u): return None, f"antra prekė už {m.group(1) if m else '1'} zł"
    m = re.search(r"(\d{1,2})\s*%\s*TANIEJ", u)
    if m: return None, ("antra prekė " if "DRUGI" in u else "") + f"−{m.group(1)} %"
    m = re.search(r"(?<![\d,])(\d{1,3})[,.](\d{2})(?![\d])", t)
    if m: return int(m.group(1)) + int(m.group(2)) / 100, ""
    return None, None


def _digits(mask, psm="7"):
    from scipy import ndimage
    pad = Image.new("L", (mask.shape[1] + 40, mask.shape[0] + 40), 255)
    pad.paste(Image.fromarray(np.where(mask, 0, 255).astype("uint8")), (20, 20))
    pad = pad.resize((max(1, pad.width * 120 // pad.height), 120))
    b = io.BytesIO(); pad.save(b, "PNG")
    return re.sub(r"\D", "", subprocess.run(["tesseract", "stdin", "stdout", "--psm", psm, "-c", "tessedit_char_whitelist=0123456789"], input=b.getvalue(), capture_output=True, timeout=60).stdout.decode())


def _price_box(a, s):
    """Raudona kainos lentelė: dideli balti skaičiai – eurai (zlotai), maži viršuje dešinėje – centai („2 ⁹⁹“)."""
    from scipy import ndimage
    c = a[s]; wm = c.min(axis=2) > 190
    if wm.mean() < 0.05: return None
    lab, _ = ndimage.label(wm); objs = ndimage.find_objects(lab); H = c.shape[0]
    hs = [o[0].stop - o[0].start for o in objs]
    mh = max(hs) if hs else 0
    if mh < 0.3 * H: return None
    big = [i for i, o in enumerate(objs) if hs[i] >= 0.75 * mh]
    by0 = min(objs[i][0].start for i in big); bx1 = max(objs[i][1].stop for i in big)
    small = [i for i, o in enumerate(objs) if 0.3 * mh <= hs[i] < 0.75 * mh and abs(o[0].start - by0) < 0.3 * mh and o[1].start > bx1 - 5]
    def grp(ids):
        ys = min(objs[i][0].start for i in ids); ye = max(objs[i][0].stop for i in ids)
        xs = min(objs[i][1].start for i in ids); xe = max(objs[i][1].stop for i in ids)
        return _digits(np.isin(lab[ys:ye, xs:xe], [i + 1 for i in ids]))
    def glyphs(ids):   # po vieną skaitmenį (pvz. vienas siauras „1“ – tesseract jo dažnai nemato)
        r = ""
        for i in sorted(ids, key=lambda i: objs[i][1].start):
            o = objs[i]; hh, ww = o[0].stop - o[0].start, o[1].stop - o[1].start
            r += "1" if ww < 0.42 * hh else (_digits(lab[o] == i + 1, "10")[:1] or "?")
        return r
    e = grp(big); ct = grp(small) if small else "00"
    if len(e) != len(big): e = glyphs(big)
    if small and len(ct) != len(small): ct = glyphs(small)
    if "?" in e + ct: return None
    if not e or len(e) > 4 or len(ct) != 2: return None
    v = int(e) + int(ct) / 100
    return round(v, 2) if 0.3 <= v <= 3000 else None


def _tscore(ls):
    """Kiek eilutėse tikrų žodžių: „Pomarańcze deserowe“ vertingiau už „ZAAPECCY ZET WORA“."""
    ws = [w for x in ls for w in re.findall(r"[^\W\d_]{2,}", x)]
    return sum(1 if re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻ]?[a-ząćęłńóśźż]{2,}", w) else 0.3 if len(w) >= 3 and re.search(r"[aeiouyąęó]", w, re.I) else -0.3 for w in ws)


def _text(img, names=False, every=None):
    """Tekstas iš srities: tamsus tekstas ant šviesaus, šviesus ant tamsaus ir vien baltos raidės (balta ant raudono).
    every – sąrašas, į kurį sudedamos visų variantų eilutės (kainai už kg / l ieškoti)."""
    best, bs = [], -9
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    for mode in ((0, 1, 2) if names else (0, 1)):
        if mode == 2:
            g = Image.fromarray(np.where(a.min(axis=2) > 190, 0, 255).astype("uint8"))
        else:
            g = img.convert("L")
            if mode: g = Image.fromarray(255 - np.asarray(g))
        g = g.resize((g.width * 2, g.height * 2))
        b = io.BytesIO(); g.save(b, "PNG")
        t = subprocess.run(["tesseract", "stdin", "stdout", "-l", "pol", "--psm", "6"], input=b.getvalue(), capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
        ls = [re.sub(r"\s+", " ", x).strip() for x in t.splitlines() if x.strip()]
        if every is not None: every += ls
        sc = _tscore(ls) if names else sum(len(re.findall(r"[a-ząćęłńóśźż0-9]{2,}", x, re.I)) for x in ls)
        if sc > bs: best, bs = ls, sc
    return best


STOP_LN = re.compile(r"cena|najni|limit|oferta|zł/|zl/|/kg|/100|tylko|mieszaj|dowolnie|z kart|apk|tańszy|tanszy|rabat|gratis", re.I)
SKIP_LN = re.compile(DAYS + r"|\d{1,2}\.\d{1,2}\s*[-–]|\b(OD|DO)\s*\d{1,2}[.,]\d{1,2}|^(MOJA|BIEDRONKA|KAŻDA|PRZY ZAKUPIE|PRODUKT|POLSKI\W*$)|PRODUKT POLSKI", re.I)


def _clean_tokens(x):
    toks = re.sub(r"(?<!\d),(?=\S)|,(?=[^\s\d])", ", ", x).split()      # „1,5 kg“ lieka kartu
    keep = [t for t in toks if re.fullmatch(r"[A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ'’-]{2,}[,.]?|\d+(?:[,.]\d+)?[,.]?|[gl]|kg|ml|szt\.?|opak\.?|op\.?|[zwi]|x\d+|\d+x\d+", t)
            and (len(t) < 3 or re.search(r"[aeiouyąęó\d]", t, re.I))]
    return " ".join(keep)


def _name_from(lines):
    out = []
    # po pavadinimo visada eina kaina už kg / l; kai ji perskaityta, pavadinimas gali būti ir ilgesnis nei 3 eilutės
    end = next((i for i, x in enumerate(lines) if i and re.search(r"\d\s*z[łltI1!]?\s*/", x)), 0); lim = 5 if 3 < end <= 6 else 3
    for raw in lines:
        for x in [p.strip() for p in raw.split("|")]:
            if not x or SKIP_LN.search(x): continue
            if STOP_LN.search(x):
                if out: return _fin(out)
                continue
            x = _clean_tokens(x)
            if not re.search(r"[A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ]{3}", x): continue
            if not out and not re.match(r"[A-ZĄĆĘŁŃÓŚŹŻ]", x): continue
            out.append(x)
            if len(out) >= lim: return _fin(out)
    return _fin(out)


def _fin(out):
    n = re.sub(r"\s+", " ", " ".join(out)).strip(" ,.;:-|")
    n = re.sub(r"\s+,", ",", n)
    n = re.sub(r"(?:(?<!\d),\s*\d{1,2}|,\s+\d{1,2})+$", "", n).strip(" ,")   # „…, 5“ – nuskaityti kiekio likučiai
    return n if len(re.findall(r"[A-Za-ząćęłńóśźż]", n)) >= 5 else ""


UPRICE = re.compile(r"(?<![\d,.])(\d{1,3}(?: \d{3})?)\s?[,.]\s?(\d{2})\s*z[łltI1!]?\s*[/1I|l]\s*(kg|[1lI] ?kg|[lI]\b|[1I] ?[lI]\b|100 ?g|100 ?ml)", re.I)
SIZE_RX = re.compile(r"\d\s*(?:kg|g|ml|l|szt|rolek|sztuk)\b", re.I)


def _size(price, lines):
    """Kiekis iš kainos už kg / l prie pavadinimo („29,95 zł/kg“, kaina 5,99 → „200 g“). "" – nėra ar nepatikima."""
    for t in lines:
        for m in UPRICE.finditer(t):
            u = int(m.group(1).replace(" ", "")) + int(m.group(2)) / 100
            if re.search(r"przed|poza|najni|cena", t[:m.start()], re.I) or not u: continue      # sena kaina už kg
            un = m.group(3).lower().replace(" ", ""); vol = "kg" not in un and "g" not in un
            if "100" in un: u *= 10
            q = price / u * 1000
            if not 8 <= q <= 12000: continue
            err = 0.006 / price + 0.006 / u + 0.002                                          # kainų apvalinimas iki grašo
            # tik įprasti pakuočių dydžiai: „545 ml“ dažniausiai reiškia blogai perskaitytą kainą už litrą
            steps = (1000, 500, 250, 100, 50, 25, 10, 5) if q <= 202 else (1000, 500, 250, 100, 50, 25, 10) if q <= (510 if vol else 1010) else (1000, 500, 250, 100, 50) if q <= 1010 else (1000, 500, 250, 100)
            step = next((st for st in steps if abs(round(q / st) * st - q) <= q * err and round(q / st)), None)
            if not step and vol and abs(q - 555) <= q * err: step = 555
            if not step: continue
            v = round(q / step) * step
            if v >= 1000: return f"{v / 1000:g} ".replace(".", ",") + ("l" if vol else "kg")
            return f"{v} " + ("ml" if vol else "g")
    return ""


SHORT_OK = {"z", "w", "i", "na", "do", "od", "lub", "ze", "we", "g", "kg", "ml", "l", "szt", "op", "xl", "1", "2", "3"}


def _nscore(n):
    """Kiek panašu į prekės pavadinimą: tikri žodžiai, kiekis („200 g“), mažai šiukšlių."""
    if not n: return -9
    toks = re.findall(r"[^\s,.;:]+", n)
    words = [t for t in toks if re.fullmatch(r"[A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ-]{3,}", t) and re.search(r"[aeiouyąęó]", t, re.I)]
    bad = [t for t in toks if t not in words and t.lower() not in SHORT_OK and not re.fullmatch(r"\d+(?:[,.]\d+)?", t)]
    lower = sum(1 for w in words if w[1:].islower())
    return len(words) + 0.5 * lower + 2 * bool(re.search(r"\d+(?:[,.]\d+)?\s?(g|kg|ml|l|szt)\b", n, re.I)) - 1.5 * len(bad)


def _clip(b, W, H):
    x0, y0, x1, y1 = max(0, b[0]), max(0, b[1]), min(W, b[2]), min(H, b[3])
    return tuple(int(v) for v in (x0, y0, x1, y1))


def _refine_crops(rgb, items):
    from scipy import ndimage
    """Siauresnė iškarpa: etiketė + jos pavadinimas + nuotrauka toje pusėje, kur daugiau turinio;
    po to nukerpama, kad neužliptų ant kitų etikečių, ir apkarpomi tušti kraštai."""
    Hh, Ww = rgb.shape[:2]
    gray = rgb.astype(np.int16).mean(axis=2)
    busy = np.hypot(ndimage.sobel(gray, 0), ndimage.sobel(gray, 1)) > 80
    anchors = [x.get("anchor") for x in items]
    def dens(b):
        x0, y0, x1, y1 = [int(max(0, v)) for v in b]
        x1, y1 = min(Ww, x1), min(Hh, y1)
        return busy[y0:y1, x0:x1].mean() if x1 > x0 + 5 and y1 > y0 + 5 else 0
    for i, it in enumerate(items):
        t = it.get("tag")
        if t:
            x0, y0, x1, y1, hy0 = t; w, h = x1 - x0, y1 - y0
            col = [x0 - 0.15 * w, hy0 - 0.15 * h, x1 + 0.15 * w, y1 + 1.9 * h]
            R = [x1, hy0 - 1.0 * h, x1 + 3.2 * w, y1 + 1.8 * h]; L = [x0 - 3.2 * w, hy0 - 1.0 * h, x0, y1 + 1.8 * h]
            U = [x0 - 0.6 * w, hy0 - 2.6 * h, x1 + 1.4 * w, hy0]
            mid = Ww / 2   # du stulpeliai (kitoje pusėje toje pačioje aukštyje yra kita etiketė) – nuotrauka savame stulpelyje
            def other_side(left):
                return any(o and j != i and ((o[2] <= mid + 10) if left else (o[0] >= mid - 10)) and o[1] < y1 + 4 * h and o[3] > hy0 - 4 * h
                           for j, o in enumerate(anchors))
            if x0 >= mid - 10 and other_side(True): L[0] = max(L[0], mid); col[0] = max(col[0], mid)
            if x1 <= mid + 10 and other_side(False): R[2] = min(R[2], mid); col[2] = min(col[2], mid)
            side = max((dens(L) * (L[2] - L[0] > w), L), (dens(R) * 1.25 * (R[2] - R[0] > w), R), (dens(U) * 0.6, U), key=lambda z: z[0])[1]
            c = [min(col[0], side[0]), min(col[1], side[1]), max(col[2], side[2]), max(col[3], side[3])]
        else:
            if not it.get("crop") or not anchors[i]: continue
            ax0, ay0, ax1, ay1 = anchors[i]; uw, uh = ax1 - ax0, ay1 - ay0
            c = [ax0 - 0.3 * uw, ay0 - 0.2 * uh, ax1 + 1.6 * uw, ay1 + 1.2 * uh]
            if ax0 >= Ww / 2 - 10 and any(o and j != i and o[2] <= Ww / 2 + 10 for j, o in enumerate(anchors)): c[0] = max(c[0], Ww / 2)
            if ax1 <= Ww / 2 + 10 and any(o and j != i and o[0] >= Ww / 2 - 10 for j, o in enumerate(anchors)): c[2] = min(c[2], Ww / 2)
        # nekirsti į kitas etiketes (su jų pavadinimo zona)
        for j, o in enumerate(anchors):
            if j == i or not o: continue
            oh = (o[3] - o[1])
            ox0, oy0, ox1, oy1 = o[0], o[1], o[2], o[3] + 0.9 * oh
            if ox1 <= c[0] or ox0 >= c[2] or oy1 <= c[1] or oy0 >= c[3]: continue
            me = anchors[i] or (c[0], c[1], c[2], c[3])
            cuts = []
            if ox0 >= me[2]: cuts.append(("x1", ox0 - 4))
            if ox1 <= me[0]: cuts.append(("x0", ox1 + 4))
            if oy0 >= me[3] - 2: cuts.append(("y1", oy0 - 4))
            if oy1 <= me[1] + 2: cuts.append(("y0", oy1 + 4))
            if not cuts: continue
            def area(cut):
                cc = list(c); cc[{"x0": 0, "y0": 1, "x1": 2, "y1": 3}[cut[0]]] = cut[1]
                return (cc[2] - cc[0]) * (cc[3] - cc[1]), cc
            c = max((area(x) for x in cuts), key=lambda z: z[0])[1]
        c = [max(0, c[0]), max(0, c[1]), min(Ww, c[2]), min(Hh, c[3])]
        # tušti kraštai
        sub = busy[int(c[1]):int(c[3]), int(c[0]):int(c[2])]
        if sub.size:
            rows = np.where(sub.mean(axis=1) > 0.01)[0]; cols = np.where(sub.mean(axis=0) > 0.01)[0]
            if len(rows) and len(cols):
                c = [c[0] + max(0, cols[0] - 8), c[1] + max(0, rows[0] - 8), c[0] + min(sub.shape[1], cols[-1] + 8), c[1] + min(sub.shape[0], rows[-1] + 8)]
        if c[2] - c[0] > 60 and c[3] - c[1] > 60:
            it["crop"] = tuple(int(v) for v in c)
    for it in items: it.pop("tag", None)


def crop_jpeg(png_bytes, box, maxw=640):
    """Leidinio iškarpa prekės kortelei."""
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB").crop(box)
    if im.width > maxw: im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=72, optimize=False, progressive=True); return b.getvalue()


def parse_price_tags(a, heads, year):
    """Įprastos kainų etiketės: geltona antraštė („66% TANIEJ“, „PRZY ZAKUPIE 2“) + raudona lentelė su kaina + pavadinimas šalia."""
    from scipy import ndimage
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    red = (R > 150) & (G < 70) & (B < 90) & (R - G > 100)
    lab, _ = ndimage.label(ndimage.binary_opening(red, iterations=2))
    yel = (R > 225) & (G > 185) & (B < 100)
    out, used = [], []
    H, W = a.shape[:2]
    for s in ndimage.find_objects(lab):
        h, w = s[0].stop - s[0].start, s[1].stop - s[1].start
        if h < 60 or w < 90 or w > W * 0.5 or not 1.0 <= w / h <= 3.2: continue
        if red[s].mean() < 0.45: continue
        price = _price_box(a, s)
        if not price: continue
        y0, y1, x0, x1 = s[0].start, s[0].stop, s[1].start, s[1].stop
        # antraštė virš lentelės
        hy0 = max(0, y0 - int(h * 1.1)); hdr = a[hy0:y0, x0:x1]
        deal = ""
        if hdr.size and ((hdr[..., 0] > 225) & (hdr[..., 1] > 185) & (hdr[..., 2] < 100)).mean() > 0.25:
            ht = " ".join(_text(Image.fromarray(hdr.astype("uint8"))))
            m = re.search(r"(\d{1,2})\s*%\s*TAN", ht, re.I); q = re.search(r"ZAKUPIE\s*(\d)", ht, re.I)
            parts = []
            if re.search(r"DRUGI", ht, re.I) and m: parts.append(f"antra prekė −{m.group(1)} %")
            elif m: parts.append(f"−{m.group(1)} %")
            if q: parts.append(f"perkant {q.group(1)} vnt.")
            deal = ", ".join(parts)
        # pavadinimas: po lentele, o jei nėra – dešinėje
        ev = [[], []]
        cands = [_name_from(_text(Image.fromarray(a[y1:min(H, y1 + int(h * 1.3)), max(0, x0 - 10):min(W, x0 + int(w * 2.3))].astype("uint8")), True, ev[0])),
                 _name_from(_text(Image.fromarray(a[max(0, hy0 - int(h * 0.15)):min(H, y1 + int(h * 0.3)), x1:min(W, x1 + int(w * 1.9))].astype("uint8")), True, ev[1]))]
        name = max(cands, key=_nscore)
        if _nscore(name) < 1.5: continue
        if not SIZE_RX.search(name) and not re.search(r"na ?wag", name, re.I):      # pavadinime kiekio nėra – iš kainos už kg / l po pavadinimu
            sz = _size(price, ev[cands.index(name)])
            if sz: name += ", " + sz
        # sena kaina: „Cena za 1 szt. poza promocją: 15,99“
        old = None
        reg = a[max(0, y0 - h):min(H, y1 + int(h * 1.6)), max(0, x0 - 20):min(W, x1 + int(w * 1.8))]
        jt = " ".join(_text(Image.fromarray(reg.astype("uint8"))))
        m = re.search(r"(?:przed\s*obni\w*|poza\s*promocj\w*)[^\d]{0,14}(\d{1,4})[,.](\d{2})", jt, re.I)
        if m: old = int(m.group(1)) + int(m.group(2)) / 100
        if old and old > price * 4:   # „Cena za 1 kg … 64,90 / 6,49/100 g“ – imam to paties vieneto kainą
            m2 = re.search(r"(\d{1,3})[,.](\d{2})\s*/\s*100", jt[m.end():m.end() + 40])
            old = int(m2.group(1)) + int(m2.group(2)) / 100 if m2 else None
        hd = [x for x in heads if x["y1"] <= y0 + 20 and not (x["x1"] < x0 - 150 or x["x0"] > x1 + 600)]
        frm, until = _date(max(hd, key=lambda x: x["y1"])["t"], year) if hd else ("", "")
        # juoda juostelė po kaina: „OFERTA OD 14.12 DO 15.12“ / „OFERTA TYLKO 14.12“
        bt = " ".join(_text(Image.fromarray(a[y1:min(H, y1 + int(h * 0.6)), max(0, x0 - 10):min(W, x1 + 10)].astype("uint8"))))
        mb = re.search(r"OD\s*(\d{1,2})[.,](\d{1,2})\s*DO\s*(\d{1,2})[.,](\d{1,2})", bt, re.I) or re.search(r"TYLKO\s*(\d{1,2})[.,](\d{1,2})", bt, re.I)
        if mb:
            g = [int(v) for v in mb.groups()]
            try:
                frm = datetime.date(year, g[1], g[0]).isoformat()
                until = datetime.date(year, g[3], g[2]).isoformat() if len(g) == 4 else frm
            except ValueError: pass
        out.append(dict(name=name[:140], price=price, old=old if old and old > price else None, deal=deal, frm=frm, until=until, box=(x0, y0, x1, y1),
                        crop=_clip((x0 - 1.4 * w, hy0 - 1.0 * h, x1 + 2.4 * w, y1 + 3.2 * h), W, H), anchor=(x0, hy0, x1, min(H, y1 + 0.6 * h)), tag=(x0, y0, x1, y1, hy0)))
    return out


def parse_page(png_bytes, year=None):
    year = year or datetime.date.today().year
    im0 = Image.open(io.BytesIO(png_bytes)).convert("RGB"); im = im0
    if im.width < 1400: im = im.resize((im.width * 2, im.height * 2))
    k = im.width / im0.width
    a = np.asarray(im).astype(np.int16)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    white = Image.fromarray(np.where(a.min(axis=2) > 205, 0, 255).astype("uint8"))
    lines = [l for l in _tsv(white) if len(re.findall(r"[A-ZĄĆĘŁŃÓŚŹŻ]", l["t"])) >= 3]
    heads = [l for l in lines if re.search(DAYS, l["t"], re.I) and DATE_RX.search(l["t"])]
    titles = [l for l in lines if l not in heads and l["h"] >= 18 and not NOISE.match(l["t"])
              and sum(c.isupper() for c in l["t"]) >= 0.6 * max(1, sum(c.isalpha() for c in l["t"]))]
    # pavadinimų eilutes jungiam į blokus
    titles.sort(key=lambda l: (l["y0"], l["x0"])); blocks = []
    for l in titles:
        bl = next((b for b in blocks if abs(b["x0"] - l["x0"]) < 60 and -l["h"] * 0.6 <= l["y0"] - b["y1"] < l["h"] * 1.3), None)
        if bl: bl.update(t=bl["t"] + " " + l["t"], y1=l["y1"], x1=max(bl["x1"], l["x1"]))
        else: blocks.append(dict(l))
    from scipy import ndimage
    yel = (R > 225) & (G > 185) & (B < 100)
    lab, _ = ndimage.label(ndimage.binary_closing(yel, iterations=3))
    tags = parse_price_tags(np.asarray(im0).astype(np.int16), [dict(h, x0=h["x0"] / k, x1=h["x1"] / k, y0=h["y0"] / k, y1=h["y1"] / k) for h in heads], year)
    tb = [tuple(v * k for v in t["box"]) for t in tags]
    out = []
    for s in ndimage.find_objects(lab):
        h, w = s[0].stop - s[0].start, s[1].stop - s[1].start
        if h < 80 or w < 80 or h * w > a.shape[0] * a.shape[1] * 0.25: continue
        # geltona antraštė virš kainos etiketės – jau įvertinta etiketėje
        if any(s[1].start < x1 + 20 and s[1].stop > x0 - 20 and s[0].start < y1 and s[0].stop > y0 - (y1 - y0) * 2.5 for x0, y0, x1, y1 in tb): continue
        crop = Image.fromarray(a[s].astype("uint8"))
        price, deal = _deal(_ocr(crop.resize((w * 2, h * 2))))
        if not deal: continue   # vien kaina geltonoje lentelėje dažniausiai sena kaina („Cena za 1 szt.…“)
        by, bx, bx1 = s[0].start, s[1].start, s[1].stop
        cand = [b for b in blocks if b["x0"] >= bx - 40 and b["y0"] - 120 <= by <= b["y1"] + 260 and len(b["t"]) >= 6]
        if not cand: continue
        b = min(cand, key=lambda b: abs(b["y0"] - by) + abs(b["x0"] - bx1) * 0.5)
        hd = [x for x in heads if x["y1"] <= by + 20 and not (x["x1"] < bx - 100 or x["x0"] > bx1 + 500)]
        frm, until = _date(max(hd, key=lambda x: x["y1"])["t"], year) if hd else ("", "")
        bt = " ".join(_text(Image.fromarray(a[s[0].stop:min(a.shape[0], s[0].stop + int(h * 0.45)), max(0, bx - 10):bx1 + 10].astype("uint8"))))
        mb = re.search(r"OD\s*(\d{1,2})[.,](\d{1,2})\s*DO\s*(\d{1,2})[.,](\d{1,2})", bt, re.I) or re.search(r"TYLKO\s*(\d{1,2})[.,](\d{1,2})", bt, re.I)
        if mb:
            g = [int(v) for v in mb.groups()]
            try:
                frm = datetime.date(year, g[1], g[0]).isoformat()
                until = datetime.date(year, g[3], g[2]).isoformat() if len(g) == 4 else frm
            except ValueError: pass
        name = re.sub(r"\s+", " ", b["t"]).strip(" ,.:;-")
        name = re.sub(r"\s*[|©®]+.*$", "", name)
        name = re.sub(r"\b([A-ZĄĆĘŁŃÓŚŹŻ])([a-ząćęłńóśźż])\b", lambda m: m.group(1) if m.group(2) == m.group(1).lower() else m.group(0), name)
        if len(re.findall(r"[A-ZĄĆĘŁŃÓŚŹŻ]", name)) < 5: continue
        ux0, uy0, ux1, uy1 = min(bx, b["x0"]) / k, min(by, b["y0"]) / k, max(bx1, b["x1"]) / k, max(s[0].stop, b["y1"]) / k
        uw, uh = ux1 - ux0, uy1 - uy0
        out.append(dict(name=name[:140], price=price, deal=deal, frm=frm, until=until,
                        crop=_clip((ux0 - 0.8 * uw, uy0 - 1.0 * uh, ux1 + 0.8 * uw, uy1 + 2.5 * uh), im0.width, im0.height), anchor=(ux0, uy0, ux1, uy1)))
    for t in tags: t.pop("box", None)
    res = tags + out
    try: _refine_crops(np.asarray(im0), res)
    except Exception: pass
    for x in res: x.pop("anchor", None); x.pop("tag", None)
    return res


def crawl(ctx, max_pages=700, log=print, img_dir=None, shard=None):
    """Visi galiojantys Biedronkos leidiniai -> [dict(name, price, old, deal, frm, until)].
    shard=(i, n): lygiagrečiam rinkimui – visi puslapiai atsisiunčiami ir atrenkami vienodai (tie patys dublikatai),
    bet OCR daromas tik kas n-tam puslapiui (i, i+n, …); dalis sujungia scrape_pl.py --merge."""
    from concurrent.futures import ThreadPoolExecutor
    import os, time
    os.environ["OMP_THREAD_LIMIT"] = "1"   # kitaip lygiagretūs tesseract dusina vienas kitą
    t_end = time.time() + 60 * 60
    pg = ctx.new_page()
    pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000)
    try: pg.wait_for_load_state("networkidle", timeout=10000)
    except Exception: pass
    links = [l for l in dict.fromkeys(pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href.split('#')[0])")) if "/press," in l or "/pressadult," in l]
    pg.close()
    links = [l for l in links if "home-od" not in l and "nie-do-wyrzucenia" not in l and "/pressadult" not in l]   # Biedronka Home – tik internetinė parduotuvė
    links.sort(key=lambda l: (0 if "codziennie" in l else 1 if "hity" in l else 3 if "zabawek" in l else 2))
    log(f"   Biedronka leidinių: {len(links)}")
    found, done, seen_img, seen_h, gidx = {}, 0, set(), [], 0
    def phash(b):   # beveik vienodi puslapiai (variantuose skiriasi tik keli puslapiai)
        g = np.asarray(Image.open(io.BytesIO(b)).convert("L").resize((48, 72))).astype(np.int16)
        return (g > g.mean()).ravel()
    k_l = 0
    while k_l < len(links) and k_l < 24:
        u = links[k_l]; k_l += 1
        if done >= max_pages or time.time() > t_end: break
        pg = ctx.new_page(); data = []
        pg.on("response", lambda r: data.append(r) if "leaflet-api" in r.url and "/leaflets/" in r.url else None)
        imgs = []
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            try: pg.wait_for_load_state("networkidle", timeout=12000)
            except Exception: pass
            for r in data:
                try:
                    js = r.json()
                    if k_l <= 2:   # derinimui: kokius paveikslėlius (raiškas) duoda leidinio API
                        import pathlib, json as _j
                        d = pathlib.Path(__file__).parent / "debug"; d.mkdir(exist_ok=True)
                        (d / f"bied_api_{k_l}.json").write_text(_j.dumps(js, ensure_ascii=False)[:30000], encoding="utf-8")
                    for pgi in js.get("images_desktop") or []: imgs += [x for x in pgi.get("images", []) if x]
                except Exception: pass
            # to paties leidinio variantai („sklepy z ladą tradycyjną“ ir pan.) – kitos prekės kai kuriuose puslapiuose
            for alt in dict.fromkeys(re.findall(r"/pl/press,id,\w+,title,[\w-]+", pg.content())):
                full = "https://www.biedronka.pl" + alt
                if full not in links and "home-od" not in alt and "nie-do-wyrzucenia" not in alt: links.append(full); log("   variantas:", alt[-60:])
        except Exception as e:
            log("   Biedronka klaida:", u, str(e)[:120])
        pg.close()
        imgs = [x for x in dict.fromkeys(imgs) if x not in seen_img][:max(0, min(140, max_pages - done))]
        seen_img |= set(imgs)
        # paveikslėliai siunčiami po 8 vienu metu (anksčiau po vieną – tai užtrukdavo kelias minutes)
        def fetch(iu):
            import urllib.request
            try:
                rq = urllib.request.Request(iu, headers={"Referer": "https://www.biedronka.pl/", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"})
                return urllib.request.urlopen(rq, timeout=60).read()
            except Exception: return None
        with ThreadPoolExecutor(8) as ex: got = list(ex.map(fetch, imgs))
        if k_l <= 2:
            try:
                import pathlib
                d = pathlib.Path(__file__).parent / "debug"; d.mkdir(exist_ok=True)
                rows = []
                for iu, body in list(zip(imgs, got))[:12]:
                    if body:
                        im_ = Image.open(io.BytesIO(body)); rows.append(f"{im_.width}x{im_.height}\t{len(body)}\t{iu}")
                (d / f"bied_imgs_{k_l}.txt").write_text("\n".join(rows), encoding="utf-8")
            except Exception: pass
        bodies, burls = [], []
        for iu, body in zip(imgs, got):
            if body is None:   # atsarginis būdas – per naršyklę
                try: body = ctx.request.get(iu, headers={"Referer": "https://www.biedronka.pl/"}, timeout=60000).body()
                except Exception as e: log("   paveikslėlis:", str(e)[:80]); continue
            bodies.append(body); burls.append(iu)
        keep = []
        for body, iu in zip(bodies, burls):
            try: hsh = phash(body)
            except Exception: hsh = None
            if hsh is not None and any((hsh != o).mean() < 0.01 for o in seen_h): continue
            if hsh is not None: seen_h.append(hsh)
            keep.append((body, iu))
        if len(keep) < len(bodies): log(f"   pasikartojančių puslapių praleista: {len(bodies) - len(keep)}")
        bodies, burls = [k[0] for k in keep], [k[1] for k in keep]
        allb = len(bodies)
        if shard:
            own = [j for j in range(allb) if (gidx + j) % shard[1] == shard[0]]
            bodies, burls = [bodies[j] for j in own], [burls[j] for j in own]
        gidx += allb
        def work(b):
            if time.time() > t_end: return []
            try: return parse_page(b)
            except Exception as e: log("   OCR klaida:", str(e)[:120]); return []
        n0 = len(found)
        md = re.search(r"od-(\d{1,2})-(\d{1,2})", u); lf = ""
        if md:
            try: lf = datetime.date(datetime.date.today().year, int(md.group(2)), int(md.group(1))).isoformat()
            except ValueError: pass
        with ThreadPoolExecutor(os.cpu_count() or 4) as ex:
            for body, iu, res in zip(bodies, burls, ex.map(work, bodies)):
                for x in res:
                    box = x.pop("crop", None)
                    if not x["frm"] and lf: x["frm"] = lf
                    k = (x["name"], x["frm"], x["until"])
                    f = found.setdefault(k, dict(x))
                    if img_dir and box and not f.get("img"):
                        try:
                            import hashlib
                            fn = hashlib.sha1(f"{iu}|{box}".encode()).hexdigest()[:16] + ".jpg"
                            pth = os.path.join(img_dir, fn)
                            if not os.path.exists(pth):
                                os.makedirs(img_dir, exist_ok=True); open(pth, "wb").write(crop_jpeg(body, box))
                            f["img"], f["page"] = "b/" + fn, iu
                        except Exception as e: log("   iškarpa:", str(e)[:80])
                    if x["price"] and not f.get("price"): f["price"] = x["price"]
                    if x.get("old") and not f.get("old"): f["old"] = x["old"]
                    if x["deal"] and x["deal"] not in (f.get("deal") or ""): f["deal"] = ", ".join(filter(None, [f.get("deal"), x["deal"]]))
        done += allb
        log(f"   {u[-60:]}: puslapių {len(bodies)}{f' iš {allb}' if shard else ''}, prekių +{len(found) - n0}")
    return list(found.values())
