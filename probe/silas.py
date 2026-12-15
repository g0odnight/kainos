import os, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    pg.goto("https://g0odnight.github.io/kainos/", wait_until="networkidle")
    pg.evaluate("localStorage.setItem('cc',JSON.stringify('PL'))"); pg.reload(wait_until="networkidle"); pg.wait_for_timeout(3000)
    res["n"] = pg.evaluate("()=>[DB.rows.length, DB.rows.filter(r=>r.s=='Kaufland').length, DB.rows.filter(r=>r.s=='Kaufland'&&r.img).length, (DB.rows.find(r=>r.s=='Kaufland')||{}).img]")
    pg.evaluate("()=>{const r=DB.rows.find(r=>r.s=='Kaufland'&&r.img);detail(r.id)}"); pg.wait_for_timeout(3000)
    pg.screenshot(path="probe/out/det_k.png")
    res["html"] = pg.evaluate("()=>document.querySelector('#sheet').innerHTML.slice(0,1500)")
open("probe/out/bp.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
