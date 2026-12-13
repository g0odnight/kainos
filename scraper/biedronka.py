"""Biedronka: kainos skelbiamos tik leidinio puslapių paveikslėliuose (biedronka.pl/pl/gazetki).
Atpažįstame (OCR, lenkų k.):
  * baltą tekstą ant spalvoto fono – prekių pavadinimai („WSZYSTKIE MAJONEZY WINIARY“) ir dienų juostos („WTOREK 15.12“);
  * geltonas akcijos lenteles – „2+2 GRATIS“, „DRUGI ZA 1 zł“, „50% TANIEJ“ arba kaina „4,99“.
Lentelė priskiriama artimiausiam pavadinimui dešinėje/viršuje, galiojimas – artimiausiai dienų juostai virš jos."""
import io, re, subprocess, datetime
import numpy as np
from PIL import Image

DAYS = r"PONIEDZIA[ŁL]EK|WTOREK|[ŚS]RODA|CZWARTEK|PI[ĄA]TEK|SOBOTA|NIEDZIELA"
DATE_RX = re.compile(r"(\d{1,2})\.(\d{1,2})(?:\s*[-–—]\s*(\d{1,2})\.(\d{1,2}))?")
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
    m = re.search(r"(\d)\s*\+\s*(\d)\s*GRAT", u)
    if m: return None, f"{m.group(1)}+{m.group(2)} gratis"
    m = re.search(r"DRUGI\s*ZA\s*(\d+(?:[,.]\d{2})?)\s*Z", u)
    if m or re.search(r"DRUGI\s*ZA\s*1?\s*Z[ŁL]", u): return None, f"antra prekė už {m.group(1) if m else '1'} zł"
    m = re.search(r"(\d{1,2})\s*%\s*TANIEJ", u)
    if m: return None, ("antra prekė " if "DRUGI" in u else "") + f"−{m.group(1)} %"
    m = re.search(r"(?<![\d,])(\d{1,3})[,.](\d{2})(?![\d])", t)
    if m: return int(m.group(1)) + int(m.group(2)) / 100, ""
    return None, None


def parse_page(png_bytes, year=None):
    year = year or datetime.date.today().year
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if im.width < 1400: im = im.resize((im.width * 2, im.height * 2))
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
    out = []
    for s in ndimage.find_objects(lab):
        h, w = s[0].stop - s[0].start, s[1].stop - s[1].start
        if h < 80 or w < 80 or h * w > a.shape[0] * a.shape[1] * 0.25: continue
        crop = Image.fromarray(a[s].astype("uint8"))
        price, deal = _deal(_ocr(crop.resize((w * 2, h * 2))))
        if deal is None: continue
        by, bx, bx1 = s[0].start, s[1].start, s[1].stop
        cand = [b for b in blocks if b["x0"] >= bx - 40 and b["y0"] - 120 <= by <= b["y1"] + 260 and len(b["t"]) >= 6]
        if not cand: continue
        b = min(cand, key=lambda b: abs(b["y0"] - by) + abs(b["x0"] - bx1) * 0.5)
        hd = [x for x in heads if x["y1"] <= by + 20 and not (x["x1"] < bx - 100 or x["x0"] > bx1 + 500)]
        frm, until = _date(max(hd, key=lambda x: x["y1"])["t"], year) if hd else ("", "")
        name = re.sub(r"\s+", " ", b["t"]).strip(" ,.:;-")
        name = re.sub(r"\s*[|©®]+.*$", "", name)
        name = re.sub(r"\b([A-ZĄĆĘŁŃÓŚŹŻ])([a-ząćęłńóśźż])\b", lambda m: m.group(1) if m.group(2) == m.group(1).lower() else m.group(0), name)
        if len(re.findall(r"[A-ZĄĆĘŁŃÓŚŹŻ]", name)) < 5: continue
        out.append(dict(name=name[:140], price=price, deal=deal, frm=frm, until=until))
    return out


def crawl(ctx, max_pages=170, log=print):
    """Visi galiojantys Biedronkos leidiniai -> [dict(name, price, deal, frm, until)]."""
    pg = ctx.new_page()
    pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000)
    try: pg.wait_for_load_state("networkidle", timeout=10000)
    except Exception: pass
    links = [l for l in dict.fromkeys(pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href.split('#')[0])")) if "/press," in l or "/pressadult," in l]
    pg.close()
    links.sort(key=lambda l: (0 if "codziennie" in l else 1 if "hity" in l else 3 if "home-od" in l or "zabawek" in l else 2))
    log(f"   Biedronka leidinių: {len(links)}")
    found, done = {}, 0
    for u in links[:10]:
        if done >= max_pages: break
        pg = ctx.new_page(); data = []
        pg.on("response", lambda r: data.append(r) if "leaflet-api" in r.url and "/leaflets/" in r.url else None)
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            try: pg.wait_for_load_state("networkidle", timeout=12000)
            except Exception: pass
            imgs = []
            for r in data:
                try:
                    j = r.json()
                    for pgi in j.get("images_desktop") or []:
                        imgs += [x for x in pgi.get("images", []) if x]
                except Exception: pass
        except Exception as e:
            log("   Biedronka klaida:", u, str(e)[:120]); imgs = []
        pg.close()
        n0 = len(found)
        for iu in list(dict.fromkeys(imgs))[:max(0, min(70, max_pages - done))]:
            try:
                body = ctx.request.get(iu, headers={"Referer": "https://www.biedronka.pl/"}, timeout=60000).body()
                for x in parse_page(body):
                    k = (x["name"], x["frm"], x["until"])
                    f = found.setdefault(k, dict(x))
                    if x["price"] and not f.get("price"): f["price"] = x["price"]
                    if x["deal"] and x["deal"] not in (f.get("deal") or ""): f["deal"] = ", ".join(filter(None, [f.get("deal"), x["deal"]]))
                done += 1
            except Exception as e:
                log("   OCR klaida:", str(e)[:120])
        log(f"   {u[-60:]}: puslapių {len(imgs)}, prekių +{len(found) - n0}")
    return list(found.values())
