import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = {}
def settle(pg, t=12000):
    try: pg.wait_for_load_state("networkidle", timeout=t)
    except Exception: pass
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
    pg = ctx.new_page(); got = []
    def on(r):
        if "kloffers" in r.url or "klstorebygeo" in r.url or (".json" in r.url and "sklep.kaufland.pl" in r.url):
            try: got.append((r.url, r.body()))
            except Exception: pass
    pg.on("response", on)
    allj = []
    pg.on("response", lambda r: allj.append([r.url[:200], r.headers.get("content-type", "")]) if "json" in r.headers.get("content-type", "") else None)
    for u in ("https://sklep.kaufland.pl/gazeta-reklamowa.html", "https://sklep.kaufland.pl/oferta/aktualny-tydzien.html"):
        pg.goto(u, wait_until="domcontentloaded", timeout=60000); settle(pg)
        try: pg.click("#onetrust-accept-btn-handler", timeout=2000)
        except Exception: pass
        settle(pg); pg.wait_for_timeout(4000)
    res["allj"] = allj
    res["cats"] = pg.evaluate("()=>[...document.querySelectorAll('a[href*=kloffer-category]')].map(a=>[a.innerText.trim(),a.href])")
    for k, (u, body) in enumerate(got):
        fn = f"probe/out/kj_{k}.json"; open(fn, "wb").write(body); res.setdefault("json", []).append([u, len(body), fn])
    pg.close()
open("probe/out/bp.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
