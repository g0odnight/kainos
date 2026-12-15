import os, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL")
    pg = ctx.new_page(); data = []
    pg.on("response", lambda r: data.append(r) if "leaflet-api" in r.url and "/leaflets/" in r.url else None)
    pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000)
    l = [x for x in pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href)") if "/press," in x][0]
    pg.goto(l, wait_until="domcontentloaded", timeout=60000); pg.wait_for_timeout(8000)
    img = None
    for r in data:
        try:
            for pgi in r.json().get("images_desktop") or []:
                img = img or (pgi.get("images") or [None])[0]
        except Exception: pass
    res["img"] = img
    for name, hd in [("noref", {}), ("gh", {"Referer": "https://g0odnight.github.io/", "Origin": "https://g0odnight.github.io"})]:
        r = ctx.request.get(img, headers=hd, fail_on_status_code=False)
        res[name] = [r.status, dict(r.headers)]
    pg2 = ctx.new_page(); pg2.goto("https://sklep.kaufland.pl/oferta/aktualny-tydzien.html", wait_until="domcontentloaded", timeout=60000); pg2.wait_for_timeout(6000)
    ki = pg2.evaluate("()=>[...document.querySelectorAll('a.k-product-tile img')].slice(0,3).map(i=>i.currentSrc||i.src)")
    res["kimg"] = ki
    if ki:
        r = ctx.request.get(ki[0], headers={"Referer": "https://g0odnight.github.io/", "Origin": "https://g0odnight.github.io"}, fail_on_status_code=False)
        res["kgh"] = [r.status, dict(r.headers)]
open("probe/out/bp.json", "w").write(json.dumps(res, indent=1))
