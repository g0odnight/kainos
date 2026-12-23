"""Laisvos licencijos nuotraukų paieška receptams (Openverse + Wikimedia Commons): kandidatų lapai ir metaduomenys."""
import concurrent.futures as cf, io, json, pathlib, re, sys, time
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps
Q = json.load(open("queries.json", encoding="utf-8")); OUT = pathlib.Path("out"); OUT.mkdir(exist_ok=True)
S = requests.Session(); S.headers["User-Agent"] = "kainos-recipes/1.0 (https://github.com/g0odnight/kainos; recipe photo search)"
OK = {"cc0", "pdm", "by", "by-sa"}
def ov(q):
    for a in range(4):
        r = S.get("https://api.openverse.org/v1/images/", params={"q": q, "license": "cc0,pdm,by,by-sa", "page_size": 20, "mature": "false"}, timeout=40)
        if r.status_code == 429: time.sleep(int(r.headers.get("Retry-After", 20)) % 90 + 2); continue
        if not r.ok: print("OV", q, r.status_code, r.text[:120]); return []
        o = []
        for x in r.json().get("results", []):
            u = x["url"]; t = re.sub(r"_[a-z]\.jpg$|(?<=[0-9a-f]{10})\.jpg$", "_n.jpg", u) if "staticflickr" in u else x.get("thumbnail") or u
            o.append(dict(src=x.get("source"), url=u, th=t, w=x.get("width") or 0, h=x.get("height") or 0, title=x.get("title") or "", by=x.get("creator") or "", lic=x["license"], ver=x.get("license_version") or "", page=x.get("foreign_landing_url") or ""))
        return o
    return []
def wm(q):
    r = S.get("https://commons.wikimedia.org/w/api.php", params={"action": "query", "format": "json", "generator": "search", "gsrsearch": q + " filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 14, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 400}, timeout=40)
    if not r.ok: print("WM", q, r.status_code); return []
    o = []
    for x in sorted((r.json().get("query", {}).get("pages", {}) or {}).values(), key=lambda v: v.get("index", 99)):
        i = (x.get("imageinfo") or [{}])[0]; m = i.get("extmetadata") or {}; g = lambda k: re.sub(r"<[^>]+>", "", (m.get(k) or {}).get("value", "")).strip()
        L = g("LicenseShortName").lower(); lic = "cc0" if "cc0" in L else "pdm" if "public domain" in L else "by-sa" if "by-sa" in L else "by" if re.search(r"cc by\b|cc-by\b", L) else ""
        if not lic or i.get("mime") not in ("image/jpeg", "image/png", "image/webp"): continue
        v = re.search(r"(\d\.\d)", L); o.append(dict(src="commons", url=i["url"], th=i.get("thumburl") or i["url"], w=i.get("width", 0), h=i.get("height", 0), title=x["title"][5:], by=g("Artist")[:80], lic=lic, ver=v.group(1) if v else "", page=i.get("descriptionurl", "")))
    return o
def get(u):
    for a in range(3):
        try:
            r = S.get(u, timeout=30)
            if r.status_code == 429: time.sleep(4 + a * 6); continue
            if r.ok: return Image.open(io.BytesIO(r.content)).convert("RGB")
            return None
        except Exception: time.sleep(1)
    return None
N, CW, CH = 12, 250, 188
def one(rid):
    seen, L = set(), []
    A = [ov(q) for q in Q[rid]]; B = [wm(q) for q in Q[rid]]
    mix = []
    for k in range(20):
        for P in A + B:
            if k < len(P): mix.append(P[k])
    for x in mix:
        k = x["page"] or x["url"]
        if k in seen or x["w"] and x["w"] < 900 or x["w"] and x["h"] and not .55 < x["w"] / x["h"] < 2.3: continue
        seen.add(k); im = get(x["th"])
        if im is None or im.width < 180: continue
        L.append((x, ImageOps.fit(im, (CW, CH))));
        if len(L) >= N: break
    return rid, L
res = {}
ids = list(Q)
for a in range(0, len(ids), 4):
    grp = ids[a:a + 4]
    with cf.ThreadPoolExecutor(4) as ex: got = dict(ex.map(one, grp))
    H = 26 + 2 * CH; sh = Image.new("RGB", (6 * CW, len(grp) * H), "white"); d = ImageDraw.Draw(sh)
    try: f = ImageFont.truetype("DejaVuSans-Bold.ttf", 17)
    except Exception: f = ImageFont.load_default()
    for g, rid in enumerate(grp):
        y0 = g * H; d.text((6, y0 + 4), rid, fill="black", font=f); res[rid] = []
        for i, (x, im) in enumerate(got[rid]):
            X, Y = i % 6 * CW, y0 + 26 + i // 6 * CH; sh.paste(im, (X, Y)); d.rectangle((X, Y, X + 30, Y + 22), fill="black"); d.text((X + 5, Y + 2), str(i), fill="white", font=f); res[rid].append(x)
    sh.save(OUT / f"s{a // 4:02d}.jpg", quality=80); print(a // 4, {r: len(got[r]) for r in grp}, flush=True)
    json.dump(res, open(OUT / "meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    time.sleep(6)
