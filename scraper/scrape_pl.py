#!/usr/bin/env python3
"""Lenkijos parduotuvių akcijos (tik oficialios parduotuvių svetainės) -> prices_pl.json.
  python scraper/scrape_pl.py                 # visos
  python scraper/scrape_pl.py --store Dino    # tik viena (kitų duomenys paliekami)
Kainos zlotais; programėlė rodo ir eurais pagal ECB kursą (rate)."""
import argparse, collections, datetime, json, os, re, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright
import categories, pl_lt, pl_cat
from common import HERE, UA

ROOT = HERE.parent
OUT = ROOT / "prices_pl.json"
DEBUG = os.environ.get("DEBUG") == "1"
DBG = HERE / "debug"
TODAY = datetime.date.today()

STORES = {
    "Biedronka": {"info": "Leidiniai iš biedronka.pl – kainos ir akcijos atpažįstamos iš leidinio paveikslėlių (OCR), todėl gali pasitaikyti netikslumų. Dauguma akcijų – su Moja Biedronka kortele."},
    "Kaufland": {"info": "Savaitės pasiūlymai iš sklep.kaufland.pl. Dalis kainų – su Kaufland Card."},
    "Lidl PL": {"info": "Visi galiojantys leidiniai (PDF) iš lidl.pl. Dalis kainų – su Lidl Plus."},
    "Dino": {"info": "„Teraz taniej“ ir teminės akcijos iš marketdino.pl."},
    "POLOmarket": {"info": "Akcijos iš polomarket.pl. Dauguma kainų – su POLOkarta."},
    "Aldi": {"info": "Savaitės pasiūlymai iš aldi.pl (maistas ir ne maisto prekės)."},
    "Rossmann": {"info": "Akcijos iš rossmann.pl (kosmetika, higiena, namų prekės)."},
    "Action": {"info": "Savaitės akcijos iš action.com/pl-pl."},
}

TILES_JS = r"""(sel)=>[...document.querySelectorAll(sel)].map(e=>{const ids=[];for(let p=e;p;p=p.parentElement){if(p.id)ids.push(p.id)}
 const tw=document.createTreeWalker(e,NodeFilter.SHOW_TEXT),lt=[];let n;while(n=tw.nextNode()){const x=n.textContent.trim();if(x)lt.push(x)}
 const a=e.tagName=='A'?e:(e.querySelector('a[href]')||e.closest('a'));
 // prekės nuotrauka: img – pirmas paveikslėlis (Kaufland), imgL – didžiausias (ne ženkliukai „Nowość“, logotipai)
 const S=i=>i?(i.currentSrc||i.src||i.getAttribute('data-src')||(i.getAttribute('srcset')||'').trim().split(/\s+/)[0]||''):'';
 const ims=[...e.querySelectorAll('img')].map(i=>{const r=i.getBoundingClientRect();return [r.width*r.height,i]}).sort((x,y)=>y[0]-x[0]);
 return {t:e.innerText||'',lt:lt.join('\n'),h:a?a.href:'',ids:ids.join(' '),img:S(e.querySelector('img')),imgL:S(ims.length?ims[0][1]:null)}})"""


def dump(name, text):
    if DEBUG:
        DBG.mkdir(exist_ok=True); (DBG / name).write_text(text, encoding="utf-8")


# puslapio eilutės su datomis („Oferta ważna od 17.12 do 23.12“) – galiojimui, kai prekės kortelėje datos nėra
PAGE_TXT = {}
PAGE_DATES_JS = r"""()=>document.body.innerText.split('\n').map(s=>s.trim()).filter(s=>s.length<220&&/\d{1,2}\.\d{1,2}/.test(s)&&/(od|do|ważn|wazn|obowiąz|promocj|oferta|gazetk|termin|tydzie)/i.test(s)).slice(0,80).join('\n')"""
PROMO_DATES = {}   # Rossmann: prekės nr. -> (nuo, iki) iš puslapio duomenų (promotionFrom / promotionTo)
PD_RX = re.compile(r'"promotionFrom"\s*:\s*"(\d{4}-\d\d-\d\d)T[^"]*"\s*,\s*"promotionTo"\s*:\s*"(\d{4}-\d\d-\d\d)')

def promo_dates(text):
    text = text.replace('\\"', '"')
    for m in PD_RX.finditer(text):
        sk = re.findall(r"/product_\d+_\w+/(\d+)_", text[max(0, m.start() - 9000):m.start()])
        if sk: PROMO_DATES[sk[-1]] = (m.group(1), m.group(2))


def tiles(ctx, url, sel, max_scroll=40):
    pg = ctx.new_page(); jl = []
    if DEBUG:   # derinimui: JSON atsakymai su datomis (ar puslapis pats gauna galiojimo laikotarpį)
        def onj(r):
            try:
                if "json" in (r.headers.get("content-type") or "") and len(jl) < 10:
                    t = r.text()
                    if re.search(r"(?i)(date|valid|termin|promotion|obowiaz|from|to)\"\s*:", t): jl.append(r.url + "\n" + t[:6000])
            except Exception: pass
        pg.on("response", onj)
    if "rossmann.pl" in url:
        def on(r):
            if "productscatalog/api" in r.url:
                try: promo_dates(r.text())
                except Exception: pass
        pg.on("response", on)
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=60000)
        try: pg.wait_for_load_state("networkidle", timeout=8000)
        except Exception: pass
        for b in ("Akceptuj wszystkie", "Akceptuj wszystko", "Zaakceptuj wszystkie", "Akceptuję", "Zgadzam się"):
            try: pg.get_by_role("button", name=b).first.click(timeout=1500); break
            except Exception: pass
        last, same = 0, 0
        for _ in range(max_scroll):
            pg.mouse.wheel(0, 2500); pg.wait_for_timeout(450)
            n = pg.evaluate(f"()=>document.querySelectorAll({json.dumps(sel)}).length")
            same = same + 1 if n == last else 0; last = n
            if same >= 6: break
        if "rossmann.pl" in url:
            try: promo_dates(pg.content())
            except Exception: pass
        PAGE_TXT[url] = pg.evaluate(PAGE_DATES_JS)
        if DEBUG:
            key = re.sub(r"\W+", "_", url)[-70:]
            dump(f"pagedates_{key}.txt", PAGE_TXT[url])
            if jl: dump(f"pjson_{key}.txt", "\n\n=====\n".join(jl))
        return pg.evaluate(TILES_JS, sel)
    except Exception as e:
        print("   puslapis nepavyko:", url, str(e)[:200]); return []
    finally:
        pg.close()


def _lev1(a, b):
    """Ar žodžiai skiriasi ne daugiau kaip viena raide (pakeista, praleista ar pridėta)."""
    if a == b: return True
    if abs(len(a) - len(b)) > 1: return False
    if len(a) == len(b): return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b): a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]: i += 1
    return a[i:] == b[i + 1:]


DIA = set("ąćęłńóśźżéöüáàèìòùâêîôûäëïçñ")
def _diacritic_diff(a, b):
    """Ar vienos raidės skirtumas susijęs su diakritiku (pakeista, pridėta ar praleista raidė su ženklu)."""
    if len(a) == len(b):
        k = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
        if k >= len(a) - 2 and a[k] in "ąęaeoyiuó" and b[k] in "ąęaeoyiuó": return False   # galūnė („złotą“ ≠ „złote“)
        return a[k] in DIA or b[k] in DIA
    if len(a) > len(b): a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]: i += 1
    return b[i] in DIA


def lines(t):
    return [x.strip().replace("\xa0", " ") for x in t.split("\n") if x.strip()]


def zl(s):
    m = re.search(r"(\d{1,5})[,.](\d{2})", s or "")
    return round(int(m.group(1)) + int(m.group(2)) / 100, 2) if m else None


def ddmm(s, end=False):
    """„14.12.“ -> 2026-12-14 (metai pagal šiandieną)."""
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.?(\d{4})?", s or "")
    if not m: return ""
    y = int(m.group(3) or TODAY.year); mo, d = int(m.group(2)), int(m.group(1))
    if not m.group(3) and mo < TODAY.month - 6: y += 1
    elif not m.group(3) and mo > TODAY.month + 6: y -= 1   # sausį – dar gruodžio data
    try: return datetime.date(y, mo, d).isoformat()
    except ValueError: return ""


SIZE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:x\s*\d+(?:[.,]\d+)?\s*)?(?:kg|g|ml|l|szt\.?|el\.?|cm|m)\b", re.I)


JUNK = re.compile(r"(zawiera \d+ gram|alkoholu etylowego)|^(od |do |przy |w |z |na |i |lub |za |cena|oferta|tylko|ważn|każd|aktywuj|kupon|zeskanuj|limit|rabat|\d+\s*%|-|\d+[.,]\d+$)", re.I)


def item(name, price, old=None, frm="", until="", deal=""):
    name = re.sub(r"\s+", " ", name or "").strip(" ,;-")
    name = re.sub(r"\s*\|\s*(różne|rozne)\s+(kolory|warianty|rodzaje|wzory)\b", "", name, flags=re.I)
    name = re.sub(r"\s*\|\s*", ", ", name)
    if not name or JUNK.match(name) or not name[0].isupper() and not name[0].isdigit() or len(re.findall(r"[A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ]", name)) < 4: return None
    if not price or price <= 0 or price > 20000: return None
    if old and old <= price: old = None
    return {"name": name[:160], "price": price, "old": old, "from": frm, "until": until, "deal": deal}


# ---------- parduotuvės ----------

def p_dino(t):
    L = lines(t); deal = []; price = old = None; name = ""; size = ""
    i = next((k for k in range(len(L) - 1) if re.fullmatch(r"\d{1,4}", L[k]) and re.fullmatch(r"\d{2}", L[k + 1])), None)
    if i is None: return None
    price = int(L[i]) + int(L[i + 1]) / 100
    head = " ".join(L[:i])
    if re.search(r"(\d+)\s*\+\s*(\d+)", head): deal.append(re.search(r"\d+\s*\+\s*\d+", head).group(0).replace(" ", "") + " gratis")
    m = re.search(r"PRZY ZAKUPIE\s+(\d+)\s+SZT", head, re.I)
    if m: deal.append(f"perkant {m.group(1)} vnt.")
    rest = [x for x in L[i + 2:] if not re.fullmatch(r"ZA SZT\.?|CENA BEZ PROMOCJI|/ ?1 opak\.?|Dodaj do listy zakupów|\*.*", x, re.I)]
    for x in rest:
        if not name and re.search(r"[A-Za-ząćęłńóśźż]{3}", x) and not re.match(r"(Cena|Najniższa|\(|OD |DO )", x, re.I): name = x; continue
        if name and not size and SIZE.search(x) and not re.match(r"(Cena|Najniższa|\()", x, re.I): size = x.lstrip("/ ")
    m1 = re.search(r"Cena przy zakupie 1 szt\.\s*([\d,]+)", t); mN = re.search(r"Cena za szt\. przy zakupie (\d*)\s*szt\.\s*([\d,]+)", t)
    if mN: price = zl(mN.group(2)); old = zl(m1.group(1)) if m1 else None
    mo = re.search(r"Cena przed obniżką:\s*([\d,]+)", t)
    if mo and not old: old = zl(mo.group(1))
    frm = ddmm(re.search(r"OD [A-ZĄĆĘŁŃÓŚŹŻ]+ (\d{1,2}\.\d{1,2})", t).group(1)) if re.search(r"OD [A-ZĄĆĘŁŃÓŚŹŻ]+ (\d{1,2}\.\d{1,2})", t) else ""
    mu = re.search(r"DO [A-ZĄĆĘŁŃÓŚŹŻ]+ (\d{1,2}\.\d{1,2})", t)
    return item(f"{name}, {size}" if size and size not in name else name, round(price, 2), old, frm, ddmm(mu.group(1)) if mu else "", ", ".join(deal))


def p_polo(t):
    L = lines(t)
    if not L: return None
    name = L[0]; deal = []
    m = re.search(r"^(\d{1,5})\s*/\s*(?:\d+\s*)?([A-ZĄĆĘŁŃÓŚŹŻ]+)", t, re.M | re.I)
    if not m: return None
    s = m.group(1); price = int(s[:-2] or 0) + int(s[-2:]) / 100
    if m.group(2).upper() == "KG":
        if not SIZE.search(name): name += ", 1 kg"
        # „Mango 4 kg“ – dėžės svoris, o kaina už kg („8,5kg luz“, „max. 2kg“ programėlė atpažįsta pati)
        elif re.search(r"\d\s*kg\b", name, re.I) and not re.search(r"\bluz(em)?(?![a-z])|\bmax\b|\b1\s*kg\b", name, re.I): name += ", kg"
    mg = re.search(r"(\d+)\s*\+\s*(\d+)\s*GRATIS", t, re.I)
    if mg: deal.append(f"{mg.group(1)}+{mg.group(2)} gratis")
    if re.search(r"POLOKART", t, re.I): deal.append("su POLOkarta")
    mq = re.search(r"PRZY ZAKUPIE (\d+) SZT", t, re.I)
    if mq: deal.append(f"perkant {mq.group(1)} vnt.")
    mo = re.search(r"CENA REGULARNA:\s*([\d.,]+)", t, re.I)
    old = float(mo.group(1).replace(",", ".")) if mo else None
    return item(name, round(price, 2), old, deal=", ".join(deal))


def p_aldi(t, ids=""):
    L = lines(t)
    if len(L) < 2: return None
    name = L[-1]; j = L.index(name)
    prev = L[j - 1] if j > 0 else ""
    brand = prev if prev and not re.search(r"%|GRATIS|TANIEJ|Nowość|NOWOŚĆ|PROSTO Z PIECA|SUPER", prev) else ""
    nums = [k for k in range(j + 1, len(L)) if re.fullmatch(r"\d{1,5},\d{2}", L[k])]
    if not nums: return None
    i = nums[0]; price = zl(L[i]); old = None
    if i + 1 < len(L) and re.fullmatch(r"\d{1,5},\d{2}", L[i + 1]): old = zl(L[i + 1]); i += 1
    mo = re.search(r"CENA REGULARNA:\s*([\d,]+)", t, re.I)
    if mo and not old: old = zl(mo.group(1))
    unit = L[i + 1] if i + 1 < len(L) else ""
    size = re.sub(r"^(sztuka|opak\.|litr|zestaw|para|słoik|butelka|puszka|kubek|tacka|siatka|pęczek|karton)\s*", "", unit, flags=re.I) if SIZE.search(unit) and "=" not in unit else ""
    if not size and re.search(r"cena za kg|^kg$", unit, re.I): size = "1 kg"
    # „400 g - 400 g“, „1,5 l - 1.5 l“, „cena za kg - 1000 g“, „. 4 szt. - 1 Opak.“, „- 1 Szt.“ → vienas dydis
    size = re.sub(r"^[\s.,-]+", "", size)
    if " - " in size:
        a, b = [x.strip(" .,") for x in size.split(" - ", 1)]
        size = "1 kg" if re.search(r"cena za kg", a, re.I) else a if SIZE.search(a) else b
    deal = []
    hd = " ".join(L[j:nums[0]])
    if re.search(r"(\d+)\s*\+\s*(\d+)\s*GRATIS", hd): deal.append(re.search(r"\d+\s*\+\s*\d+", hd).group(0).replace(" ", "") + " gratis")
    mq = re.search(r"PRZY ZAKUPIE (\d+) SZT", hd, re.I)
    if mq: deal.append(f"perkant {mq.group(1)} vnt.")
    mcd = re.search(r"(\d+)%\s*CO DRUGA", t, re.I)
    if mcd or re.search(r"CO DRUGA", hd, re.I):
        # nurodyta antros prekės kaina – rodom vidutinę vienos kainą perkant 2 (kaip „1+1“ Lietuvoje)
        if old and price and old > price: price = round((old + price) / 2, 2)
        deal.append(f"perkant 2 vnt. (antrai −{mcd.group(1)} %)" if mcd else "perkant 2 vnt. (antrai nuolaida)")
    nm = (brand + " " if brand else "") + name
    # sekcijos id: „pon--niedz--14-20-12-…“ (viename mėnesyje) arba „pon--sob--28-12-2-01-…“ (per mėnesio ribą)
    m4 = re.search(r"(\d{1,2})-(\d{1,2})-(\d{1,2})-(\d{1,2})\b", ids)
    m = re.search(r"(\d{1,2})-(\d{1,2})-(\d{1,2})\b", ids)
    frm = until = ""
    if m4: frm = ddmm(f"{m4.group(1)}.{m4.group(2)}"); until = ddmm(f"{m4.group(3)}.{m4.group(4)}")
    elif m: frm = ddmm(f"{m.group(1)}.{m.group(3)}"); until = ddmm(f"{m.group(2)}.{m.group(3)}")
    else:
        m = re.search(r"(\d{1,2})-(\d{1,2})-", ids)
        if m: frm = ddmm(f"{m.group(1)}.{m.group(2)}")
    return item(f"{nm}, {size}" if size and size not in nm else nm, price, old, frm, until, ", ".join(deal))


def p_rossmann(t):
    L = [x for x in lines(t) if not re.fullmatch(r"MEGA!|TYLKO U NAS|NOWE|NOWOŚĆ|\d,\d|PROMOCJA|-?\d+%|SUPER CENA|TANIEJ", x, re.I)]
    i = next((k for k, x in enumerate(L) if re.fullmatch(r"[\d ]+,\d{2} zł", x)), None)
    if i is None or i == 0: return None
    name = " ".join(L[max(0, i - 2):i]); price = zl(L[i].replace(" ", ""))
    mo = re.search(r"Cena\s*regularna:\s*([\d ]+,\d{2})", t)
    return item(name, price, zl(mo.group(1).replace(" ", "")) if mo else None)


def p_action(t):
    L = lines(t)
    i = next((k for k in range(len(L) - 1) if re.fullmatch(r"\d{1,4}", L[k]) and re.fullmatch(r"\d{2}", L[k + 1])), None)
    if i is None: return None
    price = int(L[i]) + int(L[i + 1]) / 100
    old = zl(L[i + 2]) if i + 2 < len(L) and re.fullmatch(r"\d+,\d{2}", L[i + 2]) else None
    name = L[0]
    if len(L) > 1 and not re.search(r" z 5$|^\(\d+\)$|zł/", L[1]): name += ", " + L[1]
    return item(name, round(price, 2), old)


def p_kaufland(t):
    L = lines(t)
    if not L: return None
    stop = next((k for k, x in enumerate(L) if re.match(r"\(=|-\d+%|\d+,\d{2}|Cena z kart|tylko$|z Kaufland|cena przed|najniższa", x, re.I)), len(L))
    nm = L[:stop]
    if not nm: return None
    size = nm[-1] if len(nm) > 1 and SIZE.search(nm[-1]) else ""
    if size: nm = nm[:-1]
    size = re.sub(r"\s*(opakowanie|sztuka|butelka|puszka|słoik|kubek)\b", "", size).strip()
    name = " ".join(nm)
    m = re.search(r"(?m)^(\d{1,5},\d{2})$", t) or re.search(r"tylko\s*(\d{1,5},\d{2})", t) or re.search(r"-\d+%\s*(\d{1,5},\d{2})", t)
    if not m: return None
    mo = re.search(r"(\d{1,5},\d{2})\s*\n?\s*(?:najniższa cena z 30 dni )?(?:cena )?przed obniżką", t)
    deal = "su Kaufland Card" if re.search(r"Card XTRA|z kartą", t, re.I) else ""
    # „Ser koryciński, 100 g … 64,90“ – kaina už 1 kg (vieneto kaina ta pati), o ne už 100 g
    mk = re.search(r"\(=[^)]*?(\d{1,5},\d{2})", t)
    if re.fullmatch(r"100\s*g", size) and (zl(m.group(1)) >= 40 or mk and mk.group(1) == m.group(1)): size = "1 kg"
    wd = TODAY.weekday(); thu = TODAY - datetime.timedelta(days=(wd - 3) % 7)
    return item(f"{name}, {size}" if size else name, zl(m.group(1)), zl(mo.group(1)) if mo else None, thu.isoformat(), (thu + datetime.timedelta(days=6)).isoformat(), deal)


PAGES = {
    "Kaufland": [("https://sklep.kaufland.pl/oferta/aktualny-tydzien.html", "a.k-product-tile", p_kaufland)],
    "Dino": [("https://marketdino.pl/kategoria/teraz-taniej", 'a[href*="/produkt/"]', p_dino),
             ("https://marketdino.pl/", 'a[href*="/produkt/"]', p_dino)],
    "POLOmarket": [("https://polomarket.pl/oferta-lojalnosciowa?category=wszystkie-produkty", ".product-card", p_polo)],
    "Aldi": [("https://www.aldi.pl/oferty.html", ".product-tile", p_aldi)],
    "Rossmann": [(f"https://www.rossmann.pl/promocje?Page={n}", '[data-testid="product-container"]', p_rossmann) for n in range(1, 41)],
    "Action": [(f"https://www.action.com/pl-pl/promocja-tygodnia/?page={n}", 'a[data-testid="product-card-link"]', p_action) for n in range(1, 13)],
}


def crawl_tiles(ctx, store):
    out, seen_pages = {}, set()
    for url, sel, fn in PAGES[store]:
        ts = tiles(ctx, url, sel)
        sig = tuple(sorted(t["h"] or t["t"][:40] for t in ts))[:30]
        if not ts or sig in seen_pages:
            if "page=" in url.lower(): break   # puslapiai baigėsi
            continue
        seen_pages.add(sig)
        dump(f"pl_{store}_{len(seen_pages)}.txt", "\n\n----\n".join(t["t"] + "\n[ids] " + t["ids"][:200] for t in ts))
        n0 = len(out)
        for t in ts:
            try: r = fn(t["t"], t["ids"]) if fn is p_aldi else fn(t["lt"]) if fn is p_kaufland else fn(t["t"])
            except Exception as e: r = None; print("   klaida:", e)
            if r:
                if store == "Rossmann" and not r.get("until"):
                    m = re.search(r",(\d+),\d+/?$", t.get("h") or "")
                    if m and m.group(1) in PROMO_DATES: r["from"], r["until"] = PROMO_DATES[m.group(1)]
                im = (t.get("img") if store == "Kaufland" else t.get("imgL")) or ""
                if im.startswith("http") and not re.search(r"placeholder|blank|spacer|lazy|loader|1x1|pixel|logo|\.svg(\?|$)", im, re.I):
                    r["img"] = im                                   # prekės nuotrauka iš parduotuvės puslapio
                if store == "Kaufland":
                    if t.get("h") and "/oferta/" in t["h"] and "#" not in t["h"][-1:]: r["link"] = t["h"]
                out[(r["name"].lower(), r["price"])] = r
        print(f"   {url[-60:]}: kortelių {len(ts)}, naujų prekių {len(out) - n0}")
    return list(out.values())


def crawl_lidl(ctx):
    import scrape, lidl, leaflets
    pg = ctx.new_page()
    pdfs, viewers = scrape.find_pdfs(pg, "https://www.lidl.pl/c/nasze-gazetki/s10008614", r"lidl\.pl/l/pl/gazetki/")
    pg.close(); out = {}
    for k, v in enumerate(sorted(viewers)[:10]):
        p, *_ = scrape.crawl_viewer(ctx, v, "LidlPL", k); pdfs |= p
    for u in sorted(pdfs)[:12]:
        try:
            body = ctx.request.get(u, timeout=400000).body()
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(body); f.flush()
                res = lidl.parse(f.name)
                if len(res) < 10: res = leaflets.parse_text(leaflets.pdf_text(f.name)[0], TODAY.year)
            d0 = scrape.PDF_DATES.get(u, ("", ""))
            if d0[1] and d0[1] < TODAY.isoformat(): continue
            print(f"   {u[-50:]}: {len(res)} prekių")
            for r in res:
                old = r[4] if len(r) > 4 else None
                x = item(r[0], r[1], old, r[3] or d0[0], r[2] or d0[1])
                if x: out[(x["name"].lower(), x["price"])] = x
        except Exception as e:
            print("   PDF klaida:", u, e)
    return list(out.values())


def crawl_biedronka(ctx, shard=None):
    import biedronka
    out = []
    for x in biedronka.crawl(ctx, img_dir=os.path.join(ROOT, "pl_img", "b"), shard=shard):
        it = {"name": x["name"], "price": x["price"], "old": x.get("old"), "from": x["frm"], "until": x["until"], "deal": x["deal"] or "",
              "img": x.get("img", ""), "link": x.get("page", "")}
        if it["price"] is None and not it["deal"]: continue
        words = re.findall(r"[A-ZĄĆĘŁŃÓŚŹŻa-ząćęłńóśźż]{3,}", it["name"])
        if not words or (len(words) < 2 and not pl_lt.word_gloss(it["name"])): continue   # OCR nuotrupos („JLLLI“, „WĘDCIN“)
        if re.match(r"(KAŻD|TYLKO|Z KART|PRZY|CENA|ZA |NA |LIMIT|RABAT|DRUGI|GRATIS)", it["name"], re.I): continue
        it["deal"] = it["deal"].split(", ")[0]
        out.append(it)
    return out


def eur_rate():
    try:
        x = urllib.request.urlopen("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml", timeout=30).read().decode()
        return float(re.search(r"currency='PLN' rate='([\d.]+)'", x).group(1))
    except Exception as e:
        print("ECB kursas nepavyko:", e); return None




FOODC = {"vaisiai", "mesa", "zuvis", "pienas", "duona", "kulinarija", "konditerija", "saldyta", "saldumynai", "uzkandziai", "bakaleja", "konservai", "kava", "gerimai", "alkoholis"}


def classify_pl(name, lt, store="", vocab=None):
    return pl_cat.classify(name, vocab, categories.classify(lt.split(" · ")[0]) if lt else None, store)


def scrape(only, shard=None):
    results, status = {}, {}
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(locale="pl-PL", user_agent=UA, viewport={"width": 1280, "height": 1000})
        for store in STORES:
            if only and store not in only: continue
            t0 = time.time(); print("==", store)
            try: res = crawl_lidl(ctx) if store == "Lidl PL" else crawl_biedronka(ctx, shard) if store == "Biedronka" else crawl_tiles(ctx, store)
            except Exception as e: print("   klaida:", e); res = []
            if res:
                results[store] = res
                status[store] = {"leaflets": len(res), "found": len(res), "parsed": len(res), "seconds": round(time.time() - t0), "sources": [STORES[store]["info"].split(" iš ")[-1].rstrip(".")]}
            print(f"   {store}: {len(res)} prekių ({time.time() - t0:.0f} s)")
        b.close()
    return results, status


# Lygiagretus rinkimas: kiekvienas darbas įrašo savo parduotuvių dalį (--part), sujungimo darbas (--merge)
# sudeda dalis (Biedronka – kelios dalys, po kelis leidinio puslapius), išverčia ir įrašo prices_pl.json.
def save_part(path, results, status):
    path = __import__("pathlib").Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"results": results, "status": status}, ensure_ascii=False), encoding="utf-8")
    print("dalis įrašyta:", path, {k: len(v) for k, v in results.items()})


def load_parts(folder):
    import pathlib
    results, status = {}, {}
    files = sorted(pathlib.Path(folder).glob("pl-*.json"))
    for f in files:
        x = json.loads(f.read_text(encoding="utf-8"))
        for s, rs in x["results"].items():
            if s not in results: results[s] = rs; status[s] = x["status"].get(s, {}); continue
            # ta pati parduotuvė keliose dalyse (Biedronkos puslapiai): sujungiam kaip vieno rinkimo metu
            seen = {(r["name"], r.get("from"), r.get("until")): r for r in results[s]}
            for r in rs:
                k = (r["name"], r.get("from"), r.get("until")); f0 = seen.get(k)
                if not f0: results[s].append(r); seen[k] = r; continue
                for fld in ("img", "link", "price", "old", "deal"):
                    if not f0.get(fld) and r.get(fld): f0[fld] = r[fld]
            st, s2 = status[s], x["status"].get(s, {})
            st["seconds"] = max(st.get("seconds", 0), s2.get("seconds", 0))
            st["leaflets"] = st["found"] = st["parsed"] = len(results[s])
    print("sujungiama dalių:", len(files), {k: len(v) for k, v in results.items()})
    return results, status


# dviejų raidžių žodžiai, kurie nėra OCR likučiai: prielinksniai, vienetai, sutrumpinimai (ok. 1 kg, np., wg)
OK2 = {"na", "do", "ze", "we", "od", "po", "za", "de", "di", "da", "la", "le", "el", "mr", "dr", "st", "mc", "al", "du", "ml", "kg", "cm", "mm", "cl", "dl", "mg",
       "nr", "śr", "dł", "zł", "tł", "gł", "sł", "ok", "np", "wg", "op", "xl", "xs", "gr", "or", "in", "it", "ex", "up", "by"}
EN2 = {"my", "by", "of", "to", "on", "go", "no", "so", "be", "me", "us", "oh", "hi"}   # su didžiąja – prekių pavadinimų dalis


def clean_ocr(results):
    """Biedronkos OCR šiukšlės: bent vienas žodis turi būti žinomas iš kitų parduotuvių pavadinimų; iškraipyti žodžiai
    taisomi pagal kitų parduotuvių pavadinimus, pavieniai OCR ženklai išmetami. Keičia results["Biedronka"]."""
    voc = {w.lower()[:5] for k, rs in results.items() if "Biedronka" not in k for r in rs for w in re.findall(r"[A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ]{4,}", r["name"])}
    voc |= {w[:5] for w in pl_lt.WORDS if len(w) >= 4} | {"wszys", "produ"}
    n0 = len(results["Biedronka"])
    def known(r):
        ws = [w.lower()[:5] for w in re.findall(r"[A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ]{4,}", r["name"])]
        k = sum(w in voc for w in ws if w not in ("wszys", "produ"))
        return k >= 1 and k >= 0.45 * len(ws)
    def unglue(w):   # OCR suklijuoja prielinksnį: „zkurczaka“, „dlapsa“, „Płyndo“
        m = re.fullmatch(r"(z|ze|w|we|do|dla|na)([a-ząćęłńóśźż]{4,})", w)
        if m and m.group(2)[:5] in voc and w.lower()[:5] not in voc: return m.group(1) + " " + m.group(2)
        w = re.sub(r"^(dla)(psa|psów|kota|kotów|dzieci)$", r"\1 \2", w)
        w = re.sub(r"^(Płyn|płyn)(do)$", r"\1 \2", w)
        return w
    def tidy(n):   # OCR nuolaužos pavadinimo pradžioje/gale („JRONE Lalka…“, „…Mleczna Dolina, ADA“)
        n = " ".join(unglue(w) for w in n.split())
        n = " ".join(w for w in n.split() if not (re.search(r"(.)\1\1", w) and w.lower()[:5] not in voc) and not re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻ]{6,}", w) or w.lower()[:5] in voc)
        t = n.split()
        kn = lambda w: re.sub(r"\W", "", w).lower()[:5] in voc
        mixed = any(re.match(r"[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]{2,}", w) for w in t)
        while len(t) > 2 and mixed and re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻ]{2,}\W?|[a-z]{1,2}", t[0]) and not kn(t[0]): t.pop(0)
        while len(t) > 2 and (re.fullmatch(r"\W*[A-ZĄĆĘŁŃÓŚŹŻ]{1,5}\W*|[a-ząę]{1,2}|\d{1,2}", t[-1]) and not kn(t[-1]) and t[-1].lower() not in ("g", "kg", "ml", "l", "szt")): t.pop()
        return " ".join(t).strip(" ,.;:-")
    # OCR iškraipyti prekių ženklai ir žodžiai: „Nestlć“ -> „Nestlé“ (vienos raidės skirtumas nuo žodžio kitose parduotuvėse)
    clean = collections.Counter(w for k, rs in results.items() if "Biedronka" not in k for r in rs for w in re.findall(r"[^\W\d_]{5,}", r["name"]))
    by_len = collections.defaultdict(list)
    for w, c in clean.items():
        if c >= 2: by_len[len(w)].append(w)
    def fix_word(w):
        # tik tada, kai skiriasi raidė su diakritiku (OCR painioja ó/ö, ć/é, z/ż) – ne linksnių galūnės („głowy“ ≠ „głowa“)
        # taisomi tik žodžiai su (galimai klaidingu) diakritiku: „Pokćmon“ → „Pokémon“, bet „Pokemon“ paliekamas, koks leidinyje
        if len(w) < 5 or w.lower()[:5] in voc or w in clean or not DIA & set(w.lower()): return w
        for L in (len(w), len(w) - 1, len(w) + 1):
            for c in by_len.get(L, []):
                if c[0].lower() == w[0].lower() and _lev1(w.lower(), c.lower()) and _diacritic_diff(w.lower(), c.lower()):
                    return c.upper() if w.isupper() else c[0].upper() + c[1:].lower() if w[0].isupper() else c.lower()   # raidžių dydis – kaip leidinyje
        return w
    def junk(w):   # pavieniai OCR ženklai: „kC“, „Ji“, „ai“, „SĘ“, „R'“ (ne vienetai, sutrumpinimai ir prielinksniai)
        x = w.strip(",.;:")
        if x.lower() in OK2: return False
        if re.fullmatch(r"[a-ząćęłńóśźż]{2}|[a-ząćęłńóśźż][A-ZĄĆĘŁŃÓŚŹŻ]|[A-Za-z]'", x): return True
        if re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]", x): return x.lower() not in EN2   # „My Little Pony“, „No Name“
        return bool(re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻ]{2,3}", x) and re.search(r"[ĄĆĘŁŃÓŚŹŻ]", x) and x.lower()[:5] not in voc)
    def fix(n):
        n = re.sub(r"[^\W\d_]{5,}", lambda m: fix_word(m.group(0)), n)
        n = " ".join(w for w in n.split() if not junk(w))
        return re.sub(r"\s+", " ", n).strip(" ,.;:-")
    for r in results["Biedronka"]: r["name"] = fix(tidy(r["name"]))
    results["Biedronka"] = [r for r in results["Biedronka"] if known(r) and not re.fullmatch(r"WSZYSTKIE( PRODUKTY)?", r["name"], re.I)]
    print(f"   Biedronka po žodyno filtro: {len(results['Biedronka'])} iš {n0}")


def drop_dups(results):
    """Dublikatai (tas pats leidinys keliuose puslapiuose ar keliuose leidiniuose): ta pati prekė, kaina ir pradžia – lieka viena;
    jei vienoje kopijoje nėra pabaigos datos, o kitoje yra – paliekama su data. Keičia results."""
    for k in list(results):
        seen = {}
        for r in results[k]:
            key = (re.sub(r"\W+", " ", r["name"].lower()).strip(), r["price"], r.get("from") or "")
            f0 = seen.get(key)
            if not f0: seen[key] = r; continue
            if not f0.get("until") and r.get("until"): r["deal"] = r.get("deal") or f0.get("deal"); seen[key] = r
            elif f0.get("until") == r.get("until") or not r.get("until"): f0["deal"] = f0.get("deal") or r.get("deal")
            else: seen[key + (r.get("until"),)] = r
        n1 = len(results[k]); results[k] = join_periods(list(seen.values()))
        if n1 - len(results[k]): print(f"   {k}: pašalinta dublikatų {n1 - len(results[k])}")


def join_periods(rs):
    """Ta pati prekė ta pačia kaina persidengiančiuose ar iš eilės einančiuose leidiniuose (savaitės ir „nuo pirmadienio“) – viena, su visu
    galiojimo laikotarpiu. Skirtingos nuolaidos („2+1 gratis“ ir „−50 %“) lieka atskirai; „−44 %“ ir „antra prekė −44 %“ – ta pati, tikslesnė."""
    nxt = lambda d: (datetime.date.fromisoformat(d) + datetime.timedelta(days=1)).isoformat() if d else "9999"
    out, by = [], {}
    for r in sorted(rs, key=lambda r: r.get("from") or ""):
        key = (re.sub(r"\W+", " ", r["name"].lower()).strip(), r["price"])
        for a in by.get(key, []):
            da, db = a.get("deal") or "", r.get("deal") or ""
            if da and db and da not in db and db not in da: continue
            if (r.get("from") or "") > nxt(a.get("until")): continue            # tarp jų – tarpas
            ends = [x["until"] for x in (a, r) if x.get("until")]
            open_ = any(not x.get("until") and (x.get("from") or "") > max(ends, default="9999") for x in (a, r))
            a.update({**{f: r[f] for f in ("img", "link") if r.get(f)}, "deal": max(da, db, key=len), "old": a.get("old") or r.get("old"), "until": "" if open_ else max(ends, default="")})
            break
        else:
            r = dict(r); by.setdefault(key, []).append(r); out.append(r)
    return out


def sane(results):
    """Nuskaitymo klaidos, kurios klaidintų ieškant pigiausios prekės. Keičia results.
    1) dingęs kablelis maisto kainoje („Ciasto makowe 550 g“ – 211 zł, „Maliny mrożone 500 g“ – 131 zł): tokia eilutė išmetama;
    2) sena kaina neatitinka nurodytos nuolaidos: jei nuolaida dvigubai didesnė – ji antrai prekei, kitaip sena kaina klaidinga ir nerodoma."""
    n = 0
    for k, rs in results.items():
        keep = []
        for r in rs:
            p, o, name = r.get("price"), r.get("old"), r["name"].lower()
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|g|ml|l)\b", name) or re.search(r",\s*(\d{3})()$", name)
            q = float(m.group(1).replace(",", ".")) / (1 if m.group(2) in ("kg", "l") else 1000) if m else 0
            if "Biedronka" in k and p and p >= 60 and float(p).is_integer() and 0 < q <= 1.5 and p / q > 150 and pl_cat.classify(r["name"]) in pl_cat.FOOD - {"alkoholis", "kava"}:
                n += 1; print("   neįmanoma kaina:", r["name"], p); continue
            d = re.fullmatch(r"−(\d+) %", (r.get("deal") or "").strip())
            if d and p and o and o > p:
                real, x = round((1 - p / o) * 100), int(d.group(1))
                if abs(real - x) > 6:
                    if abs(real * 2 - x) <= 3: r["deal"] = f"antra prekė −{x} %"
                    else: r["old"] = None
            keep.append(r)
        results[k] = keep
    if n: print(f"   išmesta neįmanomų kainų: {n}")


def finalize(results, status, only=None):
    try: old = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception: old = {"stores": [], "items": [], "status": {}}
    # seni duomenys parduotuvių, kurios nerinktos ar nepavyko
    for i in old.get("items", []):
        s = old["stores"][i[0]]
        if s in results or s not in STORES: continue
        if i[4] and i[4] < TODAY.isoformat(): continue
        results.setdefault("_old_" + s, []).append({"name": i[1], "price": i[2], "old": i[6], "from": i[5], "until": i[4], "deal": i[8], "lt": i[9] if len(i) > 9 else "",
                                                     "img": i[11] if len(i) > 11 else "", "link": i[12] if len(i) > 12 else ""})
        status[s] = old.get("status", {}).get(s, {})
    if results.get("Biedronka"): clean_ocr(results)
    sane(results)
    drop_dups(results)
    for k in list(results):   # įspėjimai apie alkoholį, šūkiai ir pan.
        results[k] = [r for r in results[k] if not pl_cat.JUNK.search(r["name"])]
    names = [r["name"] for rs in results.values() for r in rs]
    vocab = pl_cat.Vocab(names, pl_lt.WORDS)
    tr = pl_lt.translate_all(names, vocab=vocab)
    stores = [s for s in STORES if s in results or "_old_" + s in results]
    cat_ids = [c[0] for c in categories.META]
    items = []
    for key, rs in results.items():
        s = key.replace("_old_", "")
        for r in rs:
            lt = tr.get(r["name"]) or ""
            c = classify_pl(r["name"], lt, s, vocab)
            items.append([stores.index(s), r["name"], r["price"], "l", r["until"] or "", r["from"] or "", r["old"], cat_ids.index(c), r.get("deal") or "", lt, pl_lt.word_gloss(r["name"]), r.get("img") or "", r.get("link") or ""])
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    for s in STORES:
        if s in status: status[s]["info"] = STORES[s]["info"]
        else: status[s] = {"info": STORES[s]["info"], "leaflets": 0}
        if s in results and results[s]: status[s]["t"] = now_iso   # šįkart surinkta (seniems duomenims lieka ankstesnis laikas)
    rate = eur_rate() or old.get("rate") or 4.25
    out = {"v": 11, "country": "PL", "currency": "PLN", "rate": rate, "imgbase": "https://raw.githubusercontent.com/g0odnight/kainos/img/", "run": {"url": os.environ.get("RUN_URL", "")},
           "cats": [{"id": c[0], "name": c[1], "icon": c[2]} for c in categories.META],
           "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(), "stores": stores, "status": status, "items": items}
    try:
        import history; history.apply(out, "pl")
    except Exception as e: print("   istorija:", e)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("PL iš viso:", len(items), {s: sum(1 for i in items if stores[i[0]] == s) for s in stores}, "kursas", rate)




def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--store")
    ap.add_argument("--part", help="tik surinkti ir įrašyti dalį (lygiagrečiam rinkimui)")
    ap.add_argument("--merge", help="aplankas su dalimis pl-*.json -> prices_pl.json")
    ap.add_argument("--shard", help="Biedronka: kuri dalis iš kelių, pvz. 0/3")
    a = ap.parse_args()
    only = [s.strip() for s in a.store.split(",")] if a.store else None
    if only and any(x.upper() == "PL" for x in only): only = None
    if a.merge:
        results, status = load_parts(a.merge)
        finalize(results, status)
        return
    shard = tuple(int(v) for v in a.shard.split("/")) if a.shard else None
    results, status = scrape(only, shard)
    if a.part:
        save_part(a.part, results, status)
        return
    finalize(results, status)


if __name__ == "__main__":
    main()
