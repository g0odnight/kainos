"""Savaitės meniu sudarymui: savaitės datos, šventės ir šiuo metu akcijose esantys maisto produktai (iš prices.json).
Paleidimas: python3 scraper/menu_ctx.py [pradžios data YYYY-MM-DD]  (numatyta – artimiausias šeštadienis, šiandien įskaitant)"""
import datetime, json, re, sys
from pathlib import Path
from menu_check import NO   # draudžiami produktai (kiauliena, žuvis, grikiai)

ROOT = Path(__file__).resolve().parent.parent
CATS = [("mesa", 45), ("pienas", 45), ("vaisiai", 45), ("bakaleja", 30), ("duona", 15),
        ("saldyta", 15), ("konservai", 20), ("kulinarija", 10)]
SKIP = re.compile(r"šokolad|saldain|sausain|traškuč|ledai|ledų|desert|tort|pyrag|alus|vynas|degtin|sirup|limonad|"
                  r"kalėdin|dovan|rinkin|kūdik|šunų|kačių|pašar|ėdal|picos|trašk|užkand|trapuč|riešut|skonio|\bsk\.|maggi|semper|rūdolfs|\d+ mėn|želė|tyrel|tyrė|"
                  r"kečup|majonez|plombyr|slaim|tūb\.|priesk|pipirai|malta (kalendra|paprika|aitri)|kuminas|muskat|vanil|kepimo milt|želatin", re.I)
# sveikesni, meniu tinkami produktai rodomi pirmiausia; perdirbta mėsa – tik keletas
GOOD = re.compile(r"fil[eė]|krūtinėl|šlaunel|blauzdel|kalakut|viščiuk|vištien|broiler|jautien|veršien|kiaulienos (nugarin|sprandin|kumpi|išpjov|mentė)|"
                  r"malt|smulkint|lašiš|menk|silk|skumbr|tun|krevet|upėtak|dorad|ešer|lydek|kiaušin|varšk|jogurt|kefyr|pienas|sūr|mocarel|"
                  r"grikiai|ryžiai|avižin|kruop|makaron|bulv|morkos|brokol|kopūst|žiedin|paprik|pomidor|agurk|cukinij|špinat|salot|svogūn|"
                  r"obuol|bananai|mandarin|apelsin|kriauš|uogos|šilauog|avokad|citrin|pupel|lęšiai|avinžirn|duona|lavaš|tortilij|aliej", re.I)
PROC = re.compile(r"vytint|rūkyt|dešr|sardel|servelat|skiland|paštet|lašin|kumpis griež|kepta nugarinė", re.I)
WD = ["Pirmadienis", "Antradienis", "Trečiadienis", "Ketvirtadienis", "Penktadienis", "Šeštadienis", "Sekmadienis"]


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mo = (h + l - 7 * m + 114) // 31; da = (h + l - 7 * m + 114) % 31 + 1
    return datetime.date(y, mo, da)


def holidays(y):
    e = easter(y)
    fixed = {(1, 1): "Naujieji metai", (2, 16): "Vasario 16-oji", (3, 11): "Kovo 11-oji", (5, 1): "Darbo diena",
             (6, 24): "Joninės", (7, 6): "Valstybės diena", (8, 15): "Žolinė", (11, 1): "Visų šventųjų diena",
             (11, 2): "Vėlinės", (12, 24): "Kūčios", (12, 25): "Kalėdos", (12, 26): "Kalėdos (2 d.)", (12, 31): "Naujųjų metų išvakarės"}
    out = {datetime.date(y, m, d): n for (m, d), n in fixed.items()}
    out[e] = "Velykos"; out[e + datetime.timedelta(days=1)] = "Velykų pirmadienis"
    return out


def unit(name, price):
    from menu_check import unit2
    u = unit2(name, price)
    if u and u[1] != "w": return f"{u[0]:.2f} €/{u[1]}"
    t = name.lower().replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:x\s*(\d+(?:\.\d+)?)\s*)?(kg|g|ml|l)\b", t)
    if not m or price is None: return ""
    q = float(m.group(1)) * (float(m.group(2)) if m.group(2) else 1)
    if not q: return ""
    u = m.group(3); v = price / q * (1000 if u in ("g", "ml") else 1)
    return f"{v:.2f} €/{'kg' if u in ('g', 'kg') else 'l'}"


def main():
    today = datetime.date.today()
    if len(sys.argv) > 1: start = datetime.date.fromisoformat(sys.argv[1])
    else: start = today + datetime.timedelta(days=(5 - today.weekday()) % 7)
    end = start + datetime.timedelta(days=6)
    j = json.load(open(ROOT / "prices.json", encoding="utf-8"))
    ids = [c["id"] for c in j["cats"]]
    print(f"Meniu savaitė: {start} ({WD[start.weekday()]}) – {end} ({WD[end.weekday()]}). Kainos atnaujintos {j['updated'][:16]}.")
    hol = {**holidays(start.year), **holidays(end.year)}
    hs = [f"{d} {n}" for d, n in sorted(hol.items()) if start <= d <= end]
    print("Šventės šią savaitę:", ", ".join(hs) if hs else "nėra")
    s0 = start.isoformat()
    rows = []
    for it in j["items"]:
        store, name, price, until, frm, old, cat, deal = j["stores"][it[0]], it[1], it[2], it[4], it[5], it[6], ids[it[7]], it[8]
        if until and until < s0: continue               # baigsis iki apsipirkimo dienos
        if frm and frm > (start + datetime.timedelta(days=1)).isoformat(): continue
        if SKIP.search(name) or NO.search(name): continue
        off = round((1 - price / old) * 100) if price and old and old > price else 0
        if price is None:
            m = re.search(r"−(\d+) % grupei", deal or ""); off = int(m.group(1)) if m else 0
        rows.append(dict(s=store, n=name, p=price, u=unit(name, price), until=until, off=off, c=cat, d=deal or ""))
    print("\nFormatas: parduotuvė | prekė | kaina | kaina už kg/l | nuolaida | galioja iki | pastaba")
    for cat, lim in CATS:
        rs = [r for r in rows if r["c"] == cat]
        pr = [r for r in rs if r["p"] is not None]
        good = [r for r in pr if GOOD.search(r["n"]) and not PROC.search(r["n"])]
        top = sorted(good, key=lambda r: (-r["off"], r["p"]))[:lim] + sorted([r for r in pr if r not in good], key=lambda r: (-r["off"], r["p"]))[:5]
        # ir pigiausi pagal kg/l, net jei be nuolaidos (pvz. Lidl pastovios kainos)
        cheap = sorted([r for r in good if r["u"] and r not in top], key=lambda r: float(r["u"].split()[0]))[:10]
        grp = [r for r in rs if r["p"] is None][:8]
        name = next(c["name"] for c in j["cats"] if c["id"] == cat)
        print(f"\n## {name} ({len(rs)} akcijų)")
        for r in top + cheap:
            print(f"{r['s']} | {r['n']} | {r['p']:.2f} € | {r['u']} | {('-' + str(r['off']) + '%') if r['off'] else ''} | {r['until'] or '?'} | {r['d']}")
        for r in grp:
            print(f"{r['s']} | {r['n']} | grupei | | -{r['off']}% | {r['until'] or '?'} | {r['d']}")


if __name__ == "__main__":
    main()
