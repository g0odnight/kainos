"""Home Assistant jutiklio duomenys: ha_lt.json / ha_pl.json (stebimos prekės akcijose ir geriausios maisto akcijos).

watch.json (main šakoje) – stebimi žodžiai {"w": ["lavazza", "coca cola"], "updated": "…"}; jį įrašo programėlė per workflow „ha-cfg“
(telefono raktui užtenka Actions teisės).

  python3 scraper/ha.py --save            # CFG (JSON) -> watch.json
  python3 scraper/ha.py LT prices.json    # ha_lt.json

Atitikimas – kaip programėlėje (žodžiai, linksniai, sinonimai: menu_check.term); PL – ir pagal lietuvišką vertimą.
Skaičiuojama tik pati prekė („sviestas“ – ne „Sausainiai su sviestu“: menu_check.misfit)."""
import datetime, json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from menu_check import misfit, mkq, norm, qfix, term  # noqa: E402

ROOT = HERE.parent
CFG = ROOT / "watch.json"


def load_cfg():
    try: c = json.loads(CFG.read_text(encoding="utf-8"))
    except Exception: return {}
    return c if isinstance(c, dict) else {}


def clean_cfg(raw):
    """Programėlės atsiųsti stebimi žodžiai -> patikrinti (iki 60 žodžių, po 60 simbolių)."""
    w = []
    for x in json.loads(raw).get("w") or []:
        x = re.sub(r"\s+", " ", str(x)).strip()[:60]
        if x and x not in w: w.append(x)
    return {"w": w[:60]}


def rows(path):
    try: j = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception: return [], {}
    from zoneinfo import ZoneInfo
    today = datetime.datetime.now(ZoneInfo("Europe/Vilnius")).date().isoformat()
    ids = [c["id"] for c in j.get("cats", [])]
    out = []
    for a in j.get("items", []):
        if (a[3] or "l") != "l" or (a[4] and a[4] < today): continue
        st = j["stores"][a[0]]
        tr = a[9] if len(a) > 9 and a[9] else ""
        gl = a[10] if len(a) > 10 and a[10] else ""
        n = norm(f"{a[1]} {tr} {gl} {st}")
        out.append({"s": st, "name": a[1], "tr": tr, "c": ids[a[7]] if a[7] < len(ids) else "", "price": a[2], "old": a[6], "until": a[4] or "", "deal": a[8] or "",
                    "n": n + (" " + n.replace("ł", "l") if "ł" in n else "")})
    return out, {"cur": j.get("currency", "EUR"), "rate": j.get("rate")}


def match(rs, word):
    t = [term(x) for x in qfix(norm(word)).split()]
    return [r for r in rs if t and all(x.search(r["n"]) for x in t)] if t else []


def fits(r, word):
    """Tikrai ta prekė, o ne kita, kurioje žodis tik paminėtas (kaip programėlės „Stebimos“)."""
    return misfit(r, mkq(word)) < 20


SUBE = re.compile(r"(^|[^a-z0-9])(su|be)\s+$")


def _pos(rx, s):
    m = rx.search(s)
    return len(re.findall(r"[a-z0-9]+", s[:m.start() + len(m.group(1) or "")])) if m else 99


def _epos(rx, s):
    for m in rx.finditer(s):
        i = m.start() + len(m.group(1))
        if not SUBE.search(s[max(0, i - 4):i]): return len(re.findall(r"[a-z0-9]+", s[:i]))
    return 99


def tier(r, word):
    """Kaip programėlės „Tinkamiausi“ (index.html relTier): 3 – žodis parašyta forma pavadinimo pradžioje,
    2 – kita forma pačioje pradžioje, 1 – tik paminėtas („Bandelė su sūriu“). Pranešimuose – tik rikiavimui (kas tinka – fits)."""
    ws = norm(word).split()
    segs = [r["name"]] + (r["tr"].split(" · ") if r["tr"] else [])
    full, heads = [norm(x) for x in segs], [norm(x.split(",")[0]) for x in segs]
    lim, sc = 1 + len(ws), 0
    for w in ws:
        t, ex = term(w), re.compile(r"(^|[^a-z0-9])" + re.escape(w) + r"(?![a-z0-9])")
        p = min(_pos(t, x) for x in full); e = min(_epos(ex, x) for x in heads)
        sc += 3 if e <= 7 else 2 if p <= 1 else 1 if p <= lim + 1 else 0
    sc /= len(ws) or 1
    return 3 if sc >= 2.5 else 2 if sc >= 1.5 else 1


FOODC = {"vaisiai", "mesa", "pienas", "duona", "kulinarija", "konditerija", "saldyta", "saldumynai", "uzkandziai", "bakaleja",
         "konservai", "kava", "gerimai", "zuvis"}


def ha(cc, path):
    """Home Assistant REST jutikliui: kiek stebimų žodžių akcijoje, geriausia kiekvieno kaina, 5 geriausios maisto akcijos
    ir paruoštas sakinys balso pranešimui (lietuviškai)."""
    j = json.loads(Path(path).read_text(encoding="utf-8"))
    rs, meta = rows(path)
    cats = [c["id"] for c in j.get("cats", [])]
    cur = meta["cur"]
    def eurp(p): return round(p / meta["rate"], 2) if cur == "PLN" and meta["rate"] and p is not None else p
    def item(r):
        nm = re.sub(r"\s+", " ", r["tr"] or r["name"]).strip()
        off = round((1 - r["price"] / r["old"]) * 100) if r["price"] and r["old"] and r["old"] > r["price"] else 0
        rd = lambda p: round(p, 2) if p is not None else None
        return {"s": r["s"], "name": nm[:80], "price": rd(r["price"]), "eur": rd(eurp(r["price"])), "old": rd(r["old"]), "off": off, "until": r["until"]}
    watch = []
    for w in load_cfg().get("w") or []:
        m = [(tier(r, w), r) for r in match(rs, w) if r["price"] is not None and fits(r, w)]
        if m:   # geriausia: žodis parašyta forma pavadinimo pradžioje, tada didžiausia nuolaida, tada pigiausia
            off = lambda r: (1 - r["price"] / r["old"]) if r["old"] and r["old"] > r["price"] else 0
            b = min(m, key=lambda x: (-x[0], -off(x[1]), x[1]["price"]))[1]
            watch.append({"w": w, "n": len(m), "best": item(b)})
    # geriausios maisto akcijos: „retai pigiau“ pirma, tada didžiausia nuolaida
    aps, items = j.get("ap") or [], j.get("items", [])
    lowk = {(j["stores"][a[0]], a[1]) for k, a in enumerate(items) if k < len(aps) and aps[k] and aps[k][2]}
    catk = {(j["stores"][a[0]], a[1]): (cats[a[7]] if cats and a[7] < len(cats) else "") for a in items}
    cand, seen = [], set()
    for r in sorted((r for r in rs if r["price"] and r["old"] and r["old"] > r["price"] and catk.get((r["s"], r["name"])) in FOODC),
                    key=lambda r: ((r["s"], r["name"]) not in lowk, -(1 - r["price"] / r["old"]))):
        k = norm(r["name"])[:40]
        if k not in seen: seen.add(k); cand.append(r)
    top = [item(r) for r in cand[:5]]
    money1 = lambda p: (f"{p:.2f}".replace(".", ",") + (" zlotų" if cur == "PLN" else " €")) if p is not None else ""
    say = ("Šiandien akcijoje: " + "; ".join(f"{x['w']} – {x['best']['s']}, {money1(x['best']['price'])}" + (f", pigiau {x['best']['off']} procentų" if x['best']['off'] else "") for x in watch[:5]) + ".") if watch \
        else ("Stebimų prekių akcijose nėra. Geriausia šiandien: " + "; ".join(f"{t['name'].split(',')[0]} – {t['s']}, {money1(t['price'])}" for t in top[:2]) + ".") if top else ""
    out = {"updated": j.get("updated"), "cc": cc, "watch_count": len(watch), "watch": watch, "top": top, "say": say}
    (ROOT / f"ha_{cc.lower()}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"ha_{cc.lower()}.json: stebimų {len(watch)}, geriausių {len(top)}")


def save():
    c = {**clean_cfg(os.environ.get("CFG", "{}")), "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    CFG.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"watch.json: žodžių {len(c['w'])}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--save"]: save()
    elif len(a) == 2: ha(a[0].upper(), a[1])
    else: print(__doc__)
