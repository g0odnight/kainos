"""Rinkimo sveikata po kiekvieno sujungimo: ar visos parduotuvės šįkart atnaujintos, ar prekių kiekis neįtartinai
nekrito, ar veikia lenkiškų pavadinimų vertimas. Rašo health_lt.json / health_pl.json (programėlė rodo nustatymuose ir,
jei rimta, juostelę pasiūlymų sąraše), o naujas problemas praneša per ntfy, jei notify.json yra tema.

  python scraper/health.py LT prices.json
  python scraper/health.py PL prices_pl.json
  python scraper/health.py --alert "tekstas" URL      # visas darbas nepavyko (iš workflow)
"""
import datetime, json, os, pathlib, statistics, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
STALE_H = 20      # kasdienis rinkimas – jei parduotuvės duomenys senesni, šiandien jos surinkti nepavyko
DROP = 0.5        # mažiau nei pusė įprasto kiekio – įtartina


def topic():
    try: return json.loads((ROOT / "notify.json").read_text(encoding="utf-8")).get("topic") or ""
    except Exception: return ""


def ntfy(title, lines, click=""):
    t = topic()
    if not t:
        print("   ntfy: tema nenustatyta (notify.json) – pranešimas nesiunčiamas"); return
    body = {"topic": t, "title": title, "message": "\n".join(lines)[:3500], "tags": ["warning"], "priority": 4}
    if click: body["click"] = click
    try:
        req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=20).read(); print("   ntfy: išsiųsta")
    except Exception as e:
        print("   ntfy klaida:", e)


def hours(t, now):
    try: return (now - datetime.datetime.fromisoformat(t)).total_seconds() / 3600
    except Exception: return None


def check(cc, path, hp=None, trp=None):
    """hp – kur rašyti (numatyta health_{cc}.json), trp – vertimo statistika (numatyta out/tr_stats.json)."""
    j = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    S, st = j["stores"], j.get("status", {})
    now = datetime.datetime.now(datetime.timezone.utc); day = now.date().isoformat()
    cnt = {s: 0 for s in S}
    for a in j["items"]: cnt[S[a[0]]] += 1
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
            state, msg, key = "warn", f"prekių daug mažiau nei įprastai: {n} (paprastai ~{round(base)})", "drop"
        if state == "ok" and age is not None and age > STALE_H:
            state, msg, key = "warn", (f"neatnaujinta {round(age / 24)} d." if age >= 44 else f"neatnaujinta {round(age)} val.") + " – rodomi ankstesni duomenys", "stale"
        w = (st.get(s) or {}).get("warn")
        if state == "ok" and w: state, msg, key = "warn", w, "warn"
        stores[s] = {"n": n, "base": round(base) if base else None, "t": t, "state": state, "msg": msg}
        if state != "ok": problems.append(f"{s}: {msg}"); keys.append(f"{s}:{key}")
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
    if newk and os.environ.get("DRY") != "true":
        lines = [p for p, k in zip(problems, keys) if k in newk]
        if fixed: lines.append("Jau tvarkoje: " + ", ".join(dict.fromkeys(fixed)))
        ntfy(f"⚠️ Kainos ({cc}): rinkimo problema", lines, out["run"])
    return out


if __name__ == "__main__":
    if sys.argv[1] == "--alert":
        ntfy("⚠️ Kainos: rinkimas nepavyko", [sys.argv[2], "Programėlėje rodomi ankstesni duomenys."], sys.argv[3] if len(sys.argv) > 3 else "")
    else:
        check(sys.argv[1].upper(), sys.argv[2])
