import os, re, json, sys
sys.path.insert(0, "scraper")
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
import scrape
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=scrape.UA, viewport={"width": 1280, "height": 1000})
    for u in ["https://sklep.kaufland.pl/gazeta-reklamowa.html", "https://sklep.kaufland.pl/oferta.html"]:
        pg = ctx.new_page(); net = []
        pg.on("response", lambda r, net=net: net.append(f"{r.status} {(r.headers.get('content-type') or '')[:25]} {r.url[:220]}"))
        try:
            r = pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            try: pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception: pass
            links = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href+' | '+(a.innerText||'').replace(/\\s+/g,' ').slice(0,60)))]")
            res[u] = {"status": r.status if r else None, "title": pg.title(), "text": pg.inner_text("body")[:2500], "links": [l for l in links if re.search(r"leaflet|gazet|oferta|pdf", l, re.I)][:80], "net": [n for n in net if not re.search(r"\.(css|woff2?|js)(\?|$)|image/", n)][:60]}
        except Exception as e: res[u] = {"err": str(e)[:300]}
        pg.close()
    # Biedronka: puslapio paties įkeliamas leidinio JSON
    pg = ctx.new_page(); bodies = []
    def on(r):
        if "leaflet-api" in r.url:
            try: bodies.append({"url": r.url, "body": r.text()[:80000]})
            except Exception: pass
    pg.on("response", on)
    pg.goto("https://www.biedronka.pl/pl/press,id,j42pj40y2,title,codziennie-niskie-ceny-p-oferta-od-14-12", wait_until="domcontentloaded", timeout=60000)
    try: pg.wait_for_load_state("networkidle", timeout=15000)
    except Exception: pass
    res["bied"] = bodies
open("probe/out/kb2.json", "w").write(re.sub(r"(pk|sk)\.eyJ[\w.\-]+|eyJ[\w\-]{20,}\.[\w\-]{20,}\.[\w\-]+|AIza[\w\-]{30,}", "REDACTED", json.dumps(res, indent=1, ensure_ascii=False)))
