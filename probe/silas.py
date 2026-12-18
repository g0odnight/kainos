import os, re, json, html as H
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = {}
def safe(k, f):
    try: res[k] = f()
    except Exception as e: res[k] = "ERR " + str(e)[:300]
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="lt-LT", user_agent=UA, viewport={"width": 1280, "height": 1000}); pg = ctx.new_page()
    # 1. akcijuseklys: leidinio JSON struktūra (ar yra nuotraukos / koordinatės)
    def ak(slug):
        base = "https://www.akcijuseklys.lt"
        t = ctx.request.get(f"{base}/parduotuve/{slug}", timeout=60000).text()
        links = list(dict.fromkeys(re.findall(r'href="(/parduotuve/' + slug + r'/br_[0-9a-f]+)"', t)))
        out = {"links": links[:5]}
        t2 = ctx.request.get(base + links[0], timeout=60000).text()
        m = re.search(r"<script[^>]*>(\{\"pages\".*?)</script>", t2, re.S)
        d = json.loads(m.group(1))
        out["keys"] = list(d.keys())
        out["pages0"] = json.dumps(d.get("pages", [])[:2], ensure_ascii=False)[:1500]
        out["n_pages"] = len(d.get("pages", []))
        out["deals"] = d.get("deals", [])[:4]
        out["n_deals"] = len(d.get("deals", []))
        out["imgs"] = re.findall(r'<img[^>]+src="([^"]+)"', t2)[:15]
        return out
    for s in ("lidl", "maxima", "rimi"): safe("ak_" + s, lambda s=s: ak(s))
    # 2. Rimi e. parduotuvės akcijų kortelės
    def rimi():
        pg.goto("https://www.rimi.lt/e-parduotuve/lt/akcijos?pageSize=100", wait_until="domcontentloaded", timeout=90000)
        try: pg.wait_for_load_state("networkidle", timeout=12000)
        except Exception: pass
        return pg.evaluate("()=>[...document.querySelectorAll('.js-product-container')].slice(0,3).map(e=>e.outerHTML.slice(0,4000))")
    safe("rimi", rimi)
    # 3. Maxima pasiūlymų kortelės
    def mx():
        pg.goto("https://www.maxima.lt/pasiulymai", wait_until="domcontentloaded", timeout=90000)
        try: pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception: pass
        for _ in range(3): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(700)
        return {"n": pg.evaluate("()=>document.querySelectorAll('.offer-card').length"),
                "cards": pg.evaluate("()=>[...document.querySelectorAll('.offer-card')].slice(0,3).map(e=>e.outerHTML.slice(0,4000))")}
    safe("maxima", mx)
    # 4. Lidl leidinio nuorodos ir PDF
    def lidl():
        pg.goto("https://www.lidl.lt/c/kainu-leidiniai/s10020254", wait_until="domcontentloaded", timeout=90000)
        try: pg.wait_for_load_state("networkidle", timeout=12000)
        except Exception: pass
        hrefs = sorted(set(pg.eval_on_selector_all("a[href]", "e=>e.map(x=>x.href)")))
        v = [h for h in hrefs if re.search(r"lidl\.lt/l/lt/leidinys/", h)]
        out = {"viewers": v[:8]}
        if v:
            got = []
            pg.on("response", lambda r: got.append(r.url) if re.search(r"\.pdf|leaflet|flyer|api", r.url, re.I) else None)
            pg.goto(v[0], wait_until="domcontentloaded", timeout=90000)
            try: pg.wait_for_load_state("networkidle", timeout=15000)
            except Exception: pass
            out["net"] = got[:60]
            out["pdf"] = [h for h in pg.eval_on_selector_all("a[href]", "e=>e.map(x=>x.href)") if ".pdf" in h.lower()][:5]
        return out
    safe("lidl", lidl)
    b.close()
open("probe/out/img.json", "w").write(json.dumps(res, ensure_ascii=False, indent=1))
