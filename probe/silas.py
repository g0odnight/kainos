import os, re, json, sys
os.makedirs("probe/out", exist_ok=True)
sys.path.insert(0, "scraper")
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = {}
TILES = """(sel)=>[...document.querySelectorAll(sel)].map(e=>{const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);const lt=[];let n;while(n=w.nextNode()){const t=n.textContent.trim();if(t)lt.push(t)}
 const ids=[];let p=e;while(p){if(p.id)ids.push(p.id);p=p.parentElement}return {lt:lt.join('\\n'),h:e.href||'',ids:ids.slice(0,4)}})"""
def links(pg):
    return list(dict.fromkeys(pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href.split('#')[0])")))
def settle(pg, t=12000):
    try: pg.wait_for_load_state("networkidle", timeout=t)
    except Exception: pass
def cookies(pg):
    for sel in ["#onetrust-accept-btn-handler", "button:has-text('Akceptuj')", "button:has-text('Zgadzam')"]:
        try: pg.click(sel, timeout=1500)
        except Exception: pass
def scroll(pg, n=40):
    last = 0
    for _ in range(n):
        pg.mouse.wheel(0, 5000); pg.wait_for_timeout(350)
        h = pg.evaluate("document.body.scrollHeight")
        if h == last: break
        last = h
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
    # Biedronka: alkoholio leidinys su patvirtinimu, API laukai
    pg = ctx.new_page(); data = []
    pg.on("response", lambda r: data.append(r) if "leaflet-api" in r.url else None)
    pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000); settle(pg)
    adult = [l for l in links(pg) if "/pressadult" in l]
    if adult:
        pg.goto(adult[0], wait_until="domcontentloaded", timeout=60000); settle(pg)
        for sel in ("button:has-text('TAK')", "a:has-text('TAK')", "text=TAK"):
            try: pg.click(sel, timeout=3000); res["tak"] = sel; break
            except Exception: pass
        settle(pg); pg.wait_for_timeout(3000); settle(pg)
        res["adult_url"] = pg.url
        pg.screenshot(path="probe/out/adult.png")
    for r in data:
        try:
            j = r.json(); res.setdefault("api", []).append({"url": r.url, "keys": list(j.keys()), "meta": {k: v for k, v in j.items() if not isinstance(v, (list, dict))}, "n": len(j.get("images_desktop") or [])})
        except Exception as e: res.setdefault("api", []).append({"url": r.url, "err": str(e)[:100]})
    pg.close()
    # Kaufland
    pg = ctx.new_page()
    pg.goto("https://sklep.kaufland.pl/oferta/przeglad.html", wait_until="domcontentloaded", timeout=60000); settle(pg); cookies(pg)
    res["przeglad_links"] = [l for l in links(pg) if "kloffer" in l]
    res["przeglad_text"] = pg.evaluate("()=>document.body.innerText")[:5000]
    pg.screenshot(path="probe/out/k_przeglad.png", full_page=False)
    pg.close()
    for name, u in [("akt", "https://sklep.kaufland.pl/oferta/aktualny-tydzien.html"), ("next", "https://sklep.kaufland.pl/oferta/przeglad.html?kloffer-week=next"),
                    ("barek", "https://sklep.kaufland.pl/oferta/barek-kauflandu.html"), ("boze", "https://sklep.kaufland.pl/oferta/boze-narodzenie.html"),
                    ("xtra", "https://sklep.kaufland.pl/oferta/strefa-korzysci-xtra.html?klxtra-category=products&klxtra-couponType=2")]:
        pg = ctx.new_page()
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000); settle(pg); cookies(pg); scroll(pg)
            t = pg.evaluate(TILES, "a.k-product-tile")
            res[name] = {"n": len(t), "url": pg.url, "head": pg.evaluate("()=>document.body.innerText")[:1500]}
            open(f"probe/out/k_{name}.json", "w").write(json.dumps(t, ensure_ascii=False))
        except Exception as e: res[name] = str(e)[:200]
        pg.close()
    # leidinys
    pg = ctx.new_page(); net = []
    pg.on("response", lambda r: net.append((r.url, r.headers.get("content-type", ""))))
    pg.goto("https://sklep.kaufland.pl/gazeta-reklamowa.html", wait_until="domcontentloaded", timeout=60000); settle(pg); cookies(pg)
    res["gazeta_links"] = [l for l in links(pg) if re.search("gazet|leaflet|catalog|katalog|pdf", l, re.I)][:80]
    res["gazeta_text"] = pg.evaluate("()=>document.body.innerText")[:3000]
    pg.screenshot(path="probe/out/k_gazeta.png")
    res["gazeta_net"] = [x for x in net if re.search(r"json|pdf", x[1]) or re.search(r"leaflet|catalog|\.pdf", x[0])][:80]
    pg.close()
open("probe/out/bp.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
