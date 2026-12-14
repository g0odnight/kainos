import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
    pg = ctx.new_page()
    pg.goto("https://www.biedronka.pl/pl/nowa-oferta", wait_until="domcontentloaded", timeout=60000)
    try: pg.wait_for_load_state("networkidle", timeout=10000)
    except Exception: pass
    res["nowa_links"] = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href+' | '+(a.innerText||'').replace(/\\s+/g,' ').trim().slice(0,40)))]")
    pg.close()
    cand = ["https://www.biedronka.pl/pl/codziennie-niskie-ceny-14-12", "https://www.biedronka.pl/pl/w-tym-tygodniu", "https://www.biedronka.pl/pl/owoce-warzywa"]
    cand += [l.split(" | ")[0] for l in res["nowa_links"] if "Zobacz" in l][:3]
    for u in cand:
        pg = ctx.new_page()
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            try: pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception: pass
            for _ in range(15):
                try: pg.get_by_text(re.compile("^(Pokaż więcej|Załaduj więcej|Więcej produktów)$", re.I)).first.click(timeout=1500); pg.wait_for_timeout(1000)
                except Exception: break
            for _ in range(12): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(400)
            t = pg.inner_text("body")
            res[u] = {"final": pg.url, "text": t[:6000], "html_tile": pg.evaluate(r"""()=>{const e=[...document.querySelectorAll('*')].find(x=>x.children.length<4&&/^\d{1,3}\s*\n?\s*\d{2}$/.test((x.innerText||'').trim()));if(!e)return '';let p=e;for(let i=0;i<7&&p.parentElement;i++)p=p.parentElement;return p.outerHTML.slice(0,4000)}"""),
                      "links": [l for l in pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href))]") if "product" in l or "produkt" in l][:20]}
        except Exception as e: res[u] = {"err": str(e)[:300]}
        pg.close()
open("probe/out/bied2.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
