import os, re, json
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36"
U = ["https://api.akcijuseklys.lt/images/crop/br_9df5a86d/7/dl_470bf246?b=eEs3bVEzdlA6NDk5LDY1LDcwNiw1MzI",
     "https://cdn.akcijuseklys.lt/brochures/br_9df5a86d/page_7.webp",
     "https://offers.maxima.lt/media/MarketingOffer/6b20e8f9357ff.png",
     "https://rimibaltic-res.cloudinary.com/image/upload/b_white,c_limit,dpr_2.0,f_auto,q_auto,w_400/d_ecommerce:backend-fallback.png/MAT_211248_KGM_LT"]
res = []
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(user_agent=UA)
    for u in U:
        for ref in (None, "https://g0odnight.github.io/kainos/"):
            h = {"Origin": "https://g0odnight.github.io"}
            if ref: h["Referer"] = ref
            try:
                r = ctx.request.get(u, headers=h, timeout=30000)
                res.append({"u": u, "ref": ref, "st": r.status, "ct": r.headers.get("content-type"), "len": len(r.body()), "acao": r.headers.get("access-control-allow-origin"), "cache": r.headers.get("cache-control")})
            except Exception as e: res.append({"u": u, "err": str(e)[:200]})
    # tikra naršyklė: <img> iš svetimo puslapio
    pg = ctx.new_page(); pg.set_content("<html><body>" + "".join(f'<img src="{u}" referrerpolicy="no-referrer">' for u in U) + "</body></html>")
    pg.wait_for_timeout(6000)
    res.append({"img_natural": pg.evaluate("()=>[...document.images].map(i=>[i.naturalWidth,i.naturalHeight])")})
    b.close()
open("probe/out/img2.json", "w").write(json.dumps(res, ensure_ascii=False, indent=1))
