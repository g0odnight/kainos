import os, re, json, sys
sys.path.insert(0, "scraper")
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
import scrape
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=scrape.UA, viewport={"width": 1280, "height": 1000})
    # Kaufland – oficiali leidinių platforma
    for u in ["https://leaflets.kaufland.com/pl-PL/", "https://leaflets.kaufland.com/pl-PL/index"]:
        pg = ctx.new_page(); net = []
        pg.on("response", lambda r, net=net: net.append(f"{r.status} {(r.headers.get('content-type') or '')[:25]} {r.url[:220]}"))
        try:
            r = pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            try: pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception: pass
            links = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href+' | '+(a.innerText||'').replace(/\\s+/g,' ').slice(0,60)))]")
            res[u] = {"status": r.status if r else None, "title": pg.title(), "text": pg.inner_text("body")[:1500], "links": links[:80], "net": [n for n in net if not re.search(r"\.(css|woff2?|js)(\?|$)|image/", n)][:60]}
        except Exception as e: res[u] = {"err": str(e)[:300]}
        pg.close()
    # Biedronka – leidinio peržiūra
    pg = ctx.new_page(); net = []
    pg.on("response", lambda r: net.append(f"{r.status} {(r.headers.get('content-type') or '')[:25]} {r.url[:220]}"))
    try:
        pg.goto("https://www.biedronka.pl/pl/press,id,j42pj40y2,title,codziennie-niskie-ceny-p-oferta-od-14-12", wait_until="domcontentloaded", timeout=60000)
        try: pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception: pass
        for _ in range(6): pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(1200)
        res["bied_frames"] = [f.url for f in pg.frames]
        res["bied_html_imgs"] = pg.evaluate("()=>[...document.querySelectorAll('img,canvas,iframe')].map(e=>e.tagName+' '+(e.src||'')+' '+e.width+'x'+e.height).slice(0,40)")
    except Exception as e: res["bied_err"] = str(e)[:300]
    res["bied_net"] = [n for n in net if not re.search(r"\.(css|woff2?)(\?|$)|google|cookielaw|typekit|gtm|analytics", n)][-120:]
open("probe/out/kb.json", "w").write(re.sub(r"(pk|sk)\.eyJ[\w.\-]+|eyJ[\w\-]{20,}\.[\w\-]{20,}\.[\w\-]+|AIza[\w\-]{30,}", "REDACTED", json.dumps(res, indent=1, ensure_ascii=False)))
