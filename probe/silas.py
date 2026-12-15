import os, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL")
    pg = ctx.new_page(); data = []
    pg.on("response", lambda r: data.append(r) if "biedronka.cloud" in r.url and "json" in r.headers.get("content-type", "") else None)
    pg.goto("https://www.biedronka.pl/pl/gazetki", wait_until="domcontentloaded", timeout=60000)
    l = [x for x in pg.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href)") if "/press," in x and "codziennie" in x][0]
    pg.goto(l, wait_until="domcontentloaded", timeout=60000); pg.wait_for_timeout(10000)
    for k, r in enumerate(data):
        try: open(f"probe/out/bj_{k}.json", "wb").write(r.body()); print(r.url)
        except Exception as e: print(e)
    # klik ant pirmo puslapio prekės (jei yra hotspot'ai)
    open("probe/out/html.txt", "w").write(pg.content()[:200000])
