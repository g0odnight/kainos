"""Rinkimo sveikata po kiekvieno sujungimo: ar visos parduotuvės šįkart atnaujintos, ar prekių kiekis neįtartinai
nekrito, ar veikia lenkiškų pavadinimų vertimas. Rašo health_lt.json / health_pl.json (programėlė rodo nustatymuose ir,
jei rimta, juostelę pasiūlymų sąraše).

  python scraper/health.py LT prices.json
  python scraper/health.py PL prices_pl.json
"""
import datetime, json, pathlib, statistics, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
STALE_H = 20      # kasdienis rinkimas – jei parduotuvės duomenys senesni, šiandien jos surinkti nepavyko
DROP = 0.5        # mažiau nei pusė įprasto kiekio – pažymima nustatymuose (per šventes leidiniai plonesni)
ALARM = 0.25      # mažiau nei ketvirtadalis – greičiausiai sugedo rinkimas: rodoma ir juostelė


def hours(t, now):
    try: return (now - datetime.datetime.fromisoformat(t)).total_seconds() / 3600
    except Exception: return None


def check(cc, path, hp=None, trp=None):
    """hp – kur rašyti (numatyta health_{cc}.json), trp – vertimo statistika (numatyta out/tr_stats.json)."""
    j = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    S, st = j["stores"], j.get("status", {})
    now = datetime.datetime.now(datetime.timezone.utc); day = now.date().isoformat()
    cnt = {s: 0 for s in S}
    for a in j["items"]:
        if not a[4] or a[4] >= day: cnt[S[a[0]]] += 1      # tik galiojančios
    hp = pathlib.Path(hp or ROOT / f"health_{cc.lower()}.json")
    try: old = json.loads(hp.read_text(encoding="utf-8"))
    except Exception: old = {}
    hist = old.get("hist", {}); stores, problems, keys = {}, [], []
    for s in S:
        n = cnt[s]; prev = [x[1] for x in hist.get(s, []) if x[1] > 0 and x[0] != day][-10:]
        base = statistics.median(prev) if len(prev) >= 3 else None
        t = (st.get(s) or {}).get("t"); age = hours(t, now) if t else None
        state, msg, key = "ok", "", ""
        if n == 0:
            state, msg, key = "bad", "nėra prekių", "zero"
        elif base and base >= 30 and n < DROP * base:
            state, msg, key = "warn", f"prekių daug mažiau nei įprastai: {n} (paprastai ~{round(base)})", "drop" if n < ALARM * base else ""
        if state == "ok" and age is not None and age > STALE_H:
            state, msg, key = "warn", (f"neatnaujinta {round(age / 24)} d." if age >= 44 else f"neatnaujinta {round(age)} val.") + " – rodomi ankstesni duomenys", "stale"
        w = (st.get(s) or {}).get("warn")
        if state == "ok" and w: state, msg, key = "warn", w, "warn"
        stores[s] = {"n": n, "base": round(base) if base else None, "t": t, "state": state, "msg": msg}
        if key: problems.append(f"{s}: {msg}"); keys.append(f"{s}:{key}")
        hist[s] = ([x for x in hist.get(s, []) if x[0] != day] + [[day, n]])[-20:]
    tr = None
    if cc == "PL":
        try:
            tr = json.loads(pathlib.Path(trp or ROOT / "out" / "tr_stats.json").read_text(encoding="utf-8"))
            if tr.get("errors") and not tr.get("new"):
                problems.append(f"lenkiškų pavadinimų vertimas neveikia ({(tr.get('err') or '')[:90]})"); keys.append("PL:tr")
        except Exception: tr = None
    out = {"updated": now.isoformat(timespec="seconds"), "cc": cc, "run": (j.get("run") or {}).get("url", ""),
           "stores": stores, "problems": problems, "keys": keys, "tr": tr, "hist": hist}
    hp.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    newk = [k for k in keys if k not in old.get("keys", [])]
    fixed = [k.split(":")[0] for k in old.get("keys", []) if k not in keys]
    print(f"   sveikata {cc}: problemų {len(problems)}, naujų {len(newk)}, išspręsta {len(fixed)}")
    for p in problems: print("     -", p)
    return out


if __name__ == "__main__":
    check(sys.argv[1].upper(), sys.argv[2])
