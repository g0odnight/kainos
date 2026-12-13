import os, re, json, sys
sys.path.insert(0, "scraper")
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
T = r"""(sel)=>[...document.querySelectorAll(sel)].map(e=>{let s=e,h='';for(let i=0;i<12&&s&&!h;i++,s=s.parentElement){let p=s.previousElementSibling;for(let j=0;j<6&&p&&!h;j++,p=p.previousElementSibling){const x=p.querySelector&&p.querySelector('h1,h2,h3');if(/^H[1-3]$/.test(p.tagName))h=p.innerText;else if(x)h=x.innerText}}
 const a=e.tagName=='A'?e:e.querySelector('a[href]')||e.closest('a');return {t:e.innerText,h:a?a.href:'',sec:(h||'').slice(0,120)}})"""
J = {
 "dino": (["https://marketdino.pl/kategoria/teraz-taniej"], 'a[href*="/produkt/"]'),
 "polo": (["https://polomarket.pl/oferta-lojalnosciowa?category=wszystkie-produkty"], ".product-card"),
 "aldi": (["https://www.aldi.pl/oferty.html"], ".product-tile"),
 "rossmann": (["https://www.rossmann.pl/promocje", "https://www.rossmann.pl/promocje?Page=2"], '[data-testid="product-container"]'),
 "action": (["https://www.action.com/pl-pl/promocja-tygodnia/", "https://www.action.com/pl-pl/promocja-tygodnia/?page=2"], 'a[data-testid="product-card-link"]'),
 "pepco": (["https://pepco.pl/trendy/hity-tygodnia"], 'a[href*="/products/"]'),
}
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", viewport={"width": 1280, "height": 1000}, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    for k, (urls, sel) in J.items():
        out = []
        for u in urls:
            pg = ctx.new_page()
            try:
                pg.goto(u, wait_until="domcontentloaded", timeout=60000)
                try: pg.wait_for_load_state("networkidle", timeout=8000)
                except Exception: pass
                last = 0
                for _ in range(40):
                    pg.mouse.wheel(0, 2500); pg.wait_for_timeout(500)
                    n = pg.evaluate(f"()=>document.querySelectorAll({json.dumps(sel)}).length")
                    if n == last and _ > 8: break
                    last = n
                tl = pg.evaluate(T, sel); out.append({"url": u, "n": len(tl), "tiles": tl})
                more = pg.evaluate("()=>[...document.querySelectorAll('button,a')].filter(e=>/więcej|wiecej|następn|load more|pokaż/i.test(e.innerText||'')).map(e=>e.tagName+' '+(e.innerText||'').trim().slice(0,40)+' '+(e.href||'')).slice(0,10)")
                out[-1]["more"] = more
            except Exception as e: out.append({"url": u, "err": str(e)[:300]})
            pg.close()
        res[k] = out
    # Lidl PL leidiniai
    import scrape
    pg = ctx.new_page()
    pdfs, viewers = scrape.find_pdfs(pg, "https://www.lidl.pl/c/nasze-gazetki/s10008614", r"lidl\.pl/l/pl/gazetki/")
    res["lidl"] = {"viewers": sorted(viewers)[:30], "pdfs": sorted(pdfs)[:10]}
    got = []
    for i, v in enumerate(sorted(viewers)[:3]):
        pp, imgs, js, txt = scrape.crawl_viewer(ctx, v, "LidlPL", i)
        got.append({"v": v, "pdfs": sorted(pp), "json": len(js), "dates": {u: scrape.PDF_DATES.get(u) for u in pp}})
    res["lidl"]["got"] = got
    # Biedronka gazetka
    pg = ctx.new_page(); net = []
    pg.on("response", lambda r: net.append(f"{r.status} {(r.headers.get('content-type') or '')[:25]} {r.url[:200]}"))
    try:
        pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000)
        try: pg.wait_for_load_state("networkidle", timeout=8000)
        except Exception: pass
        links = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href))]")
        g = [l for l in links if "press" in l or "gazetk" in l][:20]
        res["bied_links"] = g
        if g:
            pg.goto([l for l in g if "press" in l][0], wait_until="domcontentloaded", timeout=60000)
            try: pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception: pass
            res["bied_text"] = pg.inner_text("body")[:3000]
    except Exception as e: res["bied_err"] = str(e)[:300]
    res["bied_net"] = [n for n in net if "image" not in n][:120]
open("probe/out/raw.json", "w").write(re.sub(r"(pk|sk)\.eyJ[\w.\-]+|eyJ[\w\-]{20,}\.[\w\-]{20,}\.[\w\-]+|AIza[\w\-]{30,}", "REDACTED", json.dumps(res, indent=1, ensure_ascii=False)))
