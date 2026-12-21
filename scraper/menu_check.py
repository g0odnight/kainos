"""Tikrina menu.json: formatą, dienos kalorijas ir baltymus, ir ar kiekviena „shop“ prekė randama akcijose
(tas pats atrinkimas kaip programėlės pirkinių sąraše – žr. shopMatch index.html). Paleidimas: python3 scraper/menu_check.py"""
import datetime, json, math, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Eg0 meniu NEDEDAMA: kiauliena, žuvis ir jūros gėrybės, grikiai (taip pat ir menu_ctx.py jų nerodo)
NO = re.compile(r"kiaul|šonin|lašin|kumpi|dešr|sardel|servelat|skiland|žuv|menk|ešer|lašiš|silk|tuno|tunų|tunas|krevet|jūros|jūrų|"
                r"kalmar|midij|austr|lydek|upėtak|skumbr|šprot|karp|ikr|surimi|grik", re.I)
END = "iais|iams|iai|iu|ius|ais|ams|ai|as|is|ys|us|es|os|ems|ui|e|a|o|u|i|y"
PLT = "iuose|uose|iais|iams|ais|ams|omis|emis|oms|ems|iai|ai|ius|us|iu|u|os|es|ys|as|ose|ese|is"


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not ("\u0300" <= c <= "\u036f"))
    return re.sub(r"['’`´]", "", s).replace(",", ".")


# kaip programėlėje (index.html INFL, AMB, SYN, term2): linksniai, sutrumpinimai („višt.“), sinonimai
INFL = ("iuose|iomis|uose|iams|iais|imis|omis|emis|umis|ioms|iose|iems|ams|ais|iai|iui|ius|ims|ies|ios|oje|oms|ose|eje|ems|ese|"
        "yje|yse|aus|umi|uje|ums|imi|as|ai|ui|us|is|io|iu|ys|os|es|ei|am|ia|ie|o|a|u|e|i|y")
AMB = {"saus", "sald", "kons", "salt", "virt", "make", "mine", "kald"}
SYN = [(r"^led(ai|u|ams|us|ais)?$", r"(^|[^a-z])(plomb|eskimo|sorbet|gelat|ledin(iai|is) desert)"),
       (r"^vistien", r"(^|[^a-z])(visciuk|broiler)"), (r"^visciuk", r"(^|[^a-z])(vistien|broiler)"),
       (r"^(malt(a|os|ai|oji|osios)?|fars(as|o|ai|u)?|smulkint(a|os|ai|as|i)?)$", r"(^|[^a-z])(malt|smulkint|fars)"),
       (r"^mes(a|os|ai|oje)$", r"(^|[^a-z])(kiaulien|jautien|vistien|kalakutien|avien|erien|triusien|antien|zasien|versien|fars|visciuk|broiler|kiaul\.|jaut\.|vist\.|kalak\.)"),
       (r"^sauskeln", r"(^|[^a-z])(sausk\.|sauskel)"), (r"^(cipsai|cipsu|cips)$", r"(^|[^a-z])(traskuc|chips)"),
       (r"^traskuc", r"(^|[^a-z])(cips|chips)"), (r"^vand(uo|ens|eni|eniu)$", r"(^|[^a-z])vanden"),
       (r"^sult(ys|ims|is)$", r"(^|[^a-z])sulc(iu|ia)"), (r"^dezodorant", r"(^|[^a-z])(dez\.|dezodor)")]


class _Or:
    def __init__(self, *rx): self.rx = rx
    def search(self, s): return next((m for m in (r.search(s) for r in self.rx) if m), None)


def term(w):
    m = len(w) >= 4 and re.match(r"^([a-z0-9]{3,}?)(" + END + r")$", w)
    ab = [w[:k] for k in range(4, len(w))] if len(w) >= 5 and re.fullmatch(r"[a-z]+", w) else []
    ab = [x for x in ab if x not in AMB]
    abr = ("|(?:" + "|".join(map(re.escape, ab)) + r")\.") if ab else ""
    if not m: r = re.compile(r"(^|[^a-z0-9])(" + re.escape(w) + abr + ")")
    else:
        tail = "(?:" + PLT + ")" if re.match(r"^(iai|ai|ys)$", m.group(2)) else "(?:" + INFL + ")"
        r = re.compile(r"(^|[^a-z0-9])(" + re.escape(m.group(1)) + tail + r"(?![a-z])|" + re.escape(w) + abr + ")")
    sy = next((re.compile(b) for a, b in SYN if re.match(a, w)), None)
    return _Or(r, sy) if sy else r


CNT = re.compile(r"(\d+)\s*(?:x\s*(\d+)\s*)?(vnt|rit|ritin\w*|skalb\w*|tab|tabl\w*|kaps\w*)\.?(?![a-z])")


def unit2(n, p):
    """Kaip programėlėje (index.html unit): (kaina už kg/l arba už vienetą, tipas) – „w“ (kg/l) arba „vnt.“/„rit.“/„skalb.“."""
    if p is None: return None
    t = norm(n)
    per = re.search(r"skalb|sauskel|vystykl|\d\s*[-–]\s*\d+(?:\.\d+)?\s*kg", t)
    m = None if per else re.search(r"(\d+(?:\.\d+)?)\s*(?:x\s*(\d+(?:\.\d+)?)\s*)?(kg|g|ml|l)\b", t)
    if m:
        q = float(m.group(1)) * (float(m.group(2)) if m.group(2) else 1)
        return (p / q * (1000 if m.group(3) in ("g", "ml") else 1), "w") if q else None
    c = CNT.search(t)
    if not c: return None
    q = int(c.group(1)) * (int(c.group(2)) if c.group(2) else 1)
    if not 2 <= q <= 1000: return None
    return p / q, "rit." if c.group(3).startswith("rit") else "skalb." if c.group(3).startswith("skalb") else "vnt."


def unit(n, p):
    u = unit2(n, p)
    return u[0] if u else None


def rows():
    j = json.load(open(ROOT / "prices.json", encoding="utf-8"))
    today = datetime.date.today().isoformat(); out = []
    for a in j["items"]:
        if (a[3] or "l") != "l" or (a[4] and a[4] < today) or a[2] is None: continue
        out.append(dict(s=j["stores"][a[0]], name=a[1], price=a[2], c=a[7], old=a[6], deal=a[8] or "",
                        n=norm(a[1] + " " + j["stores"][a[0]]), u=unit(a[1], a[2]), uf=(unit2(a[1], a[2]) or (0, ""))[1]))
    return out


def shop_match(q, R):
    ws0 = norm(q).split()
    t = [term(w) for w in ws0]
    if not t: return None
    c = [r for r in R if all(x.search(r["n"]) for x in t)]
    if not c: return None
    ws = [re.compile(r"(^|[^a-z0-9.])" + re.escape(w) + r"(?![a-z0-9])") for w in ws0]
    hd = lambda r: " ".join(norm(r["name"]).split()[:6])
    def tier(r):
        h = hd(r)
        if all(x.search(h) for x in ws): return 0
        return 1 if t[0].search(" ".join(h.split()[:5])) else 2
    best = min(tier(r) for r in c); c = [r for r in c if tier(r) == best]
    cc = {}
    for r in c: cc[r["c"]] = cc.get(r["c"], 0) + 1
    dom = max(cc, key=cc.get); c = [r for r in c if r["c"] == dom]
    wu = [r for r in c if r["u"]]; allu = bool(wu) and len(wu) >= 0.6 * len(c)
    if allu:   # lyginama tik to paties tipo kiekiai (kg/l kartu, vienetai atskirai)
        fc = {}
        for r in wu: fc[r["uf"]] = fc.get(r["uf"], 0) + 1
        F = max(fc, key=fc.get); c = [r for r in wu if r["uf"] == F]
    val = (lambda r: r["u"]) if allu else (lambda r: r["price"])
    by = {}
    for r in c:
        if r["s"] not in by or val(r) < val(by[r["s"]]): by[r["s"]] = r
    vs = sorted(val(r) for r in by.values())
    if len(vs) >= 3:
        md = vs[len(vs) // 2]; by = {k: r for k, r in by.items() if val(r) <= md * 3}
    return by, best


RECIPE = ("t", "name", "kcal", "p", "ing", "how", "buy")
TYPES = ("Pusryčiai", "Pietūs", "Vakarienė", "Užkandis")
ALT_MIN = {"Pusryčiai": 3, "Pietūs": 2, "Vakarienė": 4, "Užkandis": 2}


def resolve(m):
    """Dienų patiekalai su išspręstais likučiais (kaip programėlėje be pakeitimų)."""
    out = []
    for di, d in enumerate(m.get("days", [])):
        day = []
        for x in d.get("meals", []):
            if x.get("left"):
                pd = out[di - 1] if di else []
                dn = next((y for y in pd if y.get("t") == "Vakarienė"), None)
                if dn and dn.get("batch"):
                    x = {"t": x["t"], "name": dn["name"] + " – likutis", "kcal": dn.get("kcal", 0), "p": dn.get("p", 0), "buy": [], "_lo": 1}
                else:
                    x = {"t": x["t"], "name": "?", "kcal": 0, "p": 0, "buy": [], "_bad": 1}
            day.append(x)
        out.append(day)
    return out


def agg(meals):
    o = {}
    for x in meals:
        if x.get("fixed"): continue
        for b in x.get("buy", []):
            k = norm(b["q"]); e = o.setdefault(k, {"q": b["q"], "n": 0.0})
            e["n"] += float(b.get("n") or 0)
    for e in o.values(): e["n"] = max(1, math.ceil(round(e["n"] - 0.05, 2)))
    return list(o.values())


def main():
    m = json.load(open(ROOT / "menu.json", encoding="utf-8"))
    err, warn = [], []
    v2 = m.get("v", 1) >= 2
    for k in ("week", "to", "title", "days", "created") + (("alt",) if v2 else ("shop",)):
        if k not in m: err.append(f"trūksta „{k}“")
    w0 = datetime.date.fromisoformat(m["week"])
    if len(m.get("days", [])) != 7: warn.append(f"dienų {len(m.get('days', []))}, turėtų būti 7")
    tk, tp = m.get("target", {}).get("kcal", 2000), m.get("target", {}).get("p", 130)
    print(f"{m.get('title')}  ({m['week']} – {m.get('to')})")
    days = resolve(m) if v2 else [d.get("meals", []) for d in m.get("days", [])]
    for i, d in enumerate(m.get("days", [])):
        if d.get("date") != (w0 + datetime.timedelta(days=i)).isoformat(): err.append(f"{d.get('date')}: neteisinga data (turi būti {(w0 + datetime.timedelta(days=i)).isoformat()})")
        ms = days[i]
        kcal = sum(x.get("kcal") or 0 for x in ms); p = sum(x.get("p") or 0 for x in ms)
        fest = any(x.get("fixed") or re.search(r"šventin", x.get("name", ""), re.I) for x in ms)
        flag = "" if fest else ("  ← mažai/daug kcal" if abs(kcal - tk) > 250 else "") + ("  ← mažai baltymų" if p < tp - 10 else "")
        print(f"  {d.get('date')} {d.get('name', ''):<14} {kcal:>5} kcal {p:>4} g baltymų{flag}")
        for x, raw in zip(ms, d.get("meals", [])):
            if x.get("_bad"): err.append(f"{d.get('date')} pietūs „left“, bet vakar nebuvo vakarienės su \"batch\": true")
            if raw.get("left") or raw.get("fixed"): continue
            for k in (RECIPE if v2 else RECIPE[:-1]):
                if k not in raw: err.append(f"{d.get('date')} {raw.get('name', '?')}: trūksta „{k}“")
            if raw.get("t") not in TYPES: err.append(f"{d.get('date')} {raw.get('name', '?')}: „t“ turi būti vienas iš {TYPES}")
        if flag: warn.append(f"{d.get('date')}: {kcal} kcal, {p} g baltymų (tikslas ~{tk} kcal, ≥{tp} g)")
    alt = m.get("alt", []) if v2 else []
    if v2:
        cnt = {t: sum(1 for a in alt if a.get("t") == t) for t in TYPES}
        print("\nAlternatyvūs receptai:", ", ".join(f"{t} {c}" for t, c in cnt.items()))
        for t, n in ALT_MIN.items():
            if cnt.get(t, 0) < n: warn.append(f"alternatyvų „{t}“ tik {cnt.get(t, 0)} (reikia bent {n})")
        week_names = {x.get("name") for d in m.get("days", []) for x in d.get("meals", [])}
        for a in alt:
            for k in RECIPE:
                if k not in a: err.append(f"alternatyva {a.get('name', '?')}: trūksta „{k}“")
            if a.get("t") not in TYPES: err.append(f"alternatyva {a.get('name', '?')}: „t“ turi būti vienas iš {TYPES}")
            if a.get("t") == "Vakarienė" and not a.get("batch"): warn.append(f"alternatyva „{a.get('name')}“ – vakarienė be \"batch\" (kitą dieną pietūs be likučio)")
            if a.get("name") in week_names: warn.append(f"alternatyva „{a.get('name')}“ jau yra meniu")
            print(f"  {a.get('t', '?'):<10} {a.get('kcal', 0):>4} kcal {a.get('p', 0):>3} g  {a.get('name')}")
    allm = [x for d in m.get("days", []) for x in d.get("meals", [])] + alt
    for x in allm:
        f = NO.search((x.get("name") or "") + " " + (x.get("ing") or ""))
        if f: err.append(f"„{x.get('name')}“: draudžiamas produktas („{f.group(0)}“) – be kiaulienos, žuvies ir grikių")
    shop = agg([x for d in days for x in d]) if v2 else m.get("shop", [])
    qs = {norm(b["q"]): b["q"] for x in allm for b in x.get("buy", [])} if v2 else {}
    for it in shop + [{"q": e} for e in m.get("extra", [])] + [{"q": q} for q in qs.values()]:
        f = NO.search(it.get("q") or "")
        if f: err.append(f"pirkinys „{it.get('q')}“: draudžiamas produktas („{f.group(0)}“)")
    R = rows(); print("\nPirkinių sąrašas savaitei (pigiausia parduotuvėse):")
    stores = {}
    for it in shop:
        q, n = it.get("q", ""), it.get("n", 1)
        res = shop_match(q, R)
        if not res: err.append(f"„{q}“ – akcijose nerasta (pakeisk žodžius arba perkelk į „extra“)"); print(f"  ✗ {q}: NERASTA"); continue
        by, tier = res
        bad = [r["name"] for r in by.values() if NO.search(r["name"])]
        if bad: warn.append(f"„{q}“ randa ir draudžiamų prekių: {bad[0]} – patikslink žodžius")
        b = sorted(by.values(), key=lambda r: r["price"])
        top = ", ".join(f"{r['s']} {r['price']:.2f} € ({r['name'][:45]})" for r in b[:3])
        print(f"  {'✓' if tier == 0 else '~'} {n}× {q}: {top}")
        if tier: warn.append(f"„{q}“ – tikslaus atitikmens pavadinimo pradžioje nėra (tier {tier}); patikrink ar tinka: {b[0]['name']}")
        for s, r in by.items(): stores.setdefault(s, [0, 0]); stores[s][0] += 1; stores[s][1] += r["price"] * n
    N = len(shop)
    if stores:
        print("\nParduotuvės (rasta / suma):", ", ".join(f"{s} {v[0]}/{N} {v[1]:.2f} €" for s, v in sorted(stores.items(), key=lambda x: (-x[1][0], x[1][1]))))
    extra_q = [q for k, q in qs.items() if k not in {norm(x["q"]) for x in shop}]
    if extra_q:
        print("\nTik alternatyvų pirkiniai:")
        for q in extra_q:
            res = shop_match(q, R)
            if not res: err.append(f"„{q}“ (alternatyvoje) – akcijose nerasta"); print(f"  ✗ {q}: NERASTA"); continue
            b = sorted(res[0].values(), key=lambda r: r["price"])
            print(f"  {'✓' if res[1] == 0 else '~'} {q}: " + ", ".join(f"{r['s']} {r['price']:.2f} € ({r['name'][:45]})" for r in b[:3]))
            if res[1]: warn.append(f"„{q}“ – tikslaus atitikmens nėra (tier {res[1]}); patikrink: {b[0]['name']}")
    for w in warn: print("ĮSPĖJIMAS:", w)
    for e in err: print("KLAIDA:", e)
    if err: sys.exit(1)
    print("\nGerai." if not warn else "\nKlaidų nėra (peržiūrėk įspėjimus).")


if __name__ == "__main__":
    main()
