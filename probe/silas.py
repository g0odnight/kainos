import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000}); pg = ctx.new_page(); got = []
    pg.on("response", lambda r: got.append(r) if "productscatalog/api/v1/Catalog" in r.url else None)
    pg.goto("https://www.rossmann.pl/promocje?Page=2", wait_until="domcontentloaded", timeout=90000)
    try: pg.wait_for_load_state("networkidle", timeout=12000)
    except Exception: pass
    for _ in range(3): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(600)
    res["urls"] = [r.url for r in got]
    for r in got[:2]:
        try:
            j = r.json(); s = json.dumps(j, ensure_ascii=False)
            i = s.find("promotionFrom"); res.setdefault("snip", []).append(s[max(0, i - 3000):i + 600]); res.setdefault("keys", []).append(list(j.keys()) if isinstance(j, dict) else "list")
        except Exception as e: res.setdefault("err", []).append(str(e))
    res["tiles"] = pg.evaluate("()=>[...document.querySelectorAll('[data-testid=\"product-container\"]')].slice(0,3).map(e=>({self:e.getAttribute('data-sku'),inner:(e.querySelector('[data-sku]')||{}).outerHTML?.slice(0,200),closest:(e.closest('[data-sku]')||{}).outerHTML?.slice(0,200),txt:e.innerText.slice(0,150)}))")
    res["n_tiles"] = pg.evaluate("()=>document.querySelectorAll('[data-testid=\"product-container\"]').length")
open("probe/out/ross.json", "w").write(json.dumps(res, ensure_ascii=False, indent=1))
