import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
U = {
 "biedronka": ["https://www.biedronka.pl/pl", "https://www.biedronka.pl/pl/promocje", "https://www.biedronka.pl/pl/oferta-tygodnia"],
 "lidl": ["https://www.lidl.pl/", "https://www.lidl.pl/c/oferty-tygodnia/a10010386"],
 "dino": ["https://marketdino.pl/", "https://marketdino.pl/gazetka"],
 "auchan": ["https://www.auchan.pl/pl/promocje", "https://zakupy.auchan.pl/promocje"],
 "netto": ["https://www.netto.pl/", "https://www.netto.pl/oferta/"],
 "stokrotka": ["https://stokrotka.pl/promocje", "https://stokrotka.pl/gazetki"],
 "polo": ["https://polomarket.pl/", "https://polomarket.pl/promocje"],
 "inter": ["https://intermarche.pl/", "https://intermarche.pl/promocje"],
 "pepco": ["https://pepco.pl/", "https://pepco.pl/nowosci"],
 "action": ["https://www.action.com/pl-pl/", "https://www.action.com/pl-pl/oferty-tygodnia/"],
 "aldi": ["https://www.aldi.pl/oferty.html"],
 "rossmann": ["https://www.rossmann.pl/promocje"],
}
KW = re.compile(r"promoc|ofert|gazet|okazj|nowo|tydzie|wyprzed|hit|sale|produkt|katalog", re.I)
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    for k, us in U.items():
        for i, u in enumerate(us):
            pg = ctx.new_page()
            try:
                r = pg.goto(u, wait_until="domcontentloaded", timeout=45000)
                try: pg.wait_for_load_state("networkidle", timeout=8000)
                except Exception: pass
                for _ in range(3): pg.mouse.wheel(0, 4000); pg.wait_for_timeout(600)
                t = pg.inner_text("body")
                links = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href+' | '+(a.innerText||'').replace(/\\s+/g,' ').trim().slice(0,60)))]")
                kl = [l for l in links if KW.search(l)]
                res[f"{k}{i}"] = dict(url=u, final=pg.url, status=r.status if r else None, title=pg.title(), zl=len(re.findall(r"\d+[,.]\d{2}\s*zł|\d+\s*zł", t)), links=kl[:60], sample=re.sub(r"\s+", " ", t)[:1500])
            except Exception as e:
                res[f"{k}{i}"] = dict(url=u, err=str(e)[:200])
            pg.close()
open("probe/out/official.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
