import os, re, json, sys
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
JS = r"""()=>{const m=new Map();for(const e of document.querySelectorAll('body *')){if(e.children.length>2)continue;const t=(e.textContent||'').trim();if(!/^\d{1,4},\d{2}$/.test(t))continue;
 let p=e;for(let i=0;i<9&&p;i++,p=p.parentElement){if((p.innerText||'').length>40&&p.querySelector('img'))break}if(!p)continue;
 const k=p.tagName+'.'+String(p.className).split(' ').slice(0,2).join('.');const a=m.get(k)||{n:0,s:[]};a.n++;if(a.s.length<3)a.s.push(p.innerText.slice(0,300));m.set(k,a)}
 return [...m.entries()].sort((a,b)=>b[1].n-a[1].n).slice(0,5)}"""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
    for u in ["https://sklep.kaufland.pl/oferta/aktualny-tydzien.html", "https://sklep.kaufland.pl/oferta/przeglad.html"]:
        pg = ctx.new_page()
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            try: pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception: pass
            for t in ("Akceptuj wszystkie", "Zaakceptuj wszystkie", "Zgadzam się"):
                try: pg.get_by_role("button", name=t).first.click(timeout=1500); break
                except Exception: pass
            try: pg.get_by_text("Pokaż całą ofertę").first.click(timeout=3000); pg.wait_for_timeout(3000)
            except Exception as e: res[u + "_click"] = str(e)[:100]
            for _ in range(15): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(500)
            res[u] = {"final": pg.url, "tiles": pg.evaluate(JS), "nav": [l for l in pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href],button')].map(a=>(a.href||'')+' | '+(a.innerText||'').replace(/\\s+/g,' ').trim().slice(0,50)))]") if "kloffer" in l or "kategori" in l.lower()][:80]}
        except Exception as e: res[u] = {"err": str(e)[:300]}
        pg.close()
open("probe/out/kauf.json", "w").write(json.dumps(res, indent=1, ensure_ascii=False))
