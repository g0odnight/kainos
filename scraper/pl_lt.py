"""Lenkiškų prekių pavadinimų vertimas į lietuvių kalbą (kad suprastum, kas tai, ir rastum lietuvišku žodžiu).
Verčiama neprisijungus su Argos Translate (atviro kodo modeliai pl→en→lt), vertimai saugomi pl_lt_cache.json,
todėl kiekvieną dieną verčiami tik nauji pavadinimai. Jei modelių nėra – naudojamas mažas žodynas (bent kategorijai ir paieškai)."""
import json, re
import pl_dict
from common import HERE

CACHE = HERE / "pl_lt_cache.json"

# atsarginis žodynas: dažniausi prekių žodžiai (žodžio pradžia -> lietuviškai)
WORDS = {
    "mleko": "pienas", "masło": "sviestas", "maslo": "sviestas", "ser": "sūris", "sery": "sūriai", "serek": "sūrelis", "twaróg": "varškė", "twarog": "varškė",
    "jogurt": "jogurtas", "kefir": "kefyras", "śmietan": "grietinė", "smietan": "grietinė", "jaja": "kiaušiniai", "jajk": "kiaušiniai",
    "chleb": "duona", "bułk": "bandelė", "bulk": "bandelė", "bagietk": "batonas", "ciasto": "pyragas", "ciast": "pyragas", "pączk": "spurgos",
    "kiełbas": "dešra", "kielbas": "dešra", "parówk": "dešrelės", "parowk": "dešrelės", "szynk": "kumpis", "boczek": "šoninė", "kurczak": "vištiena",
    "filet": "filė", "pierś": "krūtinėlė", "piers": "krūtinėlė", "schab": "nugarinė", "łopatk": "mentė", "lopatk": "mentė", "wieprz": "kiauliena",
    "wołow": "jautiena", "wolow": "jautiena", "mięs": "mėsa", "mies": "mėsa", "indyk": "kalakutiena", "ryba": "žuvis", "ryby": "žuvys", "łosoś": "lašiša",
    "losos": "lašiša", "karp": "karpis", "śledź": "silkė", "sledz": "silkė", "dorsz": "menkė", "krewetk": "krevetės", "tuńczyk": "tunas", "tunczyk": "tunas",
    "ziemniak": "bulvės", "marchew": "morkos", "cebul": "svogūnai", "pomidor": "pomidorai", "ogór": "agurkai", "ogor": "agurkai", "kapust": "kopūstai",
    "jabłk": "obuoliai", "jablk": "obuoliai", "banan": "bananai", "mandaryn": "mandarinai", "pomarańcz": "apelsinai", "pomarancz": "apelsinai", "cytryn": "citrinos",
    "winogron": "vynuogės", "gruszk": "kriaušės", "truskawk": "braškės", "grzyb": "grybai", "pieczark": "pievagrybiai", "czosn": "česnakai",
    "kawa": "kava", "kawy": "kava", "herbat": "arbata", "sok": "sultys", "woda": "vanduo", "napój": "gėrimas", "napoj": "gėrimas", "piwo": "alus", "wino": "vynas",
    "wódk": "degtinė", "wodk": "degtinė", "lody": "ledai", "lodów": "ledai", "czekolad": "šokoladas", "cukierk": "saldainiai", "ciastk": "sausainiai",
    "chips": "traškučiai", "orzech": "riešutai", "makaron": "makaronai", "ryż": "ryžiai", "mąka": "miltai", "mąki": "miltai", "cukier": "cukrus",
    "sól": "druska", "olej": "aliejus", "oliw": "alyvuogių aliejus", "sos": "padažas", "ketchup": "kečupas", "majonez": "majonezas", "musztard": "garstyčios",
    "zupa": "sriuba", "pierog": "virtiniai", "pizza": "pica", "mrożon": "šaldyti", "mrozon": "šaldyti",
    "papier toaletowy": "tualetinis popierius", "ręcznik": "rankšluostis", "recznik": "rankšluostis", "płyn": "skystis", "plyn": "skystis", "proszek": "milteliai",
    "kapsułk": "kapsulės", "kapsulk": "kapsulės", "szampon": "šampūnas", "żel": "gelis", "zel": "gelis", "mydło": "muilas", "mydlo": "muilas", "pasta do zębów": "dantų pasta",
    "dezodorant": "dezodorantas", "krem": "kremas", "perfum": "kvepalai", "woda perfumowana": "parfumuotas vanduo", "pieluch": "sauskelnės", "chusteczk": "servetėlės",
    "karma": "pašaras", "dla kota": "katėms", "dla psa": "šunims", "zabawk": "žaislas", "klocki": "kaladėlės", "lalk": "lėlė", "świec": "žvakė", "swiec": "žvakė",
    "choink": "eglutė", "bomb": "eglutės žaisliukai", "lampk": "lemputės", "garnek": "puodas", "patelni": "keptuvė", "kubek": "puodelis", "talerz": "lėkštė",
    "kołdr": "antklodė", "koldr": "antklodė", "pościel": "patalynė", "posciel": "patalynė", "koc": "pledas", "skarpet": "kojinės", "piżam": "pižama", "pizam": "pižama",
    "bateri": "baterijos", "narzędz": "įrankiai", "narzedz": "įrankiai", "wkrętark": "suktuvas", "wkretark": "suktuvas",
}


def _load():
    try: return json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception: return {}


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def word_gloss(name):
    """Žodyninis vertimas: tik atpažinti žodžiai (pvz., „Masło ekstra Mlekovita“ -> „sviestas“)."""
    t = name.lower(); out = []
    for k in sorted(WORDS, key=len, reverse=True):
        if len(k) >= 3 and re.search(r"(?<![a-ząćęłńóśźż])" + re.escape(k), t) and WORDS[k] not in out:
            out.append(WORDS[k]); t = t.replace(k, " ")
    return ", ".join(out[:4])


_TR = None
def _argos():
    global _TR
    if _TR is not None: return _TR
    _TR = False
    try:
        import argostranslate.package as P, argostranslate.translate as T
        try:
            P.update_package_index(); av = P.get_available_packages()
            for a, b in (("pl", "en"), ("en", "lt")):
                if not any(x.from_code == a and x.to_code == b for x in P.get_installed_packages()):
                    pk = next(x for x in av if x.from_code == a and x.to_code == b); P.install_from_path(pk.download())
        except Exception as e:
            print("   argos paketai:", e)
        langs = {l.code: l for l in T.get_installed_languages()}
        pe, el = langs["pl"].get_translation(langs["en"]), langs["en"].get_translation(langs["lt"])
        _TR = lambda s: el.translate(pe.translate(s))
    except Exception as e:
        print("   vertimas neprieinamas (naudojamas žodynas):", e)
    return _TR


SPEC = re.compile(r"(?<![\w-])(?:LED|USB(?:-C)?|RGB|HDMI|UHD|4K|Wi-?Fi|Bluetooth|RC)(?![\w-])")


def prepare(name, vocab):
    """Pavadinimas -> (verčiamas bendrinis tekstas, kiekiai, prekės ženklai). Ženklų nevertimam („Piątnica“ ≠ „penktadienis“)."""
    import pl_cat
    _, brands = vocab.split(name)
    t = pl_cat.KNOWN_BRANDS.sub(" ", name) if not name.isupper() else name
    for b in sorted(brands, key=len, reverse=True):
        t = re.sub(r"(?<![\w])" + re.escape(b) + r"(?![\w])", " ", t)
    # „na wagę“ (sveriama) – kaina už kilogramą: rašoma kaip Lietuvos parduotuvėse („Mandarinai, 1 kg“), o ne „mandarinų svoris“
    weigh = re.search(r"na\s?wag[ęe]\b", t, re.I)
    if weigh: t = re.sub(r"\W*(?:\bna\s?|(?<=[a-ząćęłńóśźż])na\s?)wag[ęe]\b", " ", t, flags=re.I)
    # „8,5kg luz“, „max. 2kg“ – dėžės ar gabalo svoris, o kaina yra už 1 kg (programėlėje byKg)
    t = re.sub(r"(?<=\dkg)(?=luz)", " ", t, flags=re.I)      # „3kgluz“
    if re.search(r"\bluz(em)?(?![a-z])", t, re.I) and re.search(r"\d\s*kg", t, re.I):
        weigh = True; t = re.sub(r"[\s,]*\d+(?:[.,]\d+)?\s*kg\b|\bluz(em)?(?![a-z])", " ", t, flags=re.I)
    elif re.search(r"\bmax\.?\s*\d+(?:[.,]\d+)?\s*k?g\b", t, re.I):
        weigh = True; t = re.sub(r"[\s,]*\bmax\.?\s*\d+(?:[.,]\d+)?\s*k?g\b", " ", t, flags=re.I)
    t = pl_dict.expand_abbr(t)   # „śmiet.trusk.“ -> „śmietankowe truskawkowe“
    sizes = [pl_dict.units(re.sub(r"\s+", " ", m.group(0)).strip()) for m in pl_cat.SIZE.finditer(t)]
    if weigh and not sizes: sizes = ["1 kg"]
    # techniniai žymėjimai neverčiami („LED“ automatiniam vertimui – „vadovaujama“): perkeliami prie kiekių
    sizes += [m.group(0) for m in SPEC.finditer(t)]; t = SPEC.sub(" ", t)
    t = pl_cat.SIZE.sub(" ", t)
    t = re.sub(r"[®™*]", " ", t)
    t = re.sub(r"\s+([,.;:])", r"\1", re.sub(r"\s+", " ", t))
    t = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", t).strip(" ,.;:-–|/+!&")      # „! pomadka“ automatinis vertimas verstų „O, Dieve!“
    # išėmus prekės ženklus lieka kabantys jungtukai: „napój gazowany , lub“
    t = re.sub(r"^(?:(?:lub|albo|i|oraz)\b[\s,]*)+|(?:[\s,]*\b(?:lub|albo|i|oraz))+$", "", re.sub(r"\b(lub|albo|i|oraz)(?:[\s,]+(?:lub|albo|i|oraz))+\b", r"\1", t, flags=re.I), flags=re.I).strip(" ,.;:-–|/+")
    t = t.lower()
    return t, sizes, [b for b in brands if not re.fullmatch(r"tanio!?", b, re.I)]


def _versions():
    from importlib import metadata as md
    out = []
    for p in ("torch", "stanza", "argostranslate", "ctranslate2"):
        try: out.append(f"{p} {md.version(p)}")
        except Exception: pass
    return ", ".join(out)


# pasikartojančios automatinio vertimo klaidos („woda perfumowana“ – „kvepiantis vanduo“, „niegazowany“ – „negasy“)
MTFIX = [(re.compile(a, re.I), b) for a, b in ((r"\bkvepiantis vanduo\b|\bkvepiamas vanduo\b|\bvanduo kvepia(mas)?\b", "parfumuotas vanduo"), (r"\benergijos gėrimas\b", "energinis gėrimas"),
         (r"\benergijos gėrimai\b", "energiniai gėrimai"), (r"\bnegasy\b", "negazuotas"), (r"\bpusiau nuolatiniai\b", "pusiau ilgalaikiai"), (r"\bhigieniniai rankšluosčiai\b", "higieniniai paketai"))]


def translate_all(names, budget=9000, vocab=None):
    import time
    import pl_cat
    vocab = vocab or pl_cat.Vocab(names)
    cache = _load(); out = {}
    prep = {n: prepare(n, vocab) for n in dict.fromkeys(names)}
    new = [t for t in dict.fromkeys(p[0] for p in prep.values()) if t and "2|" + t not in cache]
    tr = _argos() if new else None; t0 = time.time(); done = 0; errs = 0; first_err = "" if tr or not new else "vertimo modeliai neįkelti"
    for t in new:
        if not tr or done >= budget or time.time() - t0 > 1500 or (errs >= 5 and not done): break
        try:
            v = _norm(tr(t)); done += 1
            if v: cache["2|" + t] = v
        except Exception as e:
            errs += 1
            if errs == 1:
                first_err = repr(e)[:200]
                import traceback
                tb = traceback.format_exc().strip().splitlines()
                print("   vertimo klaida:", repr(e)[:300]); print("   " + "\n   ".join(tb[-12:]))
                print("::warning::PL pavadinimų vertimas neveikia: " + repr(e)[:200] + " | " + _versions())
    print(f"   vertimai: {done} nauji, {len(new) - done} neišversta, iš viso tekstų {len(set(p[0] for p in prep.values()))}" + (f" ({_versions()})" if errs else ""))
    try:   # sveikatos patikrai (health.py): ar vertimas veikia
        st = HERE.parent / "out"; st.mkdir(exist_ok=True)
        (st / "tr_stats.json").write_text(json.dumps({"new": done, "failed": len(new) - done, "errors": errs or (1 if new and not tr else 0), "err": first_err, "versions": _versions() if errs else ""}), encoding="utf-8")
    except Exception: pass
    keep = {"2|" + p[0] for p in prep.values()}
    CACHE.write_text(json.dumps({k: v for k, v in cache.items() if k in keep}, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    for n, (t, sizes, brands) in prep.items():
        v = cache.get("2|" + t, "")
        if v and re.search(r"\bnr\b", n, re.I): v = re.sub(r"\bne\. ?(?=\d)", "nr. ", v)   # automatinis vertimas „nr. 3“ -> „ne. 3“
        v = pl_dict.choose(t, v if _ok(v) and not _invented(n, v) else "") if t else ""
        for a, b in MTFIX: v = a.sub(b, v)
        out[n] = compose(v or word_gloss(n), sizes, brands)
    return out


_PREP = r"(?:su|iš|be|nuo|ant|prie|už|arba|ir|&)"


def compose(v, sizes, brands):
    """Rodomas vertimas: „vertimas, kiekis · prekės ženklai“. Kai versti nėra ko („Coca-Cola, 2 l“) – tuščia, rodomas pats pavadinimas."""
    v = re.sub(r"\b([^\W\d_]{4,}|\d{3,})(?:\s+\1\b)+", r"\1", re.sub(r"\.{2,}", "", v or ""), flags=re.I)      # „želė želė“
    v = re.sub(r"(?:\s+" + _PREP + r")+(?=\s*(?:[,;]|$))", "", v.strip(), flags=re.I).strip(" ,;:")          # „menkės filė iš“ (toliau buvo vietovardis)
    if not re.search(r"[^\W\d_]{3,}", v): return ""
    bl = list({b.lower(): b for b in reversed(brands)}.values())[::-1]   # „FUNKO … Funko“ – vienas
    b = " ".join([b for b in bl if not any(b.lower() != o.lower() and b.lower() in o.lower() for o in bl)][:3])   # „E.WEDEL“, ne „E.WEDEL WEDEL“
    if b and re.match(r"(?:su|iš|be|nuo|ant)\b", v, re.I): v, b = b + " " + v[0].lower() + v[1:], ""      # „Lupilu Sklep su saldumynais“
    v = pl_dict.units(v[0].upper() + v[1:])
    v = re.sub(r"\s*,(?:\s*,)+", ",", v).rstrip(" ,;:")
    if sizes: v += ", " + " ".join(dict.fromkeys(sizes))
    return v + (" · " + b if b else "")


EN = set("art piece pieces set pack box bag cup fish meat cheese milk sweet red black white green blue pink gold silver dark light soft hard "
         "hot cold new old big small fresh frozen smoked dried juice water bread cake candy toy toys game kids baby men women lady home "
         "garden kitchen glass bottle fig plum pear apple bean beans rice salt oil butter cream".split())   # angliški likučiai („Fig art“)


SUSPECT = ("daržov", "skydliauk", "menas", "tekst", "kalba", "nuorod", "degut", "pelėsi", "moliusk", "keter", "monstr", "išmat", "vadovauj", "austr", "rūkas", "kalėjim", "siurbl", "palmės")


def _invented(src, mt):
    """Automatinis vertimas prisigalvojo: santrumpa didžiosiomis, kurios nėra originale („AK Advento kalendorius“),
    ar liko angliškas žodis („pusiau crinkled“)."""
    low = src.lower()
    # „weather forecast“, „pseudocellata“ – svetimi žodžiai, kurių originale nėra
    if any(re.search(r"[wqx]", w) and w not in low for w in re.findall(r"[^\W\d_]{3,}", mt.lower())): return True
    for w in re.findall(r"[^\W\d_]{2,}", mt):
        if w.isupper() and w.lower() not in low: return True
        if w.lower() in EN and w.lower() not in low: return True
        if re.fullmatch(r"[a-z]{4,}(ed|ing)", w) and w not in low: return True
    # sąvokos, kurias automatinis vertimas dažnai prisigalvoja („šokoladinės daržovės“, „skydliaukės kabanos“, „mangas menas“)
    m = mt.lower(); g = None
    for x in SUSPECT:
        if x in m:
            g = g if g is not None else pl_dict.gloss(low)[0].lower()
            if x not in g: return True
    return False


# „No 160“ – angliškas likutis; „O, Dieve!“ – prisigalvota iš šauktuko
BAD = re.compile(r"#|\bNo\.? ?\d|Dieve|\b(the|of|my|and|with|for|from|all|in|to|is|it|cock|ass|sex)\b", re.I)
def _ok(v):
    """Nepavykęs vertimas (liko angliški žodžiai ar „# … #“) – nerodom, geriau žodyninis paaiškinimas."""
    return bool(v) and not BAD.search(v)
