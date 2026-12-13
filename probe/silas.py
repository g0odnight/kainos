import os, re, json, urllib.request
os.makedirs("probe/out", exist_ok=True)
from playwright.sync_api import sync_playwright
U = {
 "dino": "https://marketdino.pl/",
 "polo": "https://polomarket.pl/oferta-lojalnosciowa?category=wszystkie-produkty",
 "aldi": "https://www.aldi.pl/oferty.html",
 "rossmann": "https://www.rossmann.pl/promocje",
 "action": "https://www.action.com/pl-pl/promocja-tygodnia/",
 "pepco": "https://pepco.pl/trendy/hity-tygodnia",
 "lidl": "https://www.lidl.pl/c/promocje/s10076831",
 "lidlgaz": "https://www.lidl.pl/c/nasze-gazetki/s10008614",
 "auchan": "https://zakupy.auchan.pl/promocje",
}
JS = r"""()=>{
 const tiles=new Map();
 const els=[...document.querySelectorAll('body *')].filter(e=>e.children.length<=3&&/\d/.test(e.textContent)&&/(zł|\d\s*\d{2}\s*$)/.test(e.textContent.trim())&&e.textContent.length<40);
 for(const e of els){let p=e;for(let i=0;i<8&&p;i++,p=p.parentElement){if(p.querySelector('img')&&p.textContent.length>25)break}
   if(!p)continue;const cls=p.tagName+'.'+(p.className&&p.className.baseVal===undefined?p.className:'').toString().split(' ').slice(0,3).join('.');
   const a=tiles.get(cls)||{n:0,samples:[]};a.n++;if(a.samples.length<2)a.samples.push(p.outerHTML.slice(0,2500));tiles.set(cls,a)}
 return [...tiles.entries()].sort((a,b)=>b[1].n-a[1].n).slice(0,4)}"""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", viewport={"width": 1280, "height": 1000}, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
    for k, u in U.items():
        pg = ctx.new_page()
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=45000)
            try: pg.wait_for_load_state("networkidle", timeout=8000)
            except Exception: pass
            for _ in range(10): pg.mouse.wheel(0, 3000); pg.wait_for_timeout(400)
            nav = pg.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href+' | '+(a.innerText||'').replace(/\\s+/g,' ').trim().slice(0,50)))]")
            res[k] = dict(tiles=pg.evaluate(JS), nav=[n for n in nav if re.search(r"tanie|promoc|ofert|gazet|katalog|okazj|\.pdf|flyer", n, re.I)][:80])
        except Exception as e: res[k] = dict(err=str(e)[:300])
        pg.close()
try:
    req = urllib.request.Request("https://mobile.intermarche.pl/files/e42c9c805e7366fe21cd728a0625778c.pdf", headers={"User-Agent": "Mozilla/5.0"})
    open("probe/out/inter.pdf", "wb").write(urllib.request.urlopen(req, timeout=120).read())
except Exception as e: res["interpdf"] = str(e)
open("probe/out/tiles.json", "w").write(re.sub(r"(pk|sk)\.eyJ[\w.\-]+|eyJ[\w\-]{20,}\.[\w\-]{20,}\.[\w\-]+|AIza[\w\-]{30,}", "REDACTED", json.dumps(res, indent=1, ensure_ascii=False)))
