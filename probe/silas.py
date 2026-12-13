import os, re, json, sys, subprocess, tempfile, urllib.request
sys.path.insert(0, "scraper")
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
import scrape
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=scrape.UA, viewport={"width": 1280, "height": 1000})
    for i, v in enumerate(["https://leaflets.kaufland.com/pl-PL/PL_pl_KDZ_1060_PL50-LFT/ar/1060", "https://leaflets.kaufland.com/pl-PL/PL_pl_Inlet2_1060_PL50/ar/1060"]):
        pp, imgs, js, txt = scrape.crawl_viewer(ctx, v, "Kaufland", i)
        res[f"kv{i}"] = {"pdfs": sorted(pp), "json": len(js), "dates": {u: scrape.PDF_DATES.get(u) for u in pp}, "jsample": js[:10]}
        for u in sorted(pp)[:1]:
            body = ctx.request.get(u, timeout=300000).body()
            open(f"probe/out/k{i}.pdf", "wb").write(body) if len(body) < 30e6 else None
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(body); f.flush()
                t = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
            open(f"probe/out/k{i}.txt", "w").write(t[:200000])
    pg = ctx.new_page()
    pg.goto("https://sklep.kaufland.pl/oferta/przeglad.html", wait_until="domcontentloaded", timeout=60000)
    try: pg.wait_for_load_state("networkidle", timeout=10000)
    except Exception: pass
    for _ in range(10): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(400)
    res["kprzeglad"] = {"text": pg.inner_text("body")[:6000], "links": pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href))]")[:150]}
    pg.close()
# Biedronka OCR bandymas
urls = ["https://images.biedronka.cloud/api/v1/cdn-cgi/r2/leaflet-prod/images/2026_ROK/2026_FOOD/2026_FOOD_T51/2026_FOOD_T51A/2026_FOOD_T51A_PODSTAWA/2026_FOOD_T51_A_PODSTAWA_P0%d_odppxodcgd.png" % n for n in (2, 4, 6)]
for k, u in enumerate(urls):
    try:
        data = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.biedronka.pl/"}), timeout=60).read()
        open(f"probe/out/b{k}.png", "wb").write(data)
        t = subprocess.run(["tesseract", f"probe/out/b{k}.png", "stdout", "-l", "pol", "--psm", "11"], capture_output=True, text=True).stdout
        open(f"probe/out/b{k}.txt", "w").write(t)
    except Exception as e: res[f"b{k}"] = str(e)
open("probe/out/kb3.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
