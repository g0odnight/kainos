import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
DK = re.compile(r'"([\w]*(?:date|Date|valid|Valid|start|Start|end|End|from|From|until|Until|to|To)[\w]*)"\s*:\s*"?([^",}\]]{4,40})', re.S)
res = {}
def settle(pg, t=12000):
    try: pg.wait_for_load_state("networkidle", timeout=t)
    except Exception: pass
def cookies(pg):
    for sel in ["#onetrust-accept-btn-handler", "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll", "button:has-text('Akceptuj')", "button:has-text('Zaakceptuj')", "button:has-text('Zgadzam')"]:
        try: pg.click(sel, timeout=1200)
        except Exception: pass
SITES = [("rossmann", "https://www.rossmann.pl/promocje?Page=1"), ("polo", "https://www.polomarket.pl/oferta-lojalnosciowa?category=wszystkie-produkty"),
         ("dino", "https://marketdino.pl/kategoria/teraz-taniej"), ("action", "https://www.action.com/pl-pl/promocja-tygodnia/")]
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, url in SITES:
        ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000}); pg = ctx.new_page(); got = []
        def on(r, got=got):
            try:
                if "json" in (r.headers.get("content-type") or ""): got.append((r.url, r.text()))
            except Exception: pass
        pg.on("response", on)
        r = {}
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=90000); settle(pg); cookies(pg); settle(pg, 5000)
            for _ in range(3): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(600)
            r["json"] = [{"url": u[:200], "len": len(t), "dates": list(dict.fromkeys(f"{a}={b}" for a, b in DK.findall(t)))[:25]} for u, t in got]
            html = pg.content()
            r["html_dates"] = list(dict.fromkeys(f"{a}={b}" for a, b in DK.findall(html)))[:40]
            body = pg.evaluate("()=>document.body.innerText")
            r["body_valid"] = [body[max(0, m.start()-80):m.end()+60].replace("\n", " | ") for m in re.finditer(r"(ważn|obowiązuj|oferta od|promocja od|od \d{1,2}\.\d{2})", body, re.I)][:12]
        except Exception as e: r["err"] = str(e)[:300]
        res[name] = r; ctx.close()
    ctx = b.new_context(locale="lt-LT", user_agent=UA)
    rr = ctx.request.get("https://www.rimi.lt/e-parduotuve/lt/produktai/vaisiai-darzoves-ir-geles/vaisiai-ir-uogos/mandarinai/mandarinai-clementines-1-kl-kg/p/211248")
    t = rr.text(); res["rimi_raw"] = {"status": rr.status, "len": len(t), "ctx": [t[max(0, m.start()-200):m.end()+200] for m in re.finditer("galioja", t)][:4]}
    rr = ctx.request.get("https://www.rimi.lt/e-parduotuve/lt/p/211248")
    res["rimi_short"] = {"status": rr.status, "url": rr.url, "has": "galioja nuo" in rr.text()}
open("probe/out/dates2.json", "w").write(json.dumps(res, ensure_ascii=False, indent=1))
