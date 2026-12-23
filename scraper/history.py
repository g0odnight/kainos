"""Kainų istorija tarp rinkimų (be serverio): kiekvienai prekei (parduotuvė + pavadinimas) saugoma,
nuo kada ji nepertraukiamai matoma akcijose, kokios buvo kainos per paskutines ~70 d. ir ankstesni pasiūlymų
laikotarpiai (kada prekė buvo akcijoje anksčiau). Failai history_lt.json / history_pl.json laikomi atskiroje šakoje
„hist“ (kad main istorija neaugtų).

Įrašas: {"s": dabartinio laikotarpio pradžia, "l": paskutinį kartą matyta, "p": [[diena, kaina], …] (kainos pokyčiai),
         "e": [[pradžia, pabaiga], …] (ankstesni laikotarpiai)}

Į prices*.json įrašoma (sąrašai lygiuoti su items):
  fs – kiek dienų pasiūlymas matomas (0 = atsirado paskutinio rinkimo metu);
  lo – [mažiausia kaina per 60 d., „MM-DD“ kada, kiek dienų istorijos] arba 0, jei nėra ką pasakyti;
  ap – „ar verta skubėti“: [kiek ankstesnių laikotarpių per 60 d. buvo tokia ar mažesnė kaina,
       prieš kiek dienų paskutinį kartą, 1 – jei dabar bent 3 % pigiau nei bet kada per istoriją] arba 0."""
import datetime, json, re
from common import HERE

KEEP = 70      # tiek dienų saugoma istorija
WIN = 60       # „pigiausia per 60 d.“
EPS = 0.005    # kainų lyginimo paklaida
GAP = 7        # tiek dienų nematyta prekė – jau naujas (pasikartojantis) pasiūlymas; trumpesni tarpai – tas pats


def key(store, name):
    return store + "|" + re.sub(r"\s+", " ", (name or "").lower()).strip()


def _d(s):
    return datetime.date.fromisoformat(s)


def _price_at(pts, ds):
    """Kaina, galiojusi dieną ds (paskutinis pokytis ne vėliau tos dienos)."""
    v = None
    for d, p in pts:
        if d <= ds: v = p
        else: break
    return v


def _ep_min(pts, a, b):
    """Mažiausia kaina laikotarpiu [a, b]: kaina pradžioje + visi pokyčiai tame laikotarpyje."""
    vals = [p for d, p in pts if a <= d <= b]
    v0 = _price_at(pts, a)
    if v0 is not None: vals.append(v0)
    return min(vals) if vals else None


def apply(out, country, day=None, save=True):
    path = HERE / f"history_{country}.json"
    try: hist = json.loads(path.read_text(encoding="utf-8"))
    except Exception: hist = {}
    meta = hist.pop("_meta", {})
    if day is None:
        from zoneinfo import ZoneInfo
        day = datetime.datetime.now(ZoneInfo("Europe/Vilnius")).date()
    ds = day.isoformat()
    if meta.get("run") != ds: meta["prev"], meta["run"] = meta.get("run"), ds
    prev = meta.get("prev")
    fs, lo, ap = [], [], []
    # ta pati prekė gali būti kelis kartus (kortelės / be kortelės, keli leidiniai) – istorijai imama mažiausia dienos kaina
    keys = [key(out["stores"][it[0]], it[1]) for it in out["items"]]
    # pavadinimas papildytas kiekiu („…, 200 g“) – ta pati prekė: ankstesnė istorija perkeliama
    kset = set(keys)
    for k in kset - hist.keys():
        for b in (re.sub(r",? \d+(?:[.,]\d+)? ?(?:kg|g|ml|l)$", "", k), re.sub(r"(\d),(\d)", r"\1, \2", k), re.sub(r"(\d) (?:kg|g|ml|l)$", r"\1", k), re.sub(r"(\d) ml$", r"\1m", k)):   # „1, 5 kg“ -> „1,5 kg“, „…, 1,5“ -> „…, 1,5 l“
            if b != k and b in hist and b not in kset: hist[k] = hist.pop(b); break
    dmin = {}
    for k, it in zip(keys, out["items"]):
        if it[2] is not None: dmin[k] = min(dmin.get(k, it[2]), it[2])
    for k in dict.fromkeys(keys):
        h = hist.get(k)
        if h is None or (prev and h.get("l", "") < prev):   # nebuvo praeitame rinkime – naujas pasiūlymas
            if h is not None and h.get("s") and h.get("l"): h.setdefault("e", []).append([h["s"], h["l"]])   # ankstesnis laikotarpis
            h = hist.setdefault(k, {"p": []}); h["s"] = ds
        h["l"] = ds
        p = dmin.get(k)
        if p is None: continue
        if h["p"] and h["p"][-1][0] == ds: h["p"][-1][1] = p          # tos pačios dienos pakartotinis rinkimas
        elif not h["p"] or h["p"][-1][1] != p: h["p"].append([ds, p])
    start = day - datetime.timedelta(days=WIN)
    s0 = start.isoformat()
    for k, it in zip(keys, out["items"]):
        h = hist[k]; p = it[2]
        fs.append((day - _d(h["s"])).days)
        if p is None or not h["p"]:
            lo.append(0); ap.append(0); continue
        # ankstesnės dienos (lango pradžioje galiojusi kaina irgi skaitosi) + šios prekės dabartinė kaina
        pts = [x for x in h["p"] if _d(x[0]) >= start and x[0] != ds]
        before = [x for x in h["p"] if _d(x[0]) < start]
        if before: pts = [[s0, before[-1][1]]] + pts
        prevp = [x[1] for x in pts]            # be šiandienos
        pts = pts + [[ds, p]]
        mn = min(pts, key=lambda x: (x[1], x[0] != ds))
        span = min(WIN, (day - _d(h["p"][0][0])).days)
        lo.append([mn[1], mn[0][5:], span] if (mn[1] < p - 0.004 or span >= 14) else 0)
        # ar verta skubėti: ar tokia (ar mažesnė) kaina jau buvo ankstesniais laikotarpiais per 60 d.
        # trumpi tarpai (< GAP d., pvz. vieną dieną nesurinkta) – tas pats pasiūlymas, ne pasikartojimas
        merged = []
        for a, b in sorted(h.get("e", [])) + [[h["s"], ds]]:
            if merged and (_d(a) - _d(merged[-1][1])).days < GAP: merged[-1][1] = max(merged[-1][1], b)
            else: merged.append([a, b])
        merged.pop()                            # dabartinis pasiūlymas
        n, last = 0, None
        for a, b in merged:
            if b < s0: continue
            m = _ep_min(h["p"], max(a, s0), b)
            if m is not None and m <= p + EPS: n += 1; last = b
        low = 1 if prevp and min(prevp) > p * 1.03 + EPS and span >= 14 else 0   # bent 3 % pigiau nei bet kada anksčiau
        ap.append([n, (day - _d(last)).days if last else 0, low] if (n or low) else 0)
    # valymas: senai nematytos prekės, seni kainų taškai ir laikotarpiai
    cut = (day - datetime.timedelta(days=KEEP)).isoformat()
    for k in list(hist):
        h = hist[k]
        if h.get("l", "") < cut: del hist[k]; continue
        old = [x for x in h["p"] if x[0] < cut]
        if len(old) > 1: h["p"] = old[-1:] + [x for x in h["p"] if x[0] >= cut]
        if h.get("e"): h["e"] = [x for x in h["e"] if x[1] >= cut]
    out["fs"], out["lo"], out["ap"] = fs, lo, ap
    if save:
        hist["_meta"] = meta
        path.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (HERE.parent / f"ph_{country}.json").write_text(json.dumps(app_series(hist, keys, day), separators=(",", ":")), encoding="utf-8")
    return out


def hkey(k):
    """Trumpas raktas programėlei: FNV-1a (32 b.) nuo „parduotuvė|pavadinimas“ (UTF-8), 36-ainiu – tas pats JS (index.html phk)."""
    h = 0x811C9DC5
    for b in k.encode("utf-8"):
        h ^= b; h = (h * 0x01000193) & 0xFFFFFFFF
    s = ""
    while True:
        h, r = divmod(h, 36); s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
        if not h: return s


def app_series(hist, keys, day):
    """Kainų grafikui programėlėje (ph_lt.json / ph_pl.json): dabartinėms prekėms, kurių kaina keitėsi arba kurios
    akcijoje buvo ir anksčiau. Dienos – nuo d0 (prieš WIN d.): {"d0", "h": {raktas: [[d, kaina, …], [nuo, iki, …]]}}."""
    d0 = day - datetime.timedelta(days=WIN)
    D = lambda s: (_d(s) - d0).days
    res = {}
    for k in dict.fromkeys(keys):
        h = hist.get(k)
        if not h or not h.get("p"): continue
        eps = [e for e in h.get("e", []) + [[h["s"], h["l"]]] if D(e[1]) >= 0]
        if len(h["p"]) < 2 and len(eps) < 2: continue
        pts = []
        for d, p in h["p"]:
            dd = max(0, D(d))
            if pts and pts[-2] == dd: pts[-1] = p     # iki lango pradžios – tik paskutinė kaina
            else: pts += [dd, p]
        res[hkey(k)] = [pts, [x for a, b in eps for x in (max(0, D(a)), D(b))]]
    return {"v": 1, "d0": d0.isoformat(), "day": day.isoformat(), "h": res}
