import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
    pg = ctx.new_page()
    pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000)
    try: pg.wait_for_load_state("networkidle", timeout=10000)
    except Exception: pass
    res["press"] = [l for l in dict.fromkeys(pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href.split('#')[0])")) if "/press" in l]
    pg.close()
    pg = ctx.new_page(); data = []
    pg.on("response", lambda r: data.append(r) if "leaflet-api" in r.url and "/leaflets/" in r.url else None)
    pg.goto("https://www.biedronka.pl/pl/press,id,j42pj40y2,title,codziennie-niskie-ceny-p-oferta-od-14-12", wait_until="domcontentloaded", timeout=60000)
    try: pg.wait_for_load_state("networkidle", timeout=12000)
    except Exception: pass
    imgs = []
    for r in data:
        try:
            for pgi in r.json().get("images_desktop") or []: imgs += [x for x in pgi.get("images", []) if x]
        except Exception: pass
    imgs = list(dict.fromkeys(imgs)); res["n"] = len(imgs); res["imgs"] = imgs[:40]
    for k in (2, 5, 8, 11, 15, 20, 26, 33):
        if k < len(imgs):
            open(f"probe/out/p{k:02d}.png", "wb").write(ctx.request.get(imgs[k], headers={"Referer": "https://www.biedronka.pl/"}).body())
open("probe/out/bp.json", "w").write(json.dumps(res, indent=1))
