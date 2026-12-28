#!/usr/bin/env python3
"""Pilnas kainų surinkimas -> prices.json.
  python scraper/scrape.py                      # viskas
  python scraper/scrape.py --store Rimi         # viena parduotuvė (kitų duomenys paliekami)
  python scraper/scrape.py --probe URL [--store Rimi]   # ką randa viename puslapyje (+ PDF nuorodos)
  python scraper/scrape.py --pdf failas.pdf     # kaip išparsintų leidinį
"""
from html import unescape
import argparse, datetime, json, os, pathlib, re, tempfile, time
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from playwright.sync_api import sync_playwright
import leaflets, categories, fixnames
from common import HERE, UA, scrape_page

ROOT = HERE.parent
DEBUG = os.environ.get("DEBUG") == "1"

def with_page(url, param, n):
    u = urlparse(url); q = dict(parse_qsl(u.query)); q[param] = n
    return urlunparse(u._replace(query=urlencode(q)))

def dump(tag, text):
    d = HERE / "debug"; d.mkdir(exist_ok=True)
    (d / tag).write_text(text, encoding="utf-8")

def crawl_catalog(page, store, c, budget_s=1500):
    t0, cats = time.time(), set(c.get("category_urls", []))
    d = c.get("discover")
    if d:
        try:
            page.goto(d["url"], wait_until="domcontentloaded", timeout=90000)
            try: page.wait_for_load_state("networkidle", timeout=15000)
            except Exception: pass
            page.wait_for_timeout(2500)
            hrefs = sorted(set(page.eval_on_selector_all("a[href]", "e=>e.map(x=>x.href.split('#')[0].split('?')[0])")))
            cats |= {h for h in hrefs if re.search(d["regex"], h)}
            dump(f"{store}_discover.txt", f"{page.url}\n{page.title()}\n\n" + "\n".join(hrefs))
            dump(f"{store}_discover.html", page.content()[:200000])
        except Exception as e:
            print(store, "kategorijų paieška nepavyko:", e)
    print(f"{store}: {len(cats)} kategorijų")
    items, dbg = {}, 0
    for cat in sorted(cats)[:c.get("max_categories", 60)]:
        for pg in range(1, c.get("max_pages", 30) + 1):
            if time.time() - t0 > budget_s: print(store, "laiko limitas"); return items
            url = cat if pg == 1 else with_page(cat, c.get("page_param", "page"), pg)
            tag = None
            if DEBUG and dbg < 3: tag = f"{store}_cat{dbg}"; dbg += 1
            res = scrape_page(page, url, c.get("selectors"), tag)
            new = [r for r in res if r not in items]
            if not new: break
            for r in new: items[r] = ("", "", None)
            time.sleep(1.0)
        print(f"   {cat[-50:]}: viso {len(items)}")
    return items

def click_discover(page, url, limit=8):
    """Kortelės be <a href>: paspaudžiam ir žiūrim, į kokį URL nuvedė."""
    found = set()
    try:
        cards = page.evaluate("""()=>[...document.querySelectorAll('[class*=card],[class*=leaflet],[class*=leidin],[class*=flyer],[role=link],[onclick],article,li')]
          .filter(e=>{const t=(e.innerText||'').trim();return t.length>8&&t.length<160&&/leidin|katalog|akcij|20\\d\\d/i.test(t)}).length""")
        dump("click_cards_" + re.sub(r"\W+", "_", url)[-40:] + ".txt", f"kandidatų: {cards}")
        for i in range(min(cards, limit)):
            page.goto(url, wait_until="domcontentloaded", timeout=60000); page.wait_for_timeout(1500)
            ok = page.evaluate("""(i)=>{const c=[...document.querySelectorAll('[class*=card],[class*=leaflet],[class*=leidin],[class*=flyer],[role=link],[onclick],article,li')]
              .filter(e=>{const t=(e.innerText||'').trim();return t.length>8&&t.length<160&&/leidin|katalog|akcij|20\\d\\d/i.test(t)});if(!c[i])return false;c[i].click();return true}""", i)
            page.wait_for_timeout(3000)
            if ok and page.url.split("?")[0] != url.split("?")[0]: found.add(page.url)
    except Exception as e:
        print("   click_discover klaida:", e)
    return found

def find_pdfs(page, url, viewer_re=None):
    """Grąžina (pdf nuorodos, leidinių peržiūros puslapių nuorodos)."""
    pdfs, viewers = set(), set()
    def on_resp(r):
        if "pdf" in (r.headers.get("content-type") or "").lower(): pdfs.add(r.url)
    page.on("response", on_resp)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        try: page.wait_for_load_state("networkidle", timeout=12000)
        except Exception: pass
        hrefs = sorted(set(page.eval_on_selector_all("a[href]", "e=>e.map(x=>x.href)")))
        dump("leaflet_" + re.sub(r"\W+", "_", url)[-60:] + ".txt", "\n".join(hrefs))
        try:
            dl = page.evaluate("""()=>[...document.querySelectorAll('a,button,[data-href],[data-url],[download]')].filter(e=>/atsisi|download|pdf/i.test((e.innerText||'')+' '+e.outerHTML)).slice(0,20).map(e=>e.outerHTML.slice(0,600))""")
            dump("dl_" + re.sub(r"\W+", "_", url)[-60:] + ".txt", "\n\n".join(dl))
            for h in page.evaluate("""()=>[...document.querySelectorAll('[data-href],[data-url],[data-file],[download]')].map(e=>e.getAttribute('data-href')||e.getAttribute('data-url')||e.getAttribute('data-file')||e.href).filter(Boolean)"""):
                if re.search(r"\.pdf($|\?)", h, re.I): pdfs.add(h)
        except Exception: pass
        pdfs |= {h for h in hrefs if re.search(r"\.pdf($|\?)", h, re.I)}
        if viewer_re: viewers |= {h for h in hrefs if re.search(viewer_re, h)}
        try:   # leidinio kortelės tekstas (galiojimo datos) prie kiekvienos nuorodos – peržiūroje datų dažnai nėra
            cards = page.evaluate("""()=>[...document.querySelectorAll('a[href]')].map(a=>{let e=a,t='';for(let i=0;i<5&&e;i++,e=e.parentElement){t=e.innerText||'';if(/20\\d\\d/.test(t))break}return [a.href,t.slice(0,400)]})""")
            for h, t in cards:
                r = leaflets.valid_range(t, datetime.date.today().year) if t else ("", "")
                m = re.search(r"(20\d\d)\s+(\d{1,2})\s+(\d{1,2})\s*[–-]\s*(?:(\d{1,2})\s+)?(\d{1,2})\b", t or "")
                if not r[1] and m:   # Maxima: „2026 11 24–30“, „2026 11 24–12 07“
                    y, m1, d1, m2, d2 = int(m[1]), int(m[2]), int(m[3]), int(m[4] or m[2]), int(m[5])
                    r = ("%04d-%02d-%02d" % (y, m1, d1), "%04d-%02d-%02d" % (y + (m2 < m1), m2, d2))
                if r[1] and h not in VIEWER_DATES: VIEWER_DATES[h] = r
        except Exception: pass
        viewers |= {h for h in hrefs if re.search(r"ipaper\.io|issuu\.com/|publitas\.com|leaflets\.schwarz|flippingbook|yumpu|/leidinys/|/leidiniai/[\w-]+", h)
                    and "cookie" not in h and "privacy" not in h}
        if viewer_re and not viewers and not pdfs:
            viewers |= click_discover(page, url)
    except Exception as e:
        print("   leidinių puslapis nepavyko:", url, e)
    finally:
        page.remove_listener("response", on_resp)
    return pdfs, viewers

def ocr_image(body):
    with tempfile.NamedTemporaryFile(suffix=".img") as f:
        f.write(body); f.flush()
        return leaflets._run(["tesseract", f.name, "stdout", "-l", "lit+eng", "--psm", "6"], 120)

PDF_DATES = {}
FLYERS = {}   # pdfUrl -> Lidl leidinio peržiūros JSON (pages[].links – prekių stačiakampiai puslapyje)
VIEWER_DATES = {}   # peržiūros nuoroda -> (nuo, iki) iš leidinių sąrašo
STATS, CUR = {}, {"store": ""}
# prekių nuotraukos: (parduotuvė, pavadinimas, kaina) -> (nuotrauka, leidinio puslapis); AKIMG – akcijuseklys.lt
# leidinių iškarpos paieškai pagal kainą ir žodžius (kai prekė gauta iš kito šaltinio, pvz. Lidl PDF)
IMG, AKIMG = {}, {}
IMGP = {"a": "https://api.akcijuseklys.lt/images/crop/", "p": "https://cdn.akcijuseklys.lt/brochures/",
        "m": "https://offers.maxima.lt/media/",
        "r": "https://rimibaltic-res.cloudinary.com/image/upload/b_white,c_limit,dpr_2.0,f_auto,q_auto,w_400/d_ecommerce:backend-fallback.png/"}
def short_img(u):
    for k, v in IMGP.items():
        if u and u.startswith(v): return k + "|" + u[len(v):]
    return u or ""

DOM = {"Maxima": "maxima.lt", "Rimi": "rimi.lt", "Lidl": "lidl.lt", "Norfa": "norfa.lt", "IKI": "iki.lt", "Promo": "promo.lt"}

def note(source=None, **counts):
    """Statistika programėlės „Informacija“ puslapiui: šaltiniai ir kiekiai."""
    st = STATS.setdefault(CUR["store"], {"sources": [], "found": 0, "parsed": 0})
    if source and source not in st["sources"]: st["sources"].append(source)
    for k, v in counts.items(): st[k] = st.get(k, 0) + v

def page_text(pg):
    parts = []
    for f in pg.frames:
        try:
            parts.append(f.inner_text("body"))
            parts += f.eval_on_selector_all("noscript", "e=>e.map(x=>x.textContent)")
        except Exception: pass
    return "\n".join(p for p in parts if p)

def crawl_viewer(ctx, url, store, idx):
    """Atidaro leidinio peržiūros puslapį ir renka: PDF, JSON su prekėmis, puslapių paveikslėlius (OCR)."""
    pg = ctx.new_page(); pdfs, imgs, jsons = set(), {}, []; viewer_text = ""; bodies = []
    def on_resp(r):
        try:
            ct = (r.headers.get("content-type") or "").lower()
            if "pdf" in ct: pdfs.add(r.url)
            elif ct.startswith("image/") and "svg" not in ct:
                b = r.body()
                if len(b) > 40000: imgs[r.url] = b
            elif "json" in ct:
                from common import walk, walk_loose
                data = r.json(); it = []
                if re.search(r"schwarz|ipaper|enrich|flyer", r.url): walk_loose(data, it)
                else: walk(data, it)
                if it: jsons.extend(it)
                fl = data.get("flyer") if isinstance(data, dict) else None
                if isinstance(fl, dict) and fl.get("pdfUrl"):
                    pdfs.add(fl["pdfUrl"])
                    PDF_DATES[fl["pdfUrl"]] = (fl.get("offerStartDate") or fl.get("startDate") or "", fl.get("offerEndDate") or fl.get("endDate") or "")
                    FLYERS[fl["pdfUrl"]] = fl   # puslapių paveikslėliai ir prekių vietos (Lidl leidinio peržiūra) – nuotraukoms iškirpti
                    if DEBUG: dump(f"flyer_{store}_{idx}_{len(FLYERS)}.json", json.dumps(fl, ensure_ascii=False))
                if re.search(r"schwarz|ipaper|enrich|flyer", r.url) and "Statistics" not in r.url and len(bodies) < 8:
                    bodies.append((r.url, json.dumps(data, ensure_ascii=False)[:15000]))
        except Exception: pass
    netlog = []
    pg.on("response", lambda r: netlog.append(f"{r.status} {(r.headers.get('content-type') or '')[:30]} {r.url[:220]}"))
    pg.on("response", on_resp)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=90000)
        try: pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception: pass
        texts = [page_text(pg)]
        hrefs = pg.eval_on_selector_all("a[href]", "e=>e.map(x=>x.href)")
        pdfs |= {h for h in hrefs if re.search(r"\.pdf($|\?)|download|atsisiust", h, re.I) and not h.startswith("javascript")}
        if re.search(r"ipaper|leidiniai\.rimi", url + " " + " ".join(f.url for f in pg.frames)):
            base = (url if re.search(r"ipaper|leidiniai\.rimi", url) else next((f.url for f in pg.frames if "viewer.ipaper.io" in f.url), url)).split("?")[0]
            for n in range(2, 90):   # ipaper: tekstas kiekviename puslapyje per ?Page=N
                try:
                    pg.goto(f"{base}?Page={n}", wait_until="domcontentloaded", timeout=60000)
                    t = page_text(pg)
                except Exception: break
                if not t.strip() or t == texts[-1]: break
                texts.append(t)
        for _ in range(40 if len(texts) < 3 else 0):  # varto puslapius
            pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(600)
        viewer_text = "\n".join(dict.fromkeys("\n".join(texts).splitlines()))
        if DEBUG:
            frames = [f.url for f in pg.frames]
            dump(f"viewer_{store}_{idx}.txt", f"{url}\nframes={frames}\npdf={sorted(pdfs)}\nimgs={list(imgs)[:60]}\njson_items={len(jsons)}")
            dump(f"net_{store}_{idx}.txt", "\n".join(netlog[:400]))
            for bi, (bu, bt) in enumerate(bodies): dump(f"json_{store}_{idx}_{bi}.txt", bu + "\n\n" + bt)
            try: dump(f"links_{store}_{idx}.txt", "\n".join(sorted(set(hrefs))))
            except Exception: pass
    except Exception as e:
        print("   peržiūra nepavyko:", url, e)
    finally:
        pg.close()
    return pdfs, imgs, jsons, viewer_text

def crawl_norfa(ctx, page, url):
    """Norfa: sąrašo puslapyje kortelės su data ir „Atsisiųsti leidinį“ (/leidiniai/download/N -> PDF)."""
    import norfa
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    cards = page.evaluate("""()=>[...document.querySelectorAll('[href*="/leidiniai/download/"]')].map(e=>{let c=e;for(let i=0;i<8&&c;i++){if(/\\d{4}\\.\\d\\d\\.\\d\\d\\s*-\\s*\\d{4}\\.\\d\\d\\.\\d\\d/.test(c.innerText||''))break;c=c.parentElement}
      const m=((c&&c.innerText)||'').match(/(\\d{4})\\.(\\d\\d)\\.(\\d\\d)\\s*-\\s*(\\d{4})\\.(\\d\\d)\\.(\\d\\d)/);
      return [e.getAttribute('href'), m?m[1]+'-'+m[2]+'-'+m[3]:'', m?m[4]+'-'+m[5]+'-'+m[6]:'']})""")
    items, seen = {}, set()
    for href, frm, until in cards:
        if href in seen: continue
        seen.add(href)
        try:
            r = ctx.request.get("https://www.norfa.lt" + href, timeout=400000); b = r.body()
            if b[:4] != b"%PDF": print("   Norfa: ne PDF", href); continue
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(b); f.flush()
                res = norfa.parse(f.name, until, frm)
            print(f"   Norfa {href} ({frm}–{until}): {len(res)} prekių")
            note("norfa.lt leidinių PDF", parsed=len(res), pubs=1)
            for x in res: items[(x[0], x[1])] = (x[2], x[3], x[4])
        except Exception as e:
            print("   Norfa klaida:", href, e)
    return items

MX_CARDS_JS = """()=>[...document.querySelectorAll('.offer-card')].map(c=>{const t=s=>{const e=c.querySelector(s);return e?(e.textContent||'').replace(/\\s+/g,' ').trim():''};
  const all=(c.textContent||'').replace(/\\s+/g,' ').trim();
  return {name:t('h4')||t('h3'),int:t('.offer-price-tag__price-integer'),frac:t('.offer-price-tag__price-fraction'),old:t('.offer-price-tag__old-price'),
          off:t('.offer-price-tag__bottom-discount'),meta:[...c.querySelectorAll('.offer-price-tag__meta-line, .offer-price-tag__bottom')].map(e=>(e.textContent||'').replace(/\\s+/g,' ').trim()).join(' | '),
          card:(c.querySelector('.offer-price-tag__icon img')||{}).alt||'',img:(c.querySelector('.offer-image img')||{}).src||'',all}})"""

def parse_maxima_card(c, year):
    """c – struktūrizuota .offer-card informacija iš maxima.lt/pasiulymai."""
    name = (c.get("name") or "").replace("*", "").strip()
    if not name or not c.get("int"): return None
    try: price = int(re.sub(r"\D", "", c["int"])) + int(re.sub(r"\D", "", c.get("frac") or "0") or 0) / 100
    except ValueError: return None
    flat = c.get("all", "") + " " + c.get("meta", "")
    deal = ""
    k = re.search(r"(\d+)\s*vnt\.?\s*už", flat, re.I)
    if k:
        deal = f"{k.group(1)} vnt. už " + f"{price:.2f}".replace(".", ",") + " €"
        price = price / int(k.group(1))
    old = None
    om = re.search(r"(\d{1,3}),(\d{2})", c.get("old") or "")
    if om:
        v = float(om.group(1) + "." + om.group(2))
        if k and v > price * int(k.group(1)) - 0.004: v = round(v / int(k.group(1)), 2)     # sena kaina – už visus N vnt., o rodoma vieno kaina
        if v > price + 0.004: old = v
    until = ""
    u = re.search(r"Iki\s*(\d{1,2})\.(\d{2})", flat)
    if u:
        mo, d = int(u.group(1)), int(u.group(2)); y = year + (1 if mo < datetime.date.today().month - 6 else 0)
        until = "%04d-%02d-%02d" % (y, mo, d)
    if c.get("card") and "kortel" in c["card"].lower() and not deal: deal = "su AČIŪ kortele"
    return name[:120], (round(price, 3) if k else round(price, 2)), until, "", old, deal

def crawl_maxima_offers(page, url):
    year = datetime.date.today().year
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    try: page.wait_for_load_state("networkidle", timeout=20000)
    except Exception: pass
    for sel in ("#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll", "#CybotCookiebotDialogBodyButtonDecline", "text=Leisti visus slapukus"):
        try: page.click(sel, timeout=2000); break
        except Exception: pass
    last = -1
    for _ in range(80):
        page.mouse.wheel(0, 4000); page.wait_for_timeout(700)
        for b in page.query_selector_all("button:has-text('daugiau'), a:has-text('Rodyti daugiau')"):
            try: b.click(timeout=1000); page.wait_for_timeout(800)
            except Exception: pass
        n = len(page.evaluate(MX_CARDS_JS))
        if n == last: break
        last = n
    n0 = len(page.evaluate(MX_CARDS_JS))
    for txt in ("Žiūrėti visus", "Rodyti visus", "Visi pasiūlymai", "Žiūrėti daugiau"):
        for b in page.query_selector_all(f"text={txt}"):
            try: b.click(timeout=1500); page.wait_for_timeout(1500)
            except Exception: pass
    for _ in range(10): page.mouse.wheel(0, 4000); page.wait_for_timeout(500)
    cards = page.evaluate(MX_CARDS_JS)
    print(f"   Maxima .offer-card: prieš {n0}, po paspaudimų {len(cards)}")
    if DEBUG:
        dump("maxima_offers_cards.json", json.dumps(cards[:600], ensure_ascii=False, indent=1))
    items = {}
    for t in cards:
        r = parse_maxima_card(t, year)
        if r:
            items[(r[0], r[1])] = (r[2], r[3], r[4], r[5])
            if t.get("img") and "/media/" in t["img"]: IMG[("Maxima", r[0], r[1])] = (short_img(t["img"]), "")
    print(f"   Maxima pasiūlymai: {len(cards)} kortelių, {len(items)} prekių")
    note("maxima.lt/pasiulymai", found=len(cards), parsed=len(items))
    return items

RIMI_JS = """()=>[...document.querySelectorAll('.js-product-container')].map(e=>{
  let g={};try{g=JSON.parse(e.getAttribute('data-gtm-eec-product')||'{}')}catch(x){}
  const tx=el=>el?(el.textContent||'').replace(/\\s+/g,' ').trim():'';
  const lab=e.querySelector('.price-label__price');
  let label=null;if(lab){const M=tx(lab.querySelector('.major')),C=tx(lab.querySelector('.cents'));if(M!=='')label=parseFloat(M+'.'+(C||'00'))}
  const sr=tx(e.querySelector('.card__price .sr-only'));const pm=sr.match(/(\\d+[.,]\\d+)/);
  const ln=e.querySelector('a[href*="/p/"]');
  const im=e.querySelector('.card__image-wrapper img');const isrc=im?(im.getAttribute('data-src')||im.getAttribute('src')||''):'';
  return {id:g.id||e.getAttribute('data-gtms-product-id'),href:ln?ln.href:'',img:(isrc.match(/\\/(MAT_[A-Za-z0-9_]+)$/)||[])[1]||'',name:g.name||e.getAttribute('data-gtms-click-name')||'',gtm:g.price,cat:g.category||'',label,
          price:pm?parseFloat(pm[1].replace(',','.')):null,unit:sr,per:tx(e.querySelector('.card__price-per [aria-hidden]'))}})"""

def rimi_tree(page):
    """SH kodas -> skyrių pavadinimų kelias (iš Rimi kategorijų medžio)."""
    out = {}
    try:
        tree = page.evaluate("()=>fetch('/e-parduotuve/api/v1/content/category-tree?locale=lt').then(r=>r.json())")
        def walk(nodes, path):
            for n in nodes:
                m = re.search(r"/c/(SH-?[\d-]+)", n.get("url") or "")
                p = path + [n.get("name") or ""]
                if m: out[m.group(1).replace("SH", "SH-").replace("SH--", "SH-")] = p
                walk(n.get("descendants") or [], p)
        walk(tree.get("categories") or [], [])
    except Exception as e:
        print("   Rimi kategorijų medis:", e)
    return out

RIMI_DATES = re.compile(r"galioja\s+nuo\s+(\d{4})\.(\d{2})\.(\d{2})\s+iki\s+(\d{4})\.(\d{2})\.(\d{2})")

RIMI_DATES_JS = """async (urls) => {
  const re = /galioja\\s+nuo\\s+(\\d{4})\\.(\\d{2})\\.(\\d{2})\\s+iki\\s+(\\d{4})\\.(\\d{2})\\.(\\d{2})/;
  const out = new Array(urls.length).fill(null); let n = 0;
  const work = async () => { while (n < urls.length) { const i = n++;
    try { const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 20000);
      const r = await fetch(urls[i], {credentials: 'include', signal: ctl.signal}); clearTimeout(t);
      if (!r.ok) continue; const m = re.exec(await r.text()); out[i] = m ? m.slice(1, 7) : [];
    } catch (e) {} } };
  await Promise.all([1, 2, 3, 4, 5, 6].map(work)); return out; }"""

def rimi_dates(page, refs, budget=600):
    """Rimi e. parduotuvės sąraše akcijos datų nėra – jos yra prekės puslapyje („Pasiūlymas galioja nuo … iki …“).
    Datos saugomos rimi_dates.json (šaka hist), todėl kasdien atsisiunčiami tik naujų prekių puslapiai."""
    import time
    path = HERE / "rimi_dates.json"
    try: cache = json.loads(path.read_text(encoding="utf-8"))
    except Exception: cache = {}
    today = datetime.date.today(); ts = today.isoformat(); recheck = (today - datetime.timedelta(days=4)).isoformat()
    out, t0, got, fail = {}, time.time(), 0, 0
    todo = []
    for k, (code, href) in refs.items():
        c = cache.get(code)
        if c and ((c[1] and c[1] >= ts) or (not c[1] and c[2] >= recheck)): out[k] = c
        elif href: todo.append((k, code, href))
    # puslapiai siunčiami iš pačios rimi.lt kortelės po 6 vienu metu (~6 kartus greičiau nei po vieną)
    for i in range(0, len(todo), 60):
        if time.time() - t0 > budget: break
        part = todo[i:i + 60]
        try: res = page.evaluate(RIMI_DATES_JS, [h for _, _, h in part])
        except Exception as e:
            print("   Rimi datos (naršyklėje):", str(e)[:120]); res = [None] * len(part)
        for (k, code, href), m in zip(part, res):
            if m is None:   # nepavyko naršyklėje – bandom įprastai
                try:
                    r = page.context.request.get(href, timeout=20000)
                    if not r.ok: fail += 1; continue
                    g = RIMI_DATES.search(r.text()); m = list(g.groups()) if g else []
                except Exception: fail += 1; continue
            c = [f"{m[0]}-{m[1]}-{m[2]}", f"{m[3]}-{m[4]}-{m[5]}", ts] if m else [None, None, ts]
            cache[code] = c; out[k] = c; got += 1
    old = (today - datetime.timedelta(days=30)).isoformat()
    cache = {k: v for k, v in cache.items() if (v[1] or v[2]) >= old}
    path.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")
    print(f"   Rimi datos: iš talpyklos {len(out) - got}, atsisiųsta {got}, nepavyko {fail}, liko be datų {len(refs) - len(out)} ({int(time.time() - t0)} s)")
    return out

def crawl_rimi_offers(page, url):
    items, seen, refs = {}, set(), {}
    tree = None
    for n in range(0, 90):
        u = f"{url}?currentPage={n + 1}&pageSize=100" if n else f"{url}?pageSize=100"
        try:
            page.goto(u, wait_until="domcontentloaded", timeout=90000)
            # kortelės ateina su HTML – nelaukiam, kol nurims visi analitikos užklausimai (taip buvo ~4 s kiekvienam puslapiui)
            try: page.wait_for_selector(".js-product-container", timeout=15000)
            except Exception: pass
            cards = page.evaluate(RIMI_JS)
            if len(cards) < 100:   # ne pilnas puslapis – gal dar kraunasi (arba tiesiog paskutinis)
                try: page.wait_for_load_state("networkidle", timeout=12000)
                except Exception: pass
                cards = page.evaluate(RIMI_JS)
        except Exception as e:
            print("   Rimi akcijų klaida:", e); break
        new = [c for c in cards if c["id"] not in seen]
        if DEBUG and n < 2: dump(f"rimi_offers_{n}.json", json.dumps(cards[:60], ensure_ascii=False, indent=1))
        if not new and n and len(cards) < 5:   # tuščias puslapis – gal laikina klaida, bandom dar kartą
            page.wait_for_timeout(5000)
            try:
                page.goto(u, wait_until="domcontentloaded", timeout=90000); page.wait_for_timeout(3000)
                cards = page.evaluate(RIMI_JS); new = [c for c in cards if c["id"] not in seen]
            except Exception: pass
        if not new: print(f"   Rimi akcijos: pabaiga ties psl. {n + 1} (kortelių {len(cards)})"); break
        for c in new:
            seen.add(c["id"])
            name = (c["name"] or "").strip()
            reg = c["price"] or c["gtm"]
            price = c["label"] or reg
            if not name or not price: continue
            old = reg if c["label"] and reg and reg > price + 0.004 else None
            if tree is None: tree = rimi_tree(page)
            code = (c.get("cat") or "").replace("SH", "SH-").replace("SH--", "SH-")
            items[(name[:120], round(price, 2))] = ("", "", old, "", tree.get(code, []))
            if c.get("id"): refs[(name[:120], round(price, 2))] = (str(c["id"]), c.get("href") or "")
            if c.get("img"): IMG[("Rimi", name[:120], round(price, 2))] = ("r|" + c["img"], "")
        print(f"   Rimi akcijos psl. {n + 1}: +{len(new)} (viso {len(items)})")
    try:
        dates = rimi_dates(page, refs)
        for k, d in dates.items():
            if k in items and d[1]: v = items[k]; items[k] = (d[1], d[0]) + tuple(v[2:])
    except Exception as e: print("   Rimi datos:", e)
    note("rimi.lt e. parduotuvės akcijos", found=len(seen), parsed=len(items))
    return items

def crawl_promo(ctx, page, url, max_pages=60):
    """Promo: akcijos.lt leidinių puslapių paveikslėliai -> OCR (promo.py), tik patikrintos poros."""
    import promo
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    try: page.wait_for_load_state("networkidle", timeout=15000)
    except Exception: pass
    today = datetime.date.today().strftime("%Y%m%d")
    pubs = {}
    for h in page.eval_on_selector_all("a[href]", "e=>e.map(x=>x.href)"):
        m = re.search(r"akcijos\.lt/promo-cash-carry[\w-]*?-(\d{8})-(\d{8})/?$", h)
        if m and m.group(2) >= today: pubs[h.rstrip("/")] = (m.group(1), m.group(2))
    print(f"   Promo leidiniai: {len(pubs)}")
    items, done = {}, 0
    for pub, (a, b) in sorted(pubs.items(), key=lambda x: "indu" in x[0]):   # indų katalogas – paskutinis
        frm, until = f"{a[:4]}-{a[4:6]}-{a[6:]}", f"{b[:4]}-{b[4:6]}-{b[6:]}"
        try:
            page.goto(pub, wait_until="domcontentloaded", timeout=90000)
            try: page.wait_for_load_state("networkidle", timeout=15000)
            except Exception: pass
            imgs = page.eval_on_selector_all("img", "e=>e.map(x=>x.currentSrc||x.src||x.getAttribute('data-src')||'')")
            ids = [m.group(1) for x in imgs for m in [re.search(r"/publications/img/promo-cash-carry/(\d+)/page-\d+", x)] if m]
            if not ids: continue
            pid = max(set(ids), key=ids.count)
            nm = re.search(r"(\d+)\s*puslapi", page.inner_text("body")); n = int(nm.group(1)) if nm else 30
        except Exception as e:
            print("   Promo klaida:", pub, e); continue
        got = 0
        for k in range(1, n + 1):
            if done >= max_pages: break
            try:
                r = ctx.request.get(f"https://cdn.akcijos.lt/publications/img/promo-cash-carry/{pid}/page-{k}.jpg", timeout=60000)
                if r.status != 200: break
                res = promo.parse_image(r.body()); done += 1
            except Exception as e:
                print("   Promo OCR klaida:", e); continue
            for name, price, _ in res:
                items[(name, price)] = (until, frm, None); got += 1
        print(f"   Promo {pub.split('/')[-1]}: {n} psl., {got} prekių")
        note("akcijos.lt Promo leidiniai (OCR)", pubs=1, pages=min(n, max_pages), parsed=got)
    return items

def crawl_manoakcijos(ctx, page, slug, max_pages=60, parser="iki"):
    """manoakcijos.lt (Moja Gazetka) leidinių paveikslėliai -> OCR (iki.py): kaina = kiekis × kaina už kg/l."""
    import importlib
    mod = importlib.import_module(parser)
    page.goto(f"https://manoakcijos.lt/parduotuves/{slug}", wait_until="domcontentloaded", timeout=90000)
    try: page.wait_for_load_state("networkidle", timeout=15000)
    except Exception: pass
    imgs = page.eval_on_selector_all("img", "e=>e.map(x=>x.currentSrc||x.src||'')")
    dirs = {}
    for x in imgs:
        m = re.search(r"app\.manoakcijos\.lt/((\d{6})_(\d{6})_" + re.escape(slug) + r"_(\w+))/image00", x)
        if m: dirs[m.group(1)] = ("20" + m.group(3)[:2] + "-" + m.group(3)[2:4] + "-" + m.group(3)[4:], "20" + m.group(2)[:2] + "-" + m.group(2)[2:4] + "-" + m.group(2)[4:])
    today = datetime.date.today().isoformat()
    dirs = {d: v for d, v in dirs.items() if v[1] >= today}
    print(f"   manoakcijos {slug}: {len(dirs)} leidiniai")
    items, done = {}, 0
    for d, (frm, until) in dirs.items():
        got = 0
        for k in range(1, 40):
            if done >= max_pages: break
            try:
                r = ctx.request.get(f"https://app.manoakcijos.lt/{d}/image{k:02d}.webp", timeout=60000)
                if r.status != 200: break
                res = mod.parse_image(r.body()); done += 1
            except Exception as e:
                print("   OCR klaida:", e); continue
            for name, price in res: items[(name, price)] = (until, frm, None); got += 1
        print(f"   {d}: {k - 1} psl., {got} prekių")
        note("manoakcijos.lt leidiniai (OCR)", pubs=1, pages=k - 1, parsed=got)
    return items

CARD = {"Maxima": "su AČIŪ kortele", "Rimi": "su Mano Rimi kortele", "Lidl": "su Lidl Plus", "IKI": "su IKI kortele",
        "Norfa": "su kortele", "Promo": "su kortele", "Šilas": "su kortele", "Vynoteka": "su kortele"}

def _eur(v): return f"{v:.2f}".replace(".", ",") + " €"

def ak_details(det):
    """Aprašą sutrumpinam iki to, kas naudinga: kiekis, rūšys, dydis. Kainos, art. nr., ilgi aprašymai – lauk."""
    keep = []
    det = re.sub(r"\s+(TIK|Ir IKI EXPRESS)\b.*$", "", det or "")
    # kainos už kg/l ir pan. – programėlė skaičiuoja pati: „1 l = 0,33 €“, „(12,38 € / kg)“, „1,06 Eur/l*“, „1 l – 3,92 EUR“
    det = re.sub(r"\(?\s*\d+[,.]\d{2}\s*(€|eur)\s*/\s*[^\W\d_]+\.?\*?\s*\)?", "", det, flags=re.I)
    det = re.sub(r"/?\s*1\s*(kg|l|vnt\.?)\s*[=–—-]\s*\d+[,.]\d{2}\s*(€|eur)\*?", "", det, flags=re.I)
    for seg in re.split(r"\s*[•;|]\s*|,\s+|\s+/\s+", det):   # LT skaičiai rašomi be tarpo po kablelio („1,5 l“)
        seg = seg.strip(" ,.")
        if not seg or re.search(r"€|Eur\b|Eur/|kaina|art\.|^ir IKI|IKI EXPRESS|nurodytos su nuolaida|^\d{5,}$", seg, re.I): continue
        if re.match(r"įvairių (spalvų|rūšių|dydžių|dizainų)$", seg, re.I): continue
        if re.match(r"(nuo \d|ieškoti)", seg, re.I) or "®" in seg: continue
        seg = re.sub(r"\s+\d{6,}$", "", seg)   # Lidl prekės kodas
        if len(seg) > 25:   # ilgas aprašymas – paliekam tik kiekį (jei yra)
            q = re.findall(r"\d+(?:[,.]\d+)?\s*(?:x\s*\d+(?:[,.]\d+)?\s*)?(?:g|kg|ml|l|vnt\.?|por\w*|rink\.?)(?!\w)", seg)
            if not q: continue
            seg = ", ".join(dict.fromkeys(x.strip() for x in q))
        keep.append(seg)
    # pirmenybė kiekiui (g, l, vnt.), o iš kitų – ne daugiau 2 trumpų dalių, kad pavadinimas liktų skaitomas
    q = [k for k in keep if re.search(r"\d\s*(g|kg|ml|l|vnt|pak|por\w*|rink)\b", k)]
    other = [k for k in keep if k not in q and not re.match(r"[A-Z]:", k)][:2]
    out = ", ".join(dict.fromkeys(other + q))
    return out if len(out) <= 50 else out[:50].rsplit(" ", 1)[0].rstrip(",;:")

def drop_set_parts(deals):
    """Dovanų rinkiniai („Rinkinys Nr. 5“, 27,99 €): gretimame puslapyje šaltinis kaip atskiras prekes su ta pačia kaina įrašo ir rinkinio
    dalis („Alyvuogės su raudonėliu, 150 g – 27,99 €“) – jų nerodom; iš dviejų to paties rinkinio įrašų lieka išsamesnis."""
    nr = lambda x: re.search(r"rinkinys\s*nr\.?\s*(\d+)", x.get("title") or "", re.I)
    pr = lambda x: round(float(x["promoPrice"]), 2) if x.get("promoPrice") else None
    pg = lambda x: int(x["pageNumber"]) if str(x.get("pageNumber") or "").isdigit() else None
    sets = [x for x in deals if nr(x) and pr(x) is not None and pg(x) is not None]
    if not sets: return deals
    near = {(pg(x) + k, pr(x)) for x in sets for k in (-1, 0, 1)}; best = {}
    for x in sets:
        k = (nr(x).group(1), pr(x))
        if k not in best or len(x.get("details") or "") > len(best[k].get("details") or ""): best[k] = x
    keep = {id(x) for x in best.values()}; ids = {id(x) for x in sets}
    return [x for x in deals if (id(x) in keep if id(x) in ids else nr(x) or pg(x) is None or (pg(x), pr(x)) not in near)]


def ak_leaflet(html, store=""):
    """akcijuseklys.lt leidinio puslapyje įdėtas JSON su visomis leidinio prekėmis -> [(pavadinimas, kaina, nuo, iki, sena, žymė)]."""
    m = next((m for m in re.finditer(r"<script[^>]*>(\{\"pages\".*?)</script>", html, re.S)), None)
    if not m: return None
    d = json.loads(m.group(1)); out = []
    for x in drop_set_parts(d.get("deals", [])):
        if not x.get("title"): continue
        lab = (x.get("promoLabel") or "").strip(); n = x.get("bundleQuantity") or 1
        if not x.get("promoPrice"):
            # grupinė nuolaida be konkrečios kainos („-25 % TYMBARK gėrimams“): kaina None, žymė – procentas
            mp = re.match(r"^[-−–]?\s*(\d{1,2})\s*%$", lab)
            if not mp: continue
            total, old, price, deal = None, None, None, f"−{mp.group(1)} % grupei"
        else:
            total = float(x["promoPrice"]); old = float(x["regularPrice"]) if x.get("regularPrice") else None
            price, deal = total, ""
        mb = re.match(r"^(\d+)\s*\+\s*(\d+)$", lab)
        mv = re.match(r"^(\d+)\s*(vnt\.?|x|=\s*pigiau)$", lab, re.I)
        if price is None: pass
        elif mb and int(mb.group(1)) + int(mb.group(2)) > 1:   # „2+1“: moki už 2, gauni 3
            q = int(mb.group(1)) + int(mb.group(2)); price = total / q; deal = f"{lab}: {q} vnt. už {_eur(total)}"
            old = old / q if old else None
        elif mv and int(mv.group(1)) > 1:                    # „2 vnt.“, „4 = pigiau“, „3x“
            # šaltinis neatskiria „pirk 2 – pigiau“ nuo pakuotės „2 but. × 2 l“, todėl kainos nedalinam
            deal = f"kaina už {int(mv.group(1))} vnt."
        det = ak_details(x.get("details"))
        raw = re.sub(r"\s+", " ", unescape(x.get("details") or "")).strip()
        is_set = re.search(r"rinkin", x.get("title") or "", re.I) and len(raw) > 12
        if is_set:
            # dovanų rinkinys („Rinkinys Nr. 6“): aprašas – tai sudėtis; paliekam jį (be numeracijos ir pasikartojimų)
            c = re.sub(r"^(rinkinys\s*(nr\.?\s*\d+)?\s*[:(]?|rinkinį sudaro:?)\s*", "", raw, flags=re.I).strip()
            if c.endswith(")") and c.count(")") > c.count("("): c = c[:-1].strip()
            c = re.sub(r"(^|;\s*)\d{2}\s+", r"\1", c)
            c = re.sub(r"\s*;\s*", ", ", c)
            det = c if len(c) <= 110 else c[:110].rsplit(" ", 1)[0].rstrip(",;") + "…"
        title = re.sub(r"\s+", " ", unescape(x["title"])).strip()
        if store == "Lidl" and title.isupper() and len(title.split()) <= 4 and not re.search(r"\d", title):
            continue   # leidinio skyriaus antraštė („MUZIKOS INSTRUMENTAI“, „ŽINOMI PREKIŲ ŽENKLAI“), ne prekė
        name = (f"{title}: {det}" if is_set else f"{title}, {det}") if det and det.lower() not in title.lower() else title
        if x.get("loyaltyCardRequired"): deal = (CARD.get(store, "su kortele") + (", " + deal if deal else "")).strip()
        frm, until = (x.get("activeFrom") or "")[:10], (x.get("activeTo") or "")[:10]
        name = name[:180] if is_set else name[:140]
        im = short_img(x.get("imageUrl") or "")
        pl = f"p|{x['brochureId']}/page_{x['pageNumber']}.webp" if x.get("brochureId") and x.get("pageNumber") else ""
        if im and store:
            key_p = None if price is None else round(price + 1e-9, 3 if deal and re.search(r"\d\+\d", deal) else 2)
            IMG.setdefault((store, name, key_p), (im, pl))
            if price is not None: AKIMG.setdefault(store, []).append((_toks(name), {round(price, 2), round(total, 2)}, im, pl))
        if price is None:
            out.append((name, None, frm, until, None, deal))
        elif 0.05 < price < 5000:
            out.append((name, round(price + 1e-9, 3 if deal and re.search(r"\d\+\d", deal) else 2), frm, until,
                        round(old, 2) if old and old > price + 0.004 else None, deal))
    return out

def crawl_akcijuseklys(ctx, slug, store=""):
    """akcijuseklys.lt: kiekvieno leidinio puslapyje – visų prekių JSON (pavadinimas, kaina, sena kaina, galiojimas)."""
    base = "https://www.akcijuseklys.lt"
    get = lambda u: ctx.request.get(u, timeout=60000, headers={"Accept-Language": "lt-LT,lt;q=0.9"})
    r = get(f"{base}/parduotuve/{slug}")
    if r.status != 200: print("   akcijuseklys:", r.status); return {}
    links = list(dict.fromkeys(re.findall(r'href="(/parduotuve/' + re.escape(slug) + r'/br_[0-9a-f]+)"', r.text())))
    if not (HERE / "debug" / "ak_stores.txt").exists():   # kokios dar parduotuvės yra šaltinyje (derinimui)
        try:
            found = {}
            for src in (r.text(), get(base + "/").text()):
                for m in re.finditer(r'href="/parduotuve/([a-z0-9-]+)"[^>]*>(.*?)</a>', src, re.S):
                    found.setdefault(m.group(1), re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()[:60])
            dump("ak_stores.txt", "\n".join(f"{k}\t{v}" for k, v in sorted(found.items())))
        except Exception as e: print("   akcijuseklys parduotuvių sąrašas:", e)
    today = datetime.date.today().isoformat(); items = {}; seen = {}; old_streak = 0
    for ln in links[:25]:
        r = get(base + ln)
        if r.status != 200: continue
        deals = ak_leaflet(r.text(), store) or []
        live = [d for d in deals if not d[3] or d[3] >= today]
        if deals and not live:
            old_streak += 1
            if old_streak >= 4: break   # toliau tik seni leidiniai
            continue
        old_streak = 0
        for name, price, frm, until, old, deal in live:
            # ta pati prekė keliuose leidiniuose / versijose – paliekam vieną (ilgesnį pavadinimą, su kortelės žyme)
            k = (" ".join(sorted(_toks(name.split(",")[0]))), round(price, 3) if price is not None else deal)
            prev = seen.get(k)
            if prev and (len(prev[0]) >= len(name) or not deal): continue
            if prev: items.pop(prev, None)
            seen[k] = (name, price); items[(name, price)] = (until, frm, old, deal)
        print(f"   akcijuseklys {ln}: {len(live)} prekių su kaina")
        note("akcijuseklys.lt", pubs=1, found=len(live))
        time.sleep(0.4)
    return items

def _toks(n):
    return {w for w in re.findall(r"[a-z0-9]{3,}", categories.norm(n)) if w not in ("rusiu", "ivairiu", "vnt", "pak", "su", "arba")}

def merge_extra(base, extra):
    """Pridedam papildomo šaltinio prekes, kurių dar nėra (ta pati kaina ir panašus pavadinimas = ta pati prekė)."""
    by_price = {}
    for (n, p), u in base.items():
        if p is None: continue
        by_price.setdefault(round(p, 2), []).append((_toks(n), (n, p)))
        m = re.search(r"(\d+) vnt\. už (\d+),(\d{2})", (u[3] if len(u) > 3 else "") or "")   # „2 vnt. už 1,59 €“ – ir bendra kaina
        if m: by_price.setdefault(round(int(m.group(2)) + int(m.group(3)) / 100, 2), []).append((_toks(n), (n, p)))
    added = 0
    for (n, p), u in extra.items():
        if p is None:   # grupinė nuolaida – oficialūs šaltiniai jų neturi, pridedam visada
            base[(n, p)] = u; added += 1; continue
        t = _toks(n); ps = {round(p, 2)}
        m = re.search(r"vnt\. už (\d+),(\d{2})", (u[3] if len(u) > 3 else "") or "")
        if m: ps.add(round(int(m.group(1)) + int(m.group(2)) / 100, 2))
        hit = [(len(t & o) / min(len(t), len(o)), len(t & o), kb) for q in ps for o, kb in by_price.get(q, []) if t and o and len(t & o) >= max(1, 0.5 * min(len(t), len(o)))]
        if hit:
            r, c, kb = max((x for x in hit if x[2] in base), key=lambda x: x[:2], default=(0, 0, None))
            if r >= 0.6 and (c >= 2 or r == 1):
                enrich(base, kb, u)
                # pavadinimo pradžia nuskaityta ne visa („peleku, 1 kg“, „grietinė, 30 %“) – imamas kito šaltinio
                if kb[0][:1].islower() and n[:1].isupper() and (n, kb[1]) not in base: base[(n, kb[1])] = base.pop(kb); by_price[round(kb[1], 2)].append((t, (n, kb[1])))
        else:
            base[(n, p)] = u; by_price.setdefault(round(p, 2), []).append((t, (n, p))); added += 1
    return added

def enrich(base, k, u):
    """Pagrindinio šaltinio (PDF, svetainė) prekė papildoma tuo, ką žino kitas: „su Lidl Plus“ (be kortelės kaina kita), sena kaina, galiojimas."""
    b = list(base[k]) + [None, ""][max(0, len(base[k]) - 2):] if len(base[k]) < 4 else list(base[k])
    card = re.match(r"su (?:\S+ kortele|Mano Rimi kortele|Lidl Plus|kortele)", (u[3] if len(u) > 3 else "") or "")
    if card and not re.search(r"\bsu (?:\S+ kortele|Mano Rimi kortele|Lidl Plus|kortele)", b[3] or ""): b[3] = card.group(0) + (", " + b[3] if b[3] else "")
    old = u[2] if len(u) > 2 else None
    m = re.search(r"(\d+) vnt\. už (\d+),(\d{2})", b[3] or "")
    if old and m and old >= int(m.group(2)) + int(m.group(3)) / 100: old = round(old / int(m.group(1)), 2)     # kito šaltinio sena kaina – už visus N vnt.
    if not b[2] and old and old > k[1] + 0.004: b[2] = old
    if not b[0] and u[0]: b[0], b[1] = u[0], b[1] or u[1]
    base[k] = tuple(b)

def drop_conflicts(store, items, ak):
    """Leidinio tekste pavadinimas kartais susiejamas su gretimos prekės kaina. Jei ta pati prekė tuo pačiu laikotarpiu kitame šaltinyje
    (skaitoma iš paveikslėlio) kainuoja kitaip – teksto pora išmetama (prekės su nuotrauka iš maxima.lt pasiūlymų – patikimos)."""
    k = lambda n: (frozenset(_toks(re.sub(r"\d+(?:[.,]\d+)?\s?(?:kg|g|ml|l|vnt\.?)(?!\w)|\bnauja\b!?|\*", " ", n, flags=re.I))), "".join(sorted(re.sub(r"\s", "", x) for x in re.findall(r"\d+(?:[.,]\d+)?\s?(?:kg|g|ml|l)(?!\w)", n.lower()))))
    by = {}
    for (n, p), u in ak.items():
        if p is not None: by.setdefault(k(n), []).append((p, u[0]))
    for (n, p), u in list(items.items()):
        if p is None or (store, n, p) in IMG: continue
        same = [q for q, until in by.get(k(n), []) if until == u[0]]
        if same and all(abs(q - p) > max(0.02, 0.02 * p) for q in same):
            print(f"   nesutampa kaina, paliekama iš paveikslėlio: {n[:60]} {p} ≠ {same[0]}"); del items[(n, p)]


def lidl_agree(items, ak):
    """Lidl leidinio PDF (items) ir akcijuseklys.lt (ak) suderinami: „2,94 € su Lidl Plus“ už BIRUTĖ vandenį – tai 6 vnt. po 0,49 €;
    PDF įprasta kaina, kai kitur matyti akcija („2,89“ ir „1,99 (2,89)“), ar gretimos prekės kaina – išmetama."""
    k = lambda n: frozenset(w for w in _toks(re.sub(r"\bsu lidl plus\b|įvairių rūšių|\d+(?:[.,]\d+)?\s?(?:kg|g|ml|l|vnt\.?)?(?!\w)", " ", n, flags=re.I)))
    sz = lambda n: {re.sub(r"\s", "", x).replace(",", ".") for x in re.findall(r"(?:\d+ ?x ?)?\d+(?:[.,]\d+)?\s?(?:kg|g|ml|l)(?!\w)", n.lower())}
    by, both = {}, {(k(n), p) for n, p in ak}
    for (n, p), u in items.items():
        if p is not None and k(n): by.setdefault(k(n), []).append((n, p))
    for (n, p), u in list(ak.items()):
        if p is None or not k(n): continue
        old, deal = (u[2] if len(u) > 2 else None), (u[3] if len(u) > 3 else "") or ""
        for n2, p2 in by.get(k(n), []):
            if (n2, p2) not in items or abs(p2 - p) < 0.011 or (k(n), p2) in both or sz(n) and sz(n2) and not (sz(n) <= sz(n2) or sz(n2) <= sz(n)): continue
            u2 = items[(n2, p2)]
            if u[0] and u2[0] and u[0] != u2[0]: continue
            q = round(p / p2)
            if 2 <= q <= 12 and abs(p - q * p2) < 0.011 and "Lidl Plus" in deal and "vnt" not in deal:
                items[(n2, p2)] = (u2[0], u2[1], u2[2] or (round(old / q, 2) if old else None), f"su Lidl Plus, {q} vnt. už {_eur(p)}"); del ak[(n, p)]
                print(f"   {n2[:50]}: {p} – už {q} vnt."); break
            if p2 > p and old and abs(old - p2) < 0.011 and "Lidl Plus" not in deal or p2 < p and old and not u2[2]:
                print(f"   nesutampa kaina, paliekama iš paveikslėlio: {n2[:50]} {p2} ≠ {p}"); del items[(n2, p2)]


def crawl_leaflets(ctx, page, store, c):
    """Oficialus šaltinis + akcijuseklys.lt. Kai „ak_primary“ – akcijuseklys pagrindinis, o OCR tik atsarginis."""
    ak = {}
    if c.get("akcijuseklys"):
        try: ak = crawl_akcijuseklys(ctx, c["akcijuseklys"], store)
        except Exception as e: print("   akcijuseklys klaida:", e)
        if ak and c.get("ak_primary"):
            note(parsed=len(ak)); return ak
    try: items = crawl_official(ctx, page, store, c)
    except Exception as e: print("   oficialus šaltinis klaida:", e); items = {}
    if ak:
        if store == "Maxima": drop_conflicts(store, items, ak)
        if store == "Lidl": lidl_agree(items, ak)
        n = merge_extra(items, ak)
        print(f"   + akcijuseklys.lt: {n} papildomų prekių (iš {len(ak)})")
        note(parsed=n)
    return items

def crawl_official(ctx, page, store, c):
    if c.get("manoakcijos"):
        try: return crawl_manoakcijos(ctx, page, c["manoakcijos"], parser=c.get("parser", "iki"))
        except Exception as e:
            print("   manoakcijos klaida:", e); return {}
    if c.get("promo_akcijos"):
        try: return crawl_promo(ctx, page, c["promo_akcijos"])
        except Exception as e:
            print("   Promo klaida:", e); return {}
    pre = {}
    if c.get("rimi_offers"):   # e. parduotuvės akcijos + toliau savaitinis leidinys (sujungiama)
        try: pre = crawl_rimi_offers(page, c["rimi_offers"])
        except Exception as e: print("   Rimi akcijų klaida:", e)
    if c.get("offers_url"):
        try:
            items = crawl_maxima_offers(page, c["offers_url"])
            if len(items) >= 30:
                today = datetime.date.today().isoformat()
                offers = {k: u for k, u in items.items() if not u[0] or u[0] >= today}
                if not c.get("themed_viewers"): return offers
                pre, c = offers, dict(c, merge_pre=True)   # + teminiai leidiniai (Kalėdų mėnuo ir pan.) iš peržiūros
        except Exception as e:
            print("   Maxima pasiūlymų klaida:", e)
    if c.get("norfa"):
        items = crawl_norfa(ctx, page, c["pages"][0])
        today = datetime.date.today().isoformat()
        return {k: u for k, u in items.items() if not u[0] or u[0] >= today}
    year = datetime.date.today().year
    pdfs = set(c.get("pdfs", [])); viewers = set(c.get("viewers", []))
    for u in c.get("pages", []):
        p, v = find_pdfs(page, u, c.get("viewer_regex")); pdfs |= p; viewers |= v
    if c.get("viewer_skip"): viewers = {v for v in viewers if not re.search(c["viewer_skip"], v)}
    for v in list(viewers):   # Rimi: naujas savaitinis leidinys kartais pasirodo anksčiau nei nuoroda puslapyje
        m = re.search(r"(savaitinis-leidinys-nr-)(\d+)", v)
        if m: viewers.add(v.replace(m.group(0), m.group(1) + str(int(m.group(2)) + 1)))
    if not viewers and not pdfs:   # nieko neradom - bandom pačius puslapius kaip peržiūrą
        viewers = set(c.get("pages", []))
        print(f"   {store}: nuorodų nerasta, bandom pačius puslapius")
    items, texts = {}, []
    for k, v in enumerate(sorted(viewers)[:c.get("max_viewers", 6)]):
        p, imgs, jsons, vtext = crawl_viewer(ctx, v, store, k)
        pdfs |= p
        print(f"   peržiūra {v[-50:]}: pdf {len(p)}, paveikslėlių {len(imgs)}, json prekių {len(jsons)}")
        jr = leaflets.valid_range(vtext, year) if vtext else ("", "")
        if not jr[1]: jr = VIEWER_DATES.get(v, jr)
        for n, pr in jsons: items[(n, pr)] = (jr[1], jr[0], None)
        if vtext.strip() and not jsons:
            if DEBUG: dump(f"text_{store}_{k}.txt", vtext[:30000])
            res = (leaflets.parse_maxima(vtext, year) if leaflets.is_maxima_text(vtext) else leaflets.parse_ipaper(vtext, year) if leaflets.is_ipaper_text(vtext) else leaflets.parse_text(vtext, year))
            print(f"      tekstas: {len(res)} prekių")
            note(DOM.get(CUR["store"], "") + " leidinys", pubs=1, parsed=len(res))
            for r in res: items[(r[0], r[1])] = (r[2] or jr[1], r[3] or jr[0], r[4] if len(r) > 4 else None)
        if not p and not items:
            txt = "\n".join(ocr_image(b) for u2, b in list(imgs.items())[:60])
            if DEBUG: dump(f"ocr_{store}_{k}.txt", txt[:20000])
            if txt.strip():
                res = leaflets.parse_text(txt, year)
                print(f"      OCR: {len(res)} prekių")
                for r in res: items[(r[0], r[1])] = (r[2], r[3], r[4] if len(r) > 4 else None)
    print(f"{store}: rasta {len(pdfs)} PDF, {len(viewers)} peržiūros nuorodų")
    pdfs = {u for u in pdfs if not re.search(r"Tapk-LIDL", u, re.I)}   # ne maisto ir žaislų leidiniai – taip pat renkami
    for u in sorted(pdfs)[:12]:
        try:
            body = ctx.request.get(u, timeout=400000).body()
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(body); f.flush()
                res, mode = leaflets.parse_pdf(f.name, store=store)
                if DEBUG: dump("pdftext_" + re.sub(r"\W+", "_", u)[-40:] + ".txt", leaflets.pdf_text(f.name)[0][:15000]);
            print(f"   {u[-60:]}: {len(res)} prekių ({mode})")
            note(DOM.get(CUR["store"], "") + " leidinių PDF", pubs=1, parsed=len(res))
            d0 = PDF_DATES.get(u, ("", ""))
            for r in res: items[(r[0], r[1])] = (r[2] or d0[1], r[3] or d0[0], r[4] if len(r) > 4 else None) + ((r[5],) if len(r) > 5 else ())
        except Exception as e:
            print("   PDF klaida:", u, e)
    today = datetime.date.today().isoformat()
    items = {k: u for k, u in items.items() if not u[0] or u[0] >= today}
    if pre: print(f"   {store}: leidinys {len(items)} + e. parduotuvės akcijos {len(pre)}")
    if c.get("merge_pre"):   # leidinio prekės prie pasiūlymų – be dublių
        n = merge_extra(pre, items); print(f"   + teminiai leidiniai: {n} papildomų prekių (iš {len(items)})"); return pre
    for k, u in pre.items(): items.setdefault(k, u)
    return items

def ak_img(store, n, p, u):
    """Prekė iš kito šaltinio (pvz. Lidl PDF) -> akcijuseklys.lt iškarpa tos pačios kainos ir panašaus pavadinimo prekės."""
    if p is None or store not in AKIMG: return None
    ps = {round(p, 2)}
    m = re.search(r"vnt\. už (\d+),(\d{2})", (u[3] if len(u) > 3 else "") or "")
    if m: ps.add(round(int(m.group(1)) + int(m.group(2)) / 100, 2))
    t = _toks(n); best, bs = None, 0
    if not t: return None
    for toks, prices, im, pl in AKIMG[store]:
        if not (prices & ps) or not toks: continue
        o = len(t & toks)
        if o >= max(1, 0.5 * min(len(t), len(toks))) and o > bs: best, bs = (im, pl), o
    return best

def _clean_score(n):
    """Kuo „švaresnis“ pavadinimas: lietuviškos raidės +, keisti simboliai -."""
    return len(re.findall(r"[ąčęėįšųūžĄČĘĖĮŠŲŪŽ]", n)) - 3 * len(re.findall(r"[\"'|<>{}\[\]~^]", n)) - 0.01 * len(n)

def dedupe(items, only=()):
    """Ta pati prekė iš kelių leidinio versijų (OCR pavadinimas šiek tiek skiriasi): ta pati parduotuvė, kaina,
    kiekis ir pirmi žodžiai -> paliekam švariausią pavadinimą."""
    best, rest = {}, []
    for it in items:
        if it[0] not in only: rest.append(it); continue
        n = categories.norm(it[1])
        words = [w for w in re.findall(r"[a-z]{3,}", n.replace("y", "u"))][:2]
        size = re.findall(r"\d+(?:[.,]\d+)?\s*(?:kg|g|ml|l|vnt)\b", n)
        k = (it[0], it[2], " ".join(words), size[-1].replace(" ", "") if size else "")
        if k not in best or _clean_score(it[1]) > _clean_score(best[k][1]): best[k] = it
    return rest + list(best.values())

HOME_STORES = {"Bikuva", "Jupoja"}      # statybos ir namų prekės: ko taisyklės neatpažįsta – „Namai“, ne „Kita“

def cat_of(n, u, store=""):
    c = _cat_of(n, u)
    return "namai" if c == "kita" and store in HOME_STORES and not re.search(r"kortel|krepšeli", n.lower()) else c

def _cat_of(n, u):
    path = u[4] if len(u) > 4 and u[4] else None
    if path:                                   # Rimi e. parduotuvė: jos skyriai patikimesni už spėjimą iš pavadinimo
        c = categories.classify_path(path)
        if c in ("mesa", "bakaleja"):
            nc = categories.classify(n)
            if c == "mesa" and nc == "zuvis": return "zuvis"                  # „Marinuota mėsa ir žuvis“
            if c == "bakaleja" and nc == "saldumynai": return "saldumynai"    # batonėliai, guminukai („Funkcinis maistas“)
        if c: return c
    c = categories.classify(n)
    if c == "kita" and path: c = categories.classify_hint(path)
    return c

def load_old():
    try: old = json.load(open(ROOT / "prices.json", encoding="utf-8"))
    except Exception: old = {"stores": [], "items": []}
    if old.get("v") not in (10, 11): old = {"stores": [], "items": []}   # seni (šlamštiniai) duomenys nebelaikomi
    oldmap, oldimg = {}, {}
    for i in old["items"]:
        if len(i) > 11 and i[11]: oldimg[(old["stores"][i[0]], i[1], i[2])] = (i[11], i[12] if len(i) > 12 else "")
        s, n, p, k = old["stores"][i[0]], i[1], i[2], i[3]; u = (i[4] if len(i) > 4 else "", i[5] if len(i) > 5 else "", i[6] if len(i) > 6 else None, i[8] if len(i) > 8 else "")
        oldmap.setdefault((s, k), {})[(n, p)] = u
    return old, oldmap, oldimg


def scrape_stores(ctx, page, cfg, only, oldmap):
    new, status = {}, {}
    for store, c in cfg.items():
        if only and store not in only.split(","): continue
        st = {}; CUR["store"] = store; t0 = time.time()
        for kind, key, fn in (("e", "catalog", lambda: crawl_catalog(page, store, c["catalog"])),
                              ("l", "leaflets", lambda: crawl_leaflets(ctx, page, store, c["leaflets"]))):
            if not c.get(key, {}).get("enabled"): continue
            try: got = fn()
            except Exception as e: got = {}; print(store, key, "klaida:", e)
            # lyginama tik su dar galiojančiomis: leidiniui pasibaigus prekių natūraliai sumažėja, ir seni duomenys nieko neduotų
            today = datetime.date.today().isoformat(); prev = {k: u for k, u in oldmap.get((store, kind), {}).items() if not u[0] or u[0] >= today}
            if prev and len(got) < 0.3 * len(prev):
                st["warn"] = f"rasta tik {len(got)} (anksčiau {len(prev)}) – palikti ankstesni duomenys"; st[key] = len(prev); got = prev
            else:
                st[key] = len(got)
            new[(store, kind)] = got
        st.update(STATS.get(store, {})); st["seconds"] = round(time.time() - t0)
        if c.get("info"): st["info"] = c["info"]
        status[store] = st
    return new, status


# Lygiagretus rinkimas (GitHub Actions): kiekvienas darbas surenka savo parduotuves į dalį (--part),
# o sujungimo darbas (--merge) iš visų dalių sudaro prices.json – lygiai taip pat kaip vieno paleidimo metu.
def save_part(path, new, status):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    data = {"kinds": [[s, k] for (s, k) in new],
            "new": [[s, k, n, p, list(u)] for (s, k), d in new.items() for (n, p), u in d.items()],
            "status": status,
            "img": [[s, n, p, im, pl] for (s, n, p), (im, pl) in IMG.items()],
            "akimg": {s: [[sorted(t), sorted(ps), im, pl] for t, ps, im, pl in L] for s, L in AKIMG.items()}}
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("dalis įrašyta:", path, {f"{s}/{k}": len(d) for (s, k), d in new.items()})


def load_parts(folder):
    new, status = {}, {}
    files = sorted(pathlib.Path(folder).glob("lt-*.json"))
    for f in files:
        x = json.loads(f.read_text(encoding="utf-8"))
        for s, k in x["kinds"]: new.setdefault((s, k), {})
        for s, k, n, p, u in x["new"]: new[(s, k)][(n, p)] = tuple(u)
        status.update(x["status"])
        for s, n, p, im, pl in x["img"]: IMG[(s, n, p)] = (im, pl)
        for s, L in x["akimg"].items(): AKIMG.setdefault(s, []).extend((set(t), set(ps), im, pl) for t, ps, im, pl in L)
    print("sujungiama dalių:", len(files), sorted(status))
    return new, status


JUNK_LT = re.compile(r"^(nuolaid\w* (apsipirk|kortel)|nuo ?(pirm|antr|treč|ketv|penkt|šešt|sekm)\w*dien\w*\W*(iki)?\W*$|e-nuolaidos\b|-?\s*\d+ ?% pirkinių krepšel|\d+ ?€ kuponas)", re.I)
_UP = r"\d+[.,]\d{2}\s*(?:eur|€)"


def fix_cut(n):
    """Rimi e. parduotuvė pavadinimus nukerpa ties 45 ženklais: „… VICHY CLASSIQUE, 1,5“, „… VYTAUTAS, 500m“ – atstatomas matavimo vienetas."""
    m = re.search(r"(?<=[ ,])(\d+(?:[.,]\d+)?)([mk]?)$", n)
    if not 43 <= len(n) <= 45 or not m or re.search(r"\bnr\.? ?\S*$|daž", n, re.I): return n
    q, cut = float(m.group(1).replace(",", ".")), m.group(2); low = n.lower()
    if cut: u = "ml" if cut == "m" and q >= 20 else "kg" if cut == "k" else ""
    elif re.search(r"gėrim|vand|sultys|sulč|nektar|sirup|\bgira|limonad|pienas|kefyr|alus|vynas|aliej", low): u = "l" if q <= 10 else "ml" if q >= 100 else ""
    elif re.search(r"kremas|losjon|šampūn|želė|serum|tonik|purškik|dezodor", low): u = "ml" if q >= 10 else ""
    elif re.search(r"priesk|mišin|pipir|arbat|kava|kavos|saldain|sausain|miltai|užkand|traškuč|riešut|sūris|dešr|kruop|dribsn", low): u = "g" if q >= 10 else ""
    else: u = ""
    return f"{n[:m.start()]}{m.group(1)} {u}" if u else n


# leidinių teksto (OCR) klaidos, pasikartojančios kas savaitę
TYPOS = [(re.compile(a), b) for a, b in ((r"\bdže mu\b", "džemu"), (r"\b([Pp])adėžas", r"\1adažas"), (r"\bGalvusus\b", "Gaivusis"), (r"\bMala kava\b", "Malta kava"), (r"\bMarinnoti\b", "Marinuoti"), (r"\bSušiak rinkinys", "Sušių rinkinys"))]


def tidy(store, n, p, u):
    """Šaltinio pavadinimas → rodomas: be kasos pastabų, nuolaidos likučių („31% Sausainiai“) ir vieneto kainų. None – ne prekė („3 € kuponas“)."""
    if JUNK_LT.search(n): return None
    u = list(u) + [None, ""][len(u) - 2:] if len(u) < 4 else list(u)
    n = re.sub(r"[,\s]*\(?\s*nuolaida taikoma kasoje\s*\)?", "", n, flags=re.I)
    # kiekio ir vieneto kainos paaiškinimai, tyrimų išnašos: „… 580 ml / gryn. kiekio 300 g 1 vnt. = 2,19 €“, „… 40 vnt. Remiantis tyrimu …“
    n = re.sub(r"\s*/\s*gryn\. kiekio.*$|[,\s]+1\s*(?:vnt\.?|kg|l)\s*=\s*\d.*$|\s+Remiantis\b.*$", "", n)
    m = re.search(r"\s(\d{1,3}),(\d{2})(?= \d+ ?(?:vnt|g|kg|ml|l)\b)", n) if store == "Lidl" else None
    if m:      # įprasta kaina pavadinimo viduryje: „All in 1 6,99 40 vnt.“
        v = float(f"{m.group(1)}.{m.group(2)}"); n = n[:m.start()] + "," + n[m.end():]
        if p is not None and v > p and not u[2]: u[2] = v
    for a, b in TYPOS: n = a.sub(b, n)
    # vien savybė be prekės („Aksominis“, „Apie 50 x 70 cm“, „Griežinėliais, 250 g“) – neaišku, kas tai
    if re.match(r"Apie \d|Griežinėliais\b", n) or re.fullmatch(r"\w+in(is|ė)", n) and categories.classify(n) == "kita": return None
    m = re.match(r"(\d{1,2})\s?%\s+(?=[A-ZĄČĘĖĮŠŲŪŽ])", n)
    if m:
        n = n[m.end():]
        if p is not None and not u[2] and not u[3]: u[3] = f"−{m.group(1)} %"
    if store == "Rimi": n = fix_cut(n)
    if store == "Lidl" and re.search(r"\bsu lidl plus\b", n, re.I):      # „OCEAN SEA Su Lidl Plus Jūrinių lydekų filė“ – tai kainos sąlyga
        n = re.sub(r"[,\s]*\bsu lidl plus\b", "", n, flags=re.I)
        if "Lidl Plus" not in (u[3] or ""): u[3] = "su Lidl Plus" + (", " + u[3] if u[3] else "")
    if store == "Lidl": n = re.sub(r"(?<=\d )(g|kg|ml|l) \d{4}$", r"\1", re.sub(r"(?:, \d{4}){1,3}(?=, \d)", "", re.sub(r"\s+", " ", n)))      # prekių kodai: „…, 4020, 2961, 2 l“, „500 g 2046“
    if ":" in n and re.search(r"rinkin", n, re.I):
        w = re.search(r"(\d+[.,]\d{2})\s*(?:eur|€)\s*/\s*(kg|l)\b", n, re.I) or re.search(r"\b1\s*(kg|l)\s*[–-]\s*(\d+[.,]\d{2})\s*€", n)
        n = re.sub(r"[•,\s]*" + _UP + r"\s*/\s*(?:kg|l)\b\*?\.?|[•,\s]*\b1\s*(?:kg|l|vnt\.?)\s*[–-]\s*" + _UP + r"|\*+\s*prekių kiekis ribotas\.?|\*?\.?\s*pasiūlymas galioja.*$", "", n, flags=re.I)
        n = re.sub(r"(\d ?(?:g|kg|ml|l|vnt\.))/(?:rink|pak)\b\.?", r"\1", n)
        head, _, body = n.partition(":"); body = re.sub(r"\s*•\s*", ", ", body).strip(" ,;*")
        if body.lower().startswith(head.lower() + ":"): body = body[len(head) + 1:].strip(" ,")
        if w and p and not re.search(r"\d\s*(kg|g|ml|l)\b", body, re.I):      # „g, 54,83 Eur/kg“ – svoris apskaičiuojamas iš kainos
            v = next(float(x.replace(",", ".")) for x in w.groups() if x[0].isdigit()); lt = "l" in [x.lower() for x in w.groups()]; q = round(p / v * 1000)
            body = re.sub(r"^(g|ml|pak\.?)(/(pak|rink)\.?)?\b[,. ]*|(?<=[, ])(g|ml)(/(pak|rink)\.?)?$", "", body).strip(" ,"); body = (body + ", " if body else "") + (f"{q} {'ml' if lt else 'g'}" if 5 <= q < 1000 else f"{q / 1000:g} {'l' if lt else 'kg'}".replace(".", ","))
        body = re.sub(r"^pak\.,\s*", "", body)
        n = f"{head.strip()}: {body}" if body else head.strip()
    return re.sub(r"\s+", " ", n).strip(" ,"), p, tuple(u)


def drop_unit_dups(items):
    """Iš PDF kartais perskaitoma vieneto kaina: „Tarkuotas mocarelos sūris – 5,96“, kai šalia yra „…, 250 g – 1,49“ (5,96 €/kg). Tokios nerodom."""
    import menu_check
    SZ = re.compile(r"\d\s*(kg|g|ml|l|vnt|pak|rit|cm|mm|dal)\b", re.I); by = {}
    tk = lambda n: {w[:7] for w in re.findall(r"[a-z0-9]{4,}", categories.norm(n))}
    for it in items:
        if it[2] is not None and SZ.search(it[1]):
            v = menu_check.unit(it[1], it[2], "", "", it[8])
            if v and abs(v - it[2]) > 0.02: by.setdefault((it[0], round(v, 2)), []).append(tk(it[1]))
    def bad(it):
        if it[2] is None or SZ.search(it[1]) or len(it) > 11 and it[11]: return False      # su nuotrauka – iš patikimo šaltinio
        t = tk(it[1])
        return len(t) >= 2 and any(len(t & o) >= max(2, 0.6 * len(t)) for d in (-0.01, 0, 0.01) for o in by.get((it[0], round(it[2] + d, 2)), []))
    out = [it for it in items if not bad(it)]
    if len(out) < len(items): print(f"   vieneto kainos vietoj prekės kainos: išmesta {len(items) - len(out)}")
    return out


def drop_same(items):
    """Ta pati prekė iš dviejų šaltinių, parašyta beveik vienodai („Mandarinai CLEMENTINES, 1 kg“ ir „Mandarinai Clementines, 1 kl., kg“;
    „DELUXE Makaronai“ ir „DELUXE Makaronai, 500 g“): ta pati parduotuvė ir kaina, tie patys žodžiai – lieka viena."""
    SZ = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?) ?(kg|g|ml|l|vnt)\b\.?", re.I)
    def parts(n):
        n = re.sub(r"\b1 ?(kl|klasė|klase)\b\.?|\b\d+\+? ?mm\b", " ", n.lower())
        sz = {re.sub(r"\s", "", "".join(m.groups())).replace(",", ".") for m in SZ.finditer(n)} | ({"1kg"} if re.search(r"(?<!\d)(?<!\d )\bkg\b\.?\s*$", n) else set())
        return frozenset(re.findall(r"[a-z0-9]+", categories.norm(SZ.sub(" ", re.sub(r"[, ]+kg\.?\s*$", "", n))))), sz
    g, h = {}, {}
    for k, it in enumerate(items):
        if it[2] is None: continue
        w, sz = parts(it[1])
        if len(w) >= 2: g.setdefault((it[0], round(it[2], 2), w), []).append((k, sz)); h.setdefault((it[0], w, frozenset(sz)), []).append(k)
    drop = set()
    # ta pati prekė ir už akcijos, ir už įprastą kainą („… 2,09 (2,99)“ ir „… 2,99“) – lieka akcija (jei jai nereikia kortelės)
    for L in h.values():
        for b in L:
            B = items[b]
            if B[6] or B[8]: continue
            for a in L:
                A = items[a]
                if a != b and A[6] and abs(A[6] - B[2]) < 0.011 and not A[8] and (not A[5] or not B[4] or A[5] <= B[4]) and (not B[5] or not A[4] or B[5] <= A[4]) and (not A[4] or not B[4] or A[4] >= B[4]):
                    drop.add(b); break
    for L in g.values():
        L = [x for x in L if x[0] not in drop]
        L.sort(key=lambda x: (not x[1], len(items[x[0]]) < 12, not items[x[0]][6], x[0]))      # pirma – su kiekiu, su nuotrauka, su sena kaina
        for i, (k, sz) in enumerate(L):
            if k in drop: continue
            for k2, sz2 in L[i + 1:]:
                a, b = items[k], items[k2]
                if k2 in drop or sz2 and sz2 != sz or a[6] and b[6] and abs(a[6] - b[6]) > 0.02: continue
                if not a[6] and b[6]: a[6] = b[6]
                if b[8] and not a[8]: a[8] = b[8]
                a[4] = max(a[4] or "", b[4] or "") if a[4] and b[4] else a[4] or b[4]; a[5] = min(a[5], b[5]) if a[5] and b[5] else a[5] or b[5]
                drop.add(k2)
    if drop: print(f"   ta pati prekė iš dviejų šaltinių: išmesta {len(drop)}")
    return [it for k, it in enumerate(items) if k not in drop]


def finalize(cfg, new, status, old, oldmap, oldimg):
    stores = list(cfg); today = datetime.date.today().isoformat()
    out_items = []
    # OCR taisymai (raidės, nuotrupos, dublikatai) – tik parduotuvėms, kurių duomenys šįkart gauti per OCR
    OCR = {st for st in stores if any("OCR" in x for x in status.get(st, {}).get("sources", []))}
    vocab = fixnames.build_vocab([n for st in stores if st not in OCR for (n, _p) in new.get((st, "l"), oldmap.get((st, "l"), {}))])
    for store in stores:
        for kind in ("l",):
            d = new.get((store, kind), oldmap.get((store, kind), {}))
            for (n, p), u in d.items():
                if u[0] and u[0] < today: continue      # pasibaigusios (parduotuvės, kurios šįkart nerinktos ar nepavyko)
                im = IMG.get((store, n, p)) or ak_img(store, n, p, u)
                n = re.sub(r"\s*\|\s*", ", ", n.replace("\u00a0", " "))
                n = re.sub(r"\s+", " ", n).strip()                                    # ir eilučių lūžiai
                n = re.sub(r"[,\s]*(?<![A-Za-zĄČĘĖĮŠŲŪŽąčęėįšųūž])(AW|SS|CH|HW|FW)\d{2}\b", "", n).strip(" ,")   # sezonų kodai (Rimi)
                n = re.sub(r"\s+\d{6,}$", "", n)                                       # prekės kodas gale
                if store in OCR:
                    n = re.sub(r"\s[\"'|~^]+[^\W\d_]{0,2}(?=\s)", "", fixnames.restore(n, vocab))
                if fixnames.is_fragment(n): continue
                n0 = n; r = tidy(store, n, p, u)
                if not r: continue
                n, p, u = r
                it = [stores.index(store), n, p, kind, u[0], u[1], u[2] if len(u) > 2 else None, categories.IDS.index(cat_of(n, u, store)), u[3] if len(u) > 3 else ""]
                im = im or oldimg.get((store, n, p)) or oldimg.get((store, n0, p))
                if im and im[0]: it += [None, None, im[0], im[1] or ""]
                out_items.append(it)
    out_items = dedupe(drop_same(drop_unit_dups(out_items)), {stores.index(s) for s in OCR if s in stores})
    out_items.sort(key=lambda x: (x[1], x[2] if x[2] is not None else -1))
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    for _s in cfg:
        if (_s, "l") in new and new[(_s, "l")] and _s in status: status[_s]["t"] = now_iso   # šįkart surinkta (sveikatos patikrai)
    for _s in cfg:
        if _s not in status and _s in old.get("status", {}): status[_s] = old["status"][_s]   # nevykdyta – paliekam seną informaciją
    out = {"v": 11, "run": {"url": os.environ.get("RUN_URL", ""), "event": os.environ.get("EVENT", "")}, "cats": [{"id": c[0], "name": c[1], "icon": c[2]} for c in categories.META], "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(), "stores": stores, "status": status, "imgp": IMGP, "items": out_items}
    try:
        import history; history.apply(out, "lt")
    except Exception as e: print("   istorija:", e)
    (ROOT / "prices.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False, indent=1), "iš viso:", len(out_items))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store"); ap.add_argument("--probe"); ap.add_argument("--pdf")
    ap.add_argument("--part", help="tik surinkti ir įrašyti dalį (lygiagrečiam rinkimui)")
    ap.add_argument("--merge", help="aplankas su dalimis lt-*.json -> prices.json")
    ap.add_argument("--local", action="store_true", help="tavo kompiuteryje: tikras Chrome langas")
    a = ap.parse_args()
    if a.pdf:
        res, mode = leaflets.parse_pdf(a.pdf)
        print(mode, len(res))
        for r in res[:40]: print(r)
        return
    cfg = {k: v for k, v in json.load(open(HERE / "stores.json", encoding="utf-8")).items() if not k.startswith("_")}
    if a.merge:
        old, oldmap, oldimg = load_old()
        new, status = load_parts(a.merge)
        finalize(cfg, new, status, old, oldmap, oldimg)
        return
    with sync_playwright() as pw:
        if a.local:
            try: br = pw.chromium.launch(channel="chrome", headless=False)
            except Exception: br = pw.chromium.launch(headless=False)
        else:
            br = pw.chromium.launch(headless=True)
        ctx = br.new_context(user_agent=UA, locale="lt-LT")
        page = ctx.new_page()
        if a.probe:
            sel = cfg.get(a.store, {}).get("catalog", {}).get("selectors")
            res = scrape_page(page, a.probe, sel, "probe")
            print(f"Rasta {len(res)} prekių:")
            for n, p in res[:15]: print("  ", p, n)
            pp, vv = find_pdfs(page, a.probe, ".*"); print("PDF:", sorted(pp)[:10]); print("Nuorodos:", sorted(vv)[:40])
            print("Žr. scraper/debug/probe.*"); return
        old, oldmap, oldimg = load_old()
        new, status = scrape_stores(ctx, page, cfg, a.store, oldmap)
        br.close()
    if a.part:
        save_part(a.part, new, status)
        return
    finalize(cfg, new, status, old, oldmap, oldimg)

if __name__ == "__main__":
    main()
