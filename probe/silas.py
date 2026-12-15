import os
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
base = "https://images.biedronka.cloud/api/v1/cdn-cgi/r2/leaflet-prod/images/2026_ROK/2026_FOOD/2026_FOOD_T51/2026_FOOD_T51A/2026_FOOD_T51A_PODSTAWA/2026_FOOD_T51_A_PODSTAWA_P%02d_odppxodcgd.png"
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context()
    for n in range(1, 13):
        r = ctx.request.get(base % n, headers={"Referer": "https://www.biedronka.pl/"}, fail_on_status_code=False)
        if r.ok: open(f"probe/out/P{n:02d}.png", "wb").write(r.body())
