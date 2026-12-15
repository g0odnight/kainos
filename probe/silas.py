import os, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
U = ["https://kaufland.media.schwarz/is/image/schwarz/00060321_P?JGstbGVnYWN5LW9uc2l0ZS0yJA==",
     "https://kaufland.media.schwarz/is/image/schwarz/00060321_P"]
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context()
    for u in U:
        for name, hd in [("none", {}), ("gh", {"Referer": "https://g0odnight.github.io/kainos/"})]:
            r = ctx.request.get(u, headers=hd, fail_on_status_code=False)
            res[u[-30:] + " " + name] = [r.status, r.headers.get("content-type"), len(r.body())]
    pg = ctx.new_page()
    pg.goto("https://g0odnight.github.io/kainos/", wait_until="domcontentloaded")
    for pol in ("", "no-referrer"):
        res["img " + pol] = pg.evaluate("""([u,p])=>new Promise(r=>{const i=new Image();if(p)i.referrerPolicy=p;i.onload=()=>r('ok '+i.naturalWidth);i.onerror=()=>r('err');i.src=u})""", [U[0], pol])
open("probe/out/bp.json", "w").write(json.dumps(res, indent=1))
