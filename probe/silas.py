import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
DATE = re.compile(r"(\d{1,2}[./]\d{1,2}(?:[./]\d{2,4})?|\d{4}-\d{2}-\d{2})")
res = {}
def settle(pg, t=12000):
    try: pg.wait_for_load_state("networkidle", timeout=t)
    except Exception: pass
def cookies(pg):
    for sel in ["#onetrust-accept-btn-handler", "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll", "button:has-text('Akceptuj')", "button:has-text('Sutinku')", "button:has-text('Priimti')", "button:has-text('Zaakceptuj')", "button:has-text('Zgadzam')"]:
        try: pg.click(sel, timeout=1200)
        except Exception: pass
SITES = [
  ("rimi", "https://www.rimi.lt/e-parduotuve/lt/akcijos", ".js-product-container, .card", "lt"),
  ("polo", "https://www.polomarket.pl/oferta-lojalnosciowa?category=wszystkie-produkty", ".product-card", "pl"),
  ("rossmann", "https://www.rossmann.pl/promocje?Page=1", "[data-testid=\"product-container\"]", "pl"),
  ("action", "https://www.action.com/pl-pl/promocja-tygodnia/", "a[data-testid=\"product-card-link\"]", "pl"),
  ("dino", "https://marketdino.pl/kategoria/teraz-taniej", "a[href*=\"/produkt/\"]", "pl"),
]
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, url, sel, loc in SITES:
        ctx = b.new_context(locale="lt-LT" if loc == "lt" else "pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
        pg = ctx.new_page(); r = {}
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=90000); settle(pg); cookies(pg); settle(pg, 5000)
            for _ in range(4): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(500)
            cards = pg.evaluate("(s)=>[...document.querySelectorAll(s)].slice(0,6).map(e=>e.outerHTML.slice(0,6000))", sel)
            r["n"] = len(cards); r["cards"] = cards
            body = pg.evaluate("()=>document.body.innerText")
            r["body_dates"] = list(dict.fromkeys(m.group(0) for m in DATE.finditer(body)))[:40]
            r["body_ctx"] = [body[max(0, m.start()-80):m.end()+40].replace("\n", " | ") for m in DATE.finditer(body)][:25]
            href = pg.evaluate("(s)=>{const e=document.querySelector(s);if(!e)return null;const a=e.tagName=='A'?e:e.querySelector('a[href]');return a?a.href:null}", sel)
            r["href"] = href
            if href:
                pg.goto(href, wait_until="domcontentloaded", timeout=90000); settle(pg)
                t = pg.evaluate("()=>document.body.innerText")
                r["prod_ctx"] = [t[max(0, m.start()-100):m.end()+50].replace("\n", " | ") for m in DATE.finditer(t)][:25]
                r["prod_text"] = t[:3000]
        except Exception as e: r["err"] = str(e)[:300]
        res[name] = r; ctx.close()
open("probe/out/dates.json", "w").write(json.dumps(res, ensure_ascii=False, indent=1))
