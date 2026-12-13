import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
RED = lambda s: re.sub(r"(pk|sk)\.eyJ[\w.\-]+|eyJ[\w\-]{20,}\.[\w\-]{20,}\.[\w\-]+|AIza[\w\-]{30,}", "REDACTED", s)
def run(ctx, name, urls, keep):
    caps = []
    pg = ctx.new_page()
    def on(r):
        if not re.search(keep, r.url): return
        try: body = r.text()
        except Exception: body = ""
        caps.append({"url": r.url, "method": r.request.method, "post": (r.request.post_data or "")[:3000], "status": r.status, "body": body[:60000]})
    pg.on("response", on)
    texts = []
    for u in urls:
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=45000)
            try: pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception: pass
            for _ in range(4):
                pg.mouse.wheel(0, 3000); pg.wait_for_timeout(800)
            texts.append(u + "\n" + pg.inner_text("body")[:20000])
            links = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href))]")
            texts.append("LINKS\n" + "\n".join(links[:400]))
        except Exception as e: texts.append(u + " ERR " + str(e)[:200])
    open(f"probe/out/{name}_caps.json", "w").write(RED(json.dumps(caps, ensure_ascii=False, indent=0)))
    open(f"probe/out/{name}_text.txt", "w").write(RED("\n\n".join(texts)))
    pg.close()
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    run(ctx, "gzk", ["https://www.gazetkowo.pl/sieci-handlowe/biedronka", "https://www.gazetkowo.pl/gazetki-promocyjne/spozywcze/biedronka/gazetka-23", "https://www.gazetkowo.pl/produkty/kategoria/spozywcze"], r"promotons|gazetkowo\.pl/api")
    run(ctx, "blix", ["https://blix.pl/sklep/biedronka/"], r"blix\.pl/(pins|api|leaflet|autocomplete)")
    run(ctx, "ding", ["https://ding.pl/biedronka,79", "https://ding.pl/oferty"], r"api\.ding\.pl")
