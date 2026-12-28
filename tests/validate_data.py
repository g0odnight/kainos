"""Duomenų failo patikra prieš įrašant: struktūra tokia, kokios tikisi programėlė (index.html → load()).

  python3 tests/validate_data.py prices.json prices_pl.json        # patikrinti
  python3 tests/validate_data.py --fix prices.json                 # pavienes netinkamas prekes išmesti ir įrašyti

Išėjimo kodas 1 – kai failas sugadintas iš esmės (nėra prekių, blogi laukai, netinkamų prekių daugiau nei 2 %):
tada workflow neįrašo naujų duomenų ir programėlė toliau rodo ankstesnius.
Pastabos (pradžia po pabaigos, sena kaina ne didesnė už naują) tik išspausdinamos.
"""
import json, pathlib, re, sys

DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")
MAX_BAD = 0.02
PARALLEL = ("fs", "lo", "ap")    # masyvai, kurių i-tas elementas priklauso i-tai prekei


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def item_err(a, ns, nc, pl):
    """Kodėl prekė netinkama (arba None)."""
    if not isinstance(a, list) or len(a) < (13 if pl else 9): return "per mažai laukų"
    if not isinstance(a[0], int) or isinstance(a[0], bool) or not 0 <= a[0] < ns: return "bloga parduotuvė"
    if not isinstance(a[1], str) or not a[1].strip() or len(a[1]) > 400: return "blogas pavadinimas"
    if a[2] is not None and not (num(a[2]) and 0 <= a[2] < 100000): return "bloga kaina"
    if not isinstance(a[3], str): return "blogas tipas"
    for x in (a[4], a[5]):
        if not (x == "" or x is None or isinstance(x, str) and DATE.match(x)): return "bloga data"
    if a[6] is not None and not num(a[6]): return "bloga sena kaina"
    if not isinstance(a[7], int) or isinstance(a[7], bool) or not 0 <= a[7] < nc: return "bloga kategorija"
    if a[8] is not None and not isinstance(a[8], str): return "blogas akcijos tekstas"
    if a[2] is None and not a[8]: return "nėra nei kainos, nei akcijos teksto"
    for x in a[9:13]:
        if x is not None and not isinstance(x, str): return "blogas papildomas laukas"
    return None


def check(j):
    """(klaidos, netinkamų prekių indeksai, pastabos)"""
    errs, notes = [], []
    for k in ("stores", "items", "cats", "updated"):
        if k not in j: errs.append(f"nėra lauko „{k}“")
    if errs: return errs, [], notes
    S, C, items = j["stores"], j["cats"], j["items"]
    if not isinstance(S, list) or not S or not all(isinstance(s, str) and s for s in S): errs.append("blogas parduotuvių sąrašas")
    if not isinstance(C, list) or not C: errs.append("blogas kategorijų sąrašas")
    if not isinstance(items, list) or not items: errs.append("nėra prekių")
    if errs: return errs, [], notes
    pl = j.get("country") == "PL"
    bad = []
    for i, a in enumerate(items):
        e = item_err(a, len(S), len(C), pl)
        if e: bad.append((i, e))
    for k in PARALLEL:
        if k in j and (not isinstance(j[k], list) or len(j[k]) != len(items)): errs.append(f"„{k}“ ilgis ne toks kaip prekių")
    if len(bad) > max(3, MAX_BAD * len(items)):
        errs.append(f"netinkamų prekių {len(bad)} iš {len(items)}, pvz.: " + "; ".join(f"#{i} {e}" for i, e in bad[:5]))
    good = [a for i, a in enumerate(items) if i not in {b for b, _ in bad}]
    rev = sum(1 for a in good if a[4] and a[5] and a[5] > a[4])
    cheap = sum(1 for a in good if num(a[2]) and num(a[6]) and a[6] <= a[2])
    if rev: notes.append(f"pradžia vėliau nei pabaiga: {rev}")
    if cheap: notes.append(f"sena kaina ne didesnė už akcijos: {cheap} (programėlė jos nerodo)")
    return errs, [i for i, _ in bad], notes


def main(argv):
    fix = "--fix" in argv
    rc = 0
    for path in [a for a in argv if not a.startswith("--")]:
        try: j = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        except Exception as e:
            print(f"{path}: neįskaitomas JSON – {e}"); rc = 1; continue
        errs, bad, notes = check(j)
        n = len(j.get("items") or [])
        print(f"{path}: prekių {n}, netinkamų {len(bad)}" + (f"; pastabos: {', '.join(notes)}" if notes else ""))
        for e in errs: print(f"::error::{path}: {e}")
        if errs: rc = 1; continue
        if bad:
            for i in bad[:10]: print(f"   išmetama #{i}: {str(j['items'][i])[:160]}")
            if fix:
                keep = [i for i in range(n) if i not in set(bad)]
                j["items"] = [j["items"][i] for i in keep]
                for k in PARALLEL:
                    if k in j: j[k] = [j[k][i] for i in keep]
                pathlib.Path(path).write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                print(f"   įrašyta be {len(bad)} netinkamų")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
