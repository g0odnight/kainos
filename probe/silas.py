import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
U = {
 "bied_nowa": "https://www.biedronka.pl/pl/nowa-oferta",
 "bied_przem": "https://www.biedronka.pl/pl/artykuly-przemyslowe",
 "bied_karta": "https://www.biedronka.pl/pl/oferta-z-karta-moja-biedronka",
 "bied_press": "https://www.biedronka.pl/pl/press,id,j42pj40y2,title,codziennie-niskie-ceny-p-oferta-od-14-12",
 "lidl_promo": "https://www.lidl.pl/c/promocje/s10076831",
 "lidl_gaz": "https://www.lidl.pl/c/nasze-gazetki/s10008614",
 "dino_gaz": "https://marketdino.pl/gazetki/lista/standard",
 "dino_home": "https://marketdino.pl/",
 "stok_spec": "https://stokrotka.pl/oferta/akcje-promocyjne/specjal-tygodnia/",
 "stok_gaz": "https://stokrotka.pl/oferta/gazetki-promocyjne/supermarket-1498.html",
 "polo": "https://polomarket.pl/oferta-lojalnosciowa?category=wszystkie-produkty",
 "polo_gaz": "https://polomarket.pl/gazetka/1355",
 "inter_gaz": "https://intermarche.pl/gazetka/6b180941324278001dae0912",
 "pepco": "https://pepco.pl/trendy/hity-tygodnia",
 "action": "https://www.action.com/pl-pl/promocja-tygodnia/",
 "aldi": "https://www.aldi.pl/oferty.html",
 "rossmann": "https://www.rossmann.pl/promocje",
 "netto_gaz": "https://netto.pl/gazetka-netto/",
}
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", viewport={"width": 1280, "height": 1000}, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    for k, u in U.items():
        pg = ctx.new_page(); docs = []
        pg.on("response", lambda r, docs=docs: docs.append(r.url[:160]) if r.request.resource_type in ("xhr", "fetch") and r.url.split("/")[2].split(".")[-2] in u else None)
        try:
            r = pg.goto(u, wait_until="domcontentloaded", timeout=45000)
            try: pg.wait_for_load_state("networkidle", timeout=8000)
            except Exception: pass
            for _ in range(10): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(500)
            t = pg.inner_text("body")
            links = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href))]")
            pdf = [l for l in links if ".pdf" in l.lower()]
            res[k] = dict(url=u, final=pg.url, status=r.status if r else None, zl=len(re.findall(r"\d+[,.]\d{2}\s*zł|\d+\s*zł", t)), pdfs=pdf[:10], xhr=docs[:25], text=re.sub(r"[ \t]+", " ", t)[:7000])
        except Exception as e:
            res[k] = dict(url=u, err=str(e)[:200])
        pg.close()
open("probe/out/official2.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
