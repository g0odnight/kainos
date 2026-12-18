"""Tikrina menu.json: formatą, dienos kalorijas ir baltymus, ir ar kiekviena „shop“ prekė randama akcijose
(tas pats atrinkimas kaip programėlės pirkinių sąraše – žr. shopMatch index.html). Paleidimas: python3 scraper/menu_check.py"""
import datetime, json, re, sys, unicodedata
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


def term(w):
    m = len(w) >= 4 and re.match(r"^([a-z0-9]{3,}?)(" + END + r")$", w)
    if not m: return re.compile(r"(^|[^a-z0-9])" + re.escape(w))
    tail = "(?:" + PLT + ")" if re.match(r"^(iai|ai|ys)$", m.group(2)) else "[a-z]{1,4}"
    return re.compile(r"(^|[^a-z0-9])(" + re.escape(m.group(1)) + tail + r"(?![a-z])|" + re.escape(w) + ")")


def unit(n, p):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:x\s*(\d+(?:\.\d+)?)\s*)?(kg|g|ml|l)\b", norm(n))
    if not m or p is None: return None
    q = float(m.group(1)) * (float(m.group(2)) if m.group(2) else 1)
    if not q: return None
    return p / q * (1000 if m.group(3) in ("g", "ml") else 1)


def rows():
    j = json.load(open(ROOT / "prices.json", encoding="utf-8"))
    today = datetime.date.today().isoformat(); out = []
    for a in j["items"]:
        if (a[3] or "l") != "l" or (a[4] and a[4] < today) or a[2] is None: continue
        out.append(dict(s=j["stores"][a[0]], name=a[1], price=a[2], c=a[7], old=a[6], deal=a[8] or "",
                        n=norm(a[1] + " " + j["stores"][a[0]]), u=unit(a[1], a[2])))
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
    if allu: c = wu
    val = (lambda r: r["u"]) if allu else (lambda r: r["price"])
    by = {}
    for r in c:
        if r["s"] not in by or val(r) < val(by[r["s"]]): by[r["s"]] = r
    vs = sorted(val(r) for r in by.values())
    if len(vs) >= 3:
        md = vs[len(vs) // 2]; by = {k: r for k, r in by.items() if val(r) <= md * 3}
    return by, best


def main():
    m = json.load(open(ROOT / "menu.json", encoding="utf-8"))
    err, warn = [], []
    for k in ("week", "to", "title", "days", "shop", "created"):
        if k not in m: err.append(f"trūksta „{k}“")
    w0 = datetime.date.fromisoformat(m["week"])
    if len(m.get("days", [])) != 7: warn.append(f"dienų {len(m.get('days', []))}, turėtų būti 7")
    tk, tp = m.get("target", {}).get("kcal", 2000), m.get("target", {}).get("p", 130)
    print(f"{m.get('title')}  ({m['week']} – {m.get('to')})")
    for i, d in enumerate(m.get("days", [])):
        if d.get("date") != (w0 + datetime.timedelta(days=i)).isoformat(): err.append(f"{d.get('date')}: neteisinga data (turi būti {(w0 + datetime.timedelta(days=i)).isoformat()})")
        kcal = sum(x.get("kcal") or 0 for x in d.get("meals", [])); p = sum(x.get("p") or 0 for x in d.get("meals", []))
        fest = bool(d.get("note")) and any(re.search(r"šventin", x.get("name", ""), re.I) for x in d.get("meals", []))
        flag = "" if fest else ("  ← mažai/daug kcal" if abs(kcal - tk) > 250 else "") + ("  ← mažai baltymų" if p < tp - 10 else "")
        print(f"  {d.get('date')} {d.get('name', ''):<14} {kcal:>5} kcal {p:>4} g baltymų{flag}")
        for x in d.get("meals", []):
            for k in ("t", "name", "kcal", "p", "ing", "how"):
                if k not in x: err.append(f"{d.get('date')} {x.get('name', '?')}: trūksta „{k}“")
        if flag: warn.append(f"{d.get('date')}: {kcal} kcal, {p} g baltymų (tikslas ~{tk} kcal, ≥{tp} g)")
    for d in m.get("days", []):
        for x in d.get("meals", []):
            f = NO.search((x.get("name") or "") + " " + (x.get("ing") or ""))
            if f: err.append(f"{d.get('date')} „{x.get('name')}“: draudžiamas produktas („{f.group(0)}“) – be kiaulienos, žuvies ir grikių")
    for it in m.get("shop", []) + [{"q": e} for e in m.get("extra", [])]:
        f = NO.search(it.get("q") or "")
        if f: err.append(f"pirkinys „{it.get('q')}“: draudžiamas produktas („{f.group(0)}“)")
    R = rows(); print("\nPirkinių sąrašas (pigiausia parduotuvėse):")
    stores = {}
    for it in m.get("shop", []):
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
    N = len(m.get("shop", []))
    if stores:
        print("\nParduotuvės (rasta / suma):", ", ".join(f"{s} {v[0]}/{N} {v[1]:.2f} €" for s, v in sorted(stores.items(), key=lambda x: (-x[1][0], x[1][1]))))
    for w in warn: print("ĮSPĖJIMAS:", w)
    for e in err: print("KLAIDA:", e)
    if err: sys.exit(1)
    print("\nGerai." if not warn else "\nKlaidų nėra (peržiūrėk įspėjimus).")


if __name__ == "__main__":
    main()
