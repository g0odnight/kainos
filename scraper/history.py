"""Kainų istorija tarp rinkimų (be serverio): kiekvienai prekei (parduotuvė + pavadinimas) saugoma,
nuo kada ji nepertraukiamai matoma akcijose ir kokios buvo kainos per paskutines ~70 d.
Failai history_lt.json / history_pl.json laikomi atskiroje šakoje „hist“ (kad main istorija neaugtų).

Į prices*.json įrašoma (sąrašai lygiuoti su items):
  fs – kiek dienų pasiūlymas matomas (0 = atsirado paskutinio rinkimo metu);
  lo – [mažiausia kaina per 60 d., „MM-DD“ kada, kiek dienų istorijos] arba 0, jei nėra ką pasakyti."""
import datetime, json, re
from common import HERE

KEEP = 70      # tiek dienų saugoma istorija
WIN = 60       # „pigiausia per 60 d.“


def key(store, name):
    return store + "|" + re.sub(r"\s+", " ", (name or "").lower()).strip()


def _d(s):
    return datetime.date.fromisoformat(s)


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
    fs, lo = [], []
    # ta pati prekė gali būti kelis kartus (kortelės / be kortelės, keli leidiniai) – istorijai imama mažiausia dienos kaina
    keys = [key(out["stores"][it[0]], it[1]) for it in out["items"]]
    dmin = {}
    for k, it in zip(keys, out["items"]):
        if it[2] is not None: dmin[k] = min(dmin.get(k, it[2]), it[2])
    for k in dict.fromkeys(keys):
        h = hist.get(k)
        if h is None or (prev and h.get("l", "") < prev):   # nebuvo praeitame rinkime – naujas pasiūlymas
            h = hist.setdefault(k, {"p": []}); h["s"] = ds
        h["l"] = ds
        p = dmin.get(k)
        if p is None: continue
        if h["p"] and h["p"][-1][0] == ds: h["p"][-1][1] = p          # tos pačios dienos pakartotinis rinkimas
        elif not h["p"] or h["p"][-1][1] != p: h["p"].append([ds, p])
    start = day - datetime.timedelta(days=WIN)
    for k, it in zip(keys, out["items"]):
        h = hist[k]; p = it[2]
        fs.append((day - _d(h["s"])).days)
        if p is None or not h["p"]:
            lo.append(0); continue
        # ankstesnės dienos (lango pradžioje galiojusi kaina irgi skaitosi) + šios prekės dabartinė kaina
        pts = [x for x in h["p"] if _d(x[0]) >= start and x[0] != ds]
        before = [x for x in h["p"] if _d(x[0]) < start]
        if before: pts = [[start.isoformat(), before[-1][1]]] + pts
        pts.append([ds, p])
        mn = min(pts, key=lambda x: (x[1], x[0] != ds))
        span = min(WIN, (day - _d(h["p"][0][0])).days)
        lo.append([mn[1], mn[0][5:], span] if (mn[1] < p - 0.004 or span >= 14) else 0)
    # valymas: senai nematytos prekės ir seni kainų taškai
    cut = (day - datetime.timedelta(days=KEEP)).isoformat()
    for k in list(hist):
        h = hist[k]
        if h.get("l", "") < cut: del hist[k]; continue
        old = [x for x in h["p"] if x[0] < cut]
        if len(old) > 1: h["p"] = old[-1:] + [x for x in h["p"] if x[0] >= cut]
    out["fs"], out["lo"] = fs, lo
    if save:
        hist["_meta"] = meta
        path.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out
