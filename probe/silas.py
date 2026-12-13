import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
U = {
 "biedronka": "https://www.biedronka.pl/pl/gazetki",
 "biedronka2": "https://www.biedronka.pl/pl",
 "lidlpl": "https://www.lidl.pl/c/nasze-gazetki/s10008614",
 "kaufland": "https://www.kaufland.pl/oferta/aktualny-tydzien.html",
 "dino": "https://www.marketdino.pl/gazetki-promocyjne",
 "auchan": "https://www.auchan.pl/pl/gazetki",
 "carrefour": "https://www.carrefour.pl/promocje",
 "netto": "https://www.netto.pl/gazetki/",
 "aldi": "https://www.aldi.pl/oferty.html",
 "stokrotka": "https://www.stokrotka.pl/gazetki",
 "polo": "https://www.polomarket.pl/gazetka",
 "inter": "https://intermarche.pl/gazetki",
 "rossmann": "https://www.rossmann.pl/promocje",
 "hebe": "https://www.hebe.pl/promocje/",
 "pepco": "https://pepco.pl/gazetka",
 "action": "https://www.action.com/pl-pl/nowosci-tego-tygodnia/",
 "blix": "https://blix.pl/",
 "gazetkowo": "https://gazetkowo.pl/",
 "okazjum": "https://www.okazjum.pl/",
 "mojagazetka": "https://www.moja-gazetka.com.pl/",
 "ding": "https://www.ding.pl/",
 "gazetkipromo": "https://www.gazetkipromocyjne.net/",
 "promoceny": "https://www.promoceny.pl/",
 "ofeo": "https://www.ofeo.pl/",
}
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    for k, u in U.items():
        pg = ctx.new_page(); api = []
        pg.on("response", lambda r, api=api: api.append(f"{r.status} {r.request.resource_type} {r.url[:200]}") if r.request.resource_type in ("xhr", "fetch", "document") else None)
        try:
            r = pg.goto(u, wait_until="domcontentloaded", timeout=45000)
            try: pg.wait_for_load_state("networkidle", timeout=8000)
            except Exception: pass
            t = pg.inner_text("body"); h = pg.content()
            open(f"probe/out/{k}.txt", "w").write(t)
            open(f"probe/out/{k}.html", "w").write(re.sub(r"(pk|sk)\.eyJ[\w.\-]+|eyJ[\w\-]{20,}\.[\w\-]{20,}\.[\w\-]+|AIza[\w\-]{30,}", "REDACTED", h))
            links = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href))]")
            open(f"probe/out/{k}_links.txt", "w").write("\n".join(links))
            open(f"probe/out/{k}_api.txt", "w").write("\n".join(api))
            res[k] = dict(status=r.status if r else None, url=pg.url, title=pg.title(), zl=len(re.findall(r"\d+[,.]\d{2}\s*zł", t)), txt=len(t), html=len(h))
        except Exception as e:
            res[k] = dict(err=str(e)[:200])
        pg.close()
open("probe/out/summary.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
