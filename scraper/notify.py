"""Pranešimai telefone apie stebimas prekes per ntfy.sh (be savo serverio).

notify.json (main šakoje) įrašo programėlė per workflow „notify-cfg“ (telefono raktui užtenka Actions teisės):
  {"topic": "kainos-…", "w": ["lavazza", "coca cola"], "cc": ["LT", "PL"], "updated": "…"}

  python3 scraper/notify.py --save                         # CFG (JSON) -> notify.json; naujai temai – patvirtinimas
  python3 scraper/notify.py --test                         # CFG temai – bandomasis pranešimas + patikrinimas (nieko neįrašo)
  python3 scraper/notify.py --send LT seni.json nauji.json # po rinkimo: naujos ar atpigusios stebimos prekės
  python3 scraper/notify.py --ha LT prices.json           # ha_lt.json – Home Assistant jutikliui (stebimos + geriausios akcijos)

Atitikimas – kaip programėlėje (žodžiai, linksniai, sinonimai: menu_check.term); PL – ir pagal lietuvišką vertimą.
Pranešama tik apie pačią prekę („sviestas“ – ne „Sausainiai su sviestu“: menu_check.misfit)."""
import datetime, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from menu_check import misfit, mkq, norm, qfix, term  # noqa: E402

ROOT = HERE.parent
CFG = ROOT / "notify.json"
TOPIC_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")
MAX_MSG = 8      # daugiausia pranešimų per vieną rinkimą
MAX_LINES = 6    # prekių viename pranešime


def app_url(q=None, cc=None):
    o, r = os.environ.get("GITHUB_REPOSITORY", "g0odnight/kainos").split("/")
    u = f"https://{o.lower()}.github.io/{r}/"
    qs = {k: v for k, v in (("q", q), ("cc", cc)) if v}
    return u + ("?" + urllib.parse.urlencode(qs) if qs else "")


def publish(topic, title, msg, click=None, tags=("star",), prio=3):
    body = {"topic": topic, "title": title, "message": msg, "tags": list(tags), "priority": prio}
    if click: body["click"] = click
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except Exception as e:
            print("   ntfy klaida:", e); time.sleep(3 * (i + 1))
    return None


def load_cfg():
    try: c = json.loads(CFG.read_text(encoding="utf-8"))
    except Exception: return {}
    return c if isinstance(c, dict) else {}


def clean_cfg(raw):
    """Programėlės atsiųsti nustatymai -> patikrinti (tema, iki 60 žodžių, šalys)."""
    c = json.loads(raw)
    topic = str(c.get("topic") or "").strip()
    if topic and not TOPIC_RE.match(topic): raise ValueError("netinkama tema")
    w = []
    for x in c.get("w") or []:
        x = re.sub(r"\s+", " ", str(x)).strip()[:60]
        if x and x not in w: w.append(x)
    cc = [x for x in ("LT", "PL") if x in (c.get("cc") or ["LT", "PL"])]
    return {"topic": topic, "w": w[:60], "cc": cc}


def money(p, cur, rate):
    if p is None: return ""
    s = f"{p:.2f}".replace(".", ",")
    if cur == "PLN": return f"{s} zł" + (f" (≈ {p / rate:.2f} €)".replace(".", ",") if rate else "")
    return f"{s} €"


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


def plural(n):
    if n % 10 == 1 and n % 100 != 11: return f"{n} nauja akcija"
    if 2 <= n % 10 <= 9 and not 11 <= n % 100 <= 19: return f"{n} naujos akcijos"
    return f"{n} naujų akcijų"


def line(r, meta, was=None):
    nm = re.sub(r"\s+", " ", r["tr"] or r["name"]).strip()     # PL – lietuviškas vertimas su prekės ženklu
    if r["price"] is None: pr = r["deal"] or "akcija"
    else:
        pr = money(r["price"], meta["cur"], meta["rate"])
        if r["old"] and r["old"] > r["price"]: pr += f" (−{round((1 - r['price'] / r['old']) * 100)} %)"
        if r["deal"]: pr += f", {r['deal']}"
    if was: pr += f", atpigo nuo {money(was, meta['cur'], None)}"
    until = f", iki {r['until'][8:10]}.{r['until'][5:7]}" if r["until"] else ""
    return f"• {r['s']}: {nm[:70].rstrip()} – {pr}{until}"


def send(cc, old_path, new_path):
    c = load_cfg()
    topic = os.environ.get("NOTIFY_TOPIC") or c.get("topic")
    if not topic or not TOPIC_RE.match(topic): print("pranešimai neįjungti"); return
    if cc not in (c.get("cc") or ["LT", "PL"]): print(f"pranešimai {cc} išjungti"); return
    words = c.get("w") or []
    if not words: print("nėra stebimų žodžių"); return
    old, _ = rows(old_path)
    new, meta = rows(new_path)
    if not new: print("nėra naujų duomenų"); return
    msgs = []
    for w in words:
        prev = {}
        for r in match(old, w):
            k = (r["s"], r["name"]); p = r["price"] if r["price"] is not None else -1
            prev[k] = min(prev.get(k, p), p)
        hits, seen = [], set()
        off = lambda r: (1 - r["price"] / r["old"]) if r["price"] and r["old"] and r["old"] > r["price"] else 0
        for r in sorted(match(new, w), key=lambda r: (r["price"] is None, r["price"] or 0)):
            k = (r["s"], r["name"])
            if k in seen: continue
            seen.add(k)
            if not fits(r, w): continue                     # tik paminėta („kava“ – „Kavos puodelis“ ar „su kava“)
            if k not in prev: hits.append((r, None))
            elif r["price"] is not None and prev[k] > 0 and r["price"] < prev[k] - 0.009: hits.append((r, prev[k]))
        hits.sort(key=lambda h: (-tier(h[0], w), -off(h[0]), h[0]["price"] or 0))
        if hits: msgs.append((w, hits))
        print(f"„{w}“: atitinka {len(seen)}, naujų/atpigusių {len(hits)}")
    flag = " 🇵🇱" if cc == "PL" else ""
    for i, (w, hits) in enumerate(msgs):
        if i == MAX_MSG - 1 and len(msgs) > MAX_MSG:   # per daug – likusieji viename pranešime
            rest = msgs[i:]
            body = "\n".join(f"• {x}: {len(h)}" for x, h in rest)
            st = publish(topic, f"⭐ Stebimos prekės{flag}: dar {len(rest)} žodžiai", body, app_url(cc=cc))
            print("ntfy:", st); break
        body = "\n".join(line(r, meta, was) for r, was in hits[:MAX_LINES])
        if len(hits) > MAX_LINES: body += f"\n…ir dar {len(hits) - MAX_LINES}"
        st = publish(topic, f"⭐ {w}{flag}: {plural(len(hits))}", body, app_url(w, cc))
        print(f"ntfy „{w}“: {st}")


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


def save(test=False):
    c = clean_cfg(os.environ.get("CFG", "{}"))
    old = load_cfg()
    if test:
        if not c["topic"]: raise SystemExit("nėra temos")
        st = publish(c["topic"], "🔔 Kainos: bandomasis pranešimas", "Jei matai šį pranešimą – viskas veikia.", app_url(), ("bell",))
        print(f"::notice::ntfy siuntimas: {st}")
        time.sleep(2)
        try:
            with urllib.request.urlopen(f"https://ntfy.sh/{c['topic']}/json?poll=1&since=2m", timeout=20) as r:
                got = [json.loads(x).get("title") for x in r.read().decode().splitlines() if x.strip()]
            print(f"::notice::ntfy temoje rasta pranešimų: {len(got)} {got[-1:] if got else ''}")
        except Exception as e:
            print(f"::warning::ntfy patikrinimas nepavyko: {e}")
        return
    c["updated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    CFG.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("notify.json:", {k: v for k, v in c.items() if k != "topic"}, "tema:", (c["topic"][:9] + "…") if c["topic"] else "—")
    if c["topic"] and c["topic"] != old.get("topic"):
        ws = ", ".join(c["w"][:8]) + ("…" if len(c["w"]) > 8 else "")
        msg = (f"Stebima: {ws}." if ws else "Stebimų žodžių dar nėra – paieškoje spausk ☆.") + \
              " Pranešimas ateis, kai po kasdienio rinkimo (~08:30) atsiras naujų akcijų."
        print("ntfy patvirtinimas:", publish(c["topic"], "✅ Kainos: pranešimai įjungti", msg, app_url(), ("white_check_mark",)))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--save"]: save()
    elif a[:1] == ["--test"]: save(test=True)
    elif a[:1] == ["--send"] and len(a) == 4: send(a[1].upper(), a[2], a[3])
    elif a[:1] == ["--ha"] and len(a) == 3: ha(a[1].upper(), a[2])
    else: print(__doc__)
