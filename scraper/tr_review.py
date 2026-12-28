"""Savaitinė lenkiškų prekių vertimų ir kategorijų peržiūra (ją kas savaitę atlieka suplanuota užduotis).

  python3 scraper/tr_review.py list [N]   prekės, kurių vertimą ar kategoriją verta peržiūrėti (naujos nuo praėjusios peržiūros – pirmiausia)
  python3 scraper/tr_review.py check      kaip pasikeistų vertimai ir kategorijos su dabartiniu žodynu ir scraper/pl_extra.json
  python3 scraper/tr_review.py done       pažymėti dabartines prekes kaip peržiūrėtas (kitą kartą bus rodomos tik naujos)

Pataisymai rašomi tik į scraper/pl_extra.json: words (žodžio pradžia arba tikslus žodis su „=“ → vertimas), phrases (frazė → vertimas),
brands (prekių ženklai – neverčiami), head (kategorija → pagrindinių žodžių pradžios), strong ([kategorija, reguliarioji išraiška]),
adj (naujų lietuviškų būdvardžių vyriškoji giminė – kad būtų derinami su preke).
Programėlėje pakeitimai matomi po artimiausio rinkimo (kasdien ~08:23): žodynas taikomas kiekvieno rinkimo metu.
„check“ veikia be automatinio vertimo modelio: jei pasikeitė verčiamas tekstas (pvz. naujas prekės ženklas), naujo automatinio vertimo
dar nėra ir rodomas žodyninis – tokios eilutės pažymėtos „(CI išvers iš naujo)“."""
import hashlib, json, pathlib, re, shutil, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import categories, pl_cat, pl_dict, pl_lt

STATE = HERE / "tr_review_state.json"
PL_ONLY = re.compile(r"[ąćęłńśźżĄĆĘŁŃŚŹŻ]")   # tik lenkiškos raidės (ó – ir lietuviškai nevartojama, bet dažna prekių ženkluose)
INTL = set("mix classic premium extra mini maxi max super mega gold silver black white red pink blue green family party chef bio eco "
           "slim light zero original natural fresh cool hot ice soft strong ultra plus pro sport".split())


def load():
    j = json.loads((ROOT / "prices_pl.json").read_text(encoding="utf-8"))
    S, C = j["stores"], [c["id"] for c in j["cats"]]
    return [dict(s=S[a[0]], name=a[1], tr=a[9] or "", cat=C[a[7]]) for a in j["items"]]


def h(n): return hashlib.sha1(n.encode("utf-8")).hexdigest()[:10]


def seen():
    try: return set(json.loads(STATE.read_text(encoding="utf-8")).get("seen", []))
    except FileNotFoundError: return set()


def problems(it):
    """Kodėl vertimą verta peržiūrėti (tuščias sąrašas – atrodo gerai)."""
    why = []
    lt = it["tr"].split(" · ")[0]
    if not lt.strip() or not re.search(r"[^\W\d_]{3}", lt): why.append("nėra vertimo")
    if PL_ONLY.search(lt): why.append("lenkiškos raidės vertime")
    src = {w.lower() for w in re.findall(r"[^\W\d_]{5,}", it["name"])}
    left = [w for w in re.findall(r"[^\W\d_]{5,}", lt) if w.lower() in src and w.lower() not in INTL and not w.isupper()]
    if left: why.append("neišversta: " + ", ".join(dict.fromkeys(left)))
    if it["cat"] == "kita": why.append("kategorija „Kita“")
    return why


def cmd_list(n=120):
    items, old = load(), seen()
    rows = []
    for it in items:
        w = problems(it)
        new = h(it["name"]) not in old
        if w or new: rows.append((not new, -len(w), it, w, new))
    rows.sort(key=lambda r: (r[0], r[1]))
    nn = sum(1 for r in rows if r[4])
    print(f"Prekių {len(items)}, naujų nuo praėjusios peržiūros {nn}, su galimomis klaidomis {sum(1 for r in rows if r[3])}.")
    print("Formatas: [N – nauja] parduotuvė | kategorija | lenkiškas pavadinimas | dabartinis vertimas | kodėl\n")
    for _, _, it, w, new in rows[:n]:
        print(f"{'N' if new else ' '} {it['s']} | {it['cat']} | {it['name']} | {it['tr']} | {'; '.join(w) or '–'}")


def cmd_check():
    items = load()
    names = [it["name"] for it in items]
    vocab = pl_cat.Vocab(names)
    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        # vertimų talpykla kopijuojama: translate_all ją perrašo (ir išmeta nenaudojamus įrašus)
        shutil.copy(HERE / "pl_lt_cache.json", tmp / "cache.json")
        pl_lt.CACHE = tmp / "cache.json"; pl_lt.HERE = tmp / "scraper"; (tmp / "scraper").mkdir()
        pl_lt._TR = False   # be automatinio vertimo modelio
        cache = json.loads((tmp / "cache.json").read_text(encoding="utf-8"))
        out = pl_lt.translate_all(names, budget=0, vocab=vocab)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ch_tr, ch_cat = [], []
    for it in items:
        new = out.get(it["name"], "")
        if new != it["tr"]:
            t = pl_lt.prepare(it["name"], vocab)[0]
            ch_tr.append((it, new, ("2|" + t) not in cache))
        cat = pl_cat.classify(it["name"], vocab, categories.classify(new.split(" · ")[0]) if new else None, it["s"])
        if cat != it["cat"]: ch_cat.append((it, cat))
    print(f"Vertimas pasikeistų: {len(ch_tr)} (iš jų CI išvers iš naujo: {sum(1 for x in ch_tr if x[2])}); kategorija: {len(ch_cat)}\n")
    for it, new, redo in ch_tr[:400]:
        print(f"V {it['name']} | {it['tr']} → {new}{'  (CI išvers iš naujo)' if redo else ''}")
    for it, cat in ch_cat[:300]:
        print(f"K {it['name']} | {it['cat']} → {cat}")


def cmd_done():
    import datetime
    items = load()
    STATE.write_text(json.dumps({"date": datetime.date.today().isoformat(), "seen": sorted({h(it["name"]) for it in items})}), encoding="utf-8")
    print(f"Pažymėta peržiūrėtomis: {len(items)}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["list"]
    if a[0] == "list": cmd_list(int(a[1]) if len(a) > 1 else 120)
    elif a[0] == "check": cmd_check()
    elif a[0] == "done": cmd_done()
    else: print(__doc__)
