import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = {}
def links(pg):
    return list(dict.fromkeys(pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href.split('#')[0])")))
def settle(pg, t=12000):
    try: pg.wait_for_load_state("networkidle", timeout=t)
    except Exception: pass
def cookies(pg):
    for sel in ["#onetrust-accept-btn-handler", "button:has-text('Akceptuj')", "button:has-text('Zgadzam')", "button:has-text('Tak')", "button:has-text('Mam')", "button:has-text('Potwierdzam')"]:
        try: pg.click(sel, timeout=1500)
        except Exception: pass
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
    # --- Biedronka
    pg = ctx.new_page(); pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000); settle(pg)
    press = [l for l in links(pg) if "/press" in l]; res["press"] = press; pg.close()
    want = {"hity-i-inspiracje-od-12-12": (1, 3, 6, 10, 15, 20, 30, 40), "zabawek": (2, 6, 12, 20), "czas-na-toast": (1, 3, 6, 10), "codziennie-niskie-ceny-p-oferta-od-14-12": (3, 9, 14, 22, 38, 47, 55, 63, 71, 80, 90, 100)}
    for u in press:
        key = next((k for k in want if k in u), None)
        if not key: continue
        pg = ctx.new_page(); data = []
        pg.on("response", lambda r: data.append(r) if "leaflet-api" in r.url else None)
        pg.goto(u, wait_until="domcontentloaded", timeout=60000); settle(pg); cookies(pg); settle(pg, 8000)
        pg.screenshot(path=f"probe/out/scr_{key[:12]}.png")
        open(f"probe/out/html_{key[:12]}.txt", "w").write(pg.evaluate("()=>document.body.innerText")[:4000])
        imgs = []
        res.setdefault("api", {})[key] = [r.url for r in data]
        for r in data:
            try:
                for pgi in r.json().get("images_desktop") or []: imgs += [x for x in pgi.get("images", []) if x]
            except Exception: pass
        imgs = list(dict.fromkeys(imgs)); res.setdefault("n", {})[key] = len(imgs)
        for k in want[key]:
            if k < len(imgs):
                open(f"probe/out/{key[:6]}_{k:03d}.png", "wb").write(ctx.request.get(imgs[k], headers={"Referer": "https://www.biedronka.pl/"}).body())
        pg.close()
    # --- Kaufland
    for u in ["https://sklep.kaufland.pl/", "https://sklep.kaufland.pl/oferta/aktualny-tydzien.html"]:
        pg = ctx.new_page()
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000); settle(pg); cookies(pg)
            for _ in range(40):
                pg.mouse.wheel(0, 4000); pg.wait_for_timeout(300)
            res.setdefault("kl", {})[u] = {"links": [l for l in links(pg) if re.search("oferta|gazet|leaflet|promoc|tydzien|kategori", l)], "tiles": pg.evaluate("()=>document.querySelectorAll('a.k-product-tile').length"),
                                           "text": pg.evaluate("()=>document.body.innerText")[:3000]}
            pg.screenshot(path="probe/out/kl_%d.png" % len(res["kl"]))
        except Exception as e: res.setdefault("kl", {})[u] = str(e)
        pg.close()
open("probe/out/bp.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
