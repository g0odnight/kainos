"""Lenkiškų prekių pavadinimų vertimas į lietuvių kalbą (kad suprastum, kas tai, ir rastum lietuvišku žodžiu).
Verčiama neprisijungus su Argos Translate (atviro kodo modeliai pl→en→lt), vertimai saugomi pl_lt_cache.json,
todėl kiekvieną dieną verčiami tik nauji pavadinimai. Jei modelių nėra – naudojamas mažas žodynas (bent kategorijai ir paieškai)."""
import json, re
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


def translate_all(names, budget=6000):
    """Grąžina {pavadinimas: vertimas}. Naujų pavadinimų verčiama ne daugiau nei budget per paleidimą."""
    import time
    cache = _load(); out = {}; new = [n for n in dict.fromkeys(names) if n not in cache]
    tr = _argos() if new else None; t0 = time.time(); done = 0
    for n in new:
        if tr and done < budget and time.time() - t0 < 2400:
            try:
                src = n.lower().capitalize() if sum(c.isupper() for c in n) > 0.6 * max(1, sum(c.isalpha() for c in n)) else n
                v = _norm(tr(src)); done += 1
                if v and v.lower() != n.lower(): cache[n] = v; continue
            except Exception: pass
        g = word_gloss(n)
        if g: out[n] = g   # žodynas – necachuojam, kad vėliau būtų išverstas pilnai
    print(f"   vertimai: {done} nauji, iš cache {sum(1 for n in names if n in cache) - done}")
    keep = set(names)
    CACHE.write_text(json.dumps({k: v for k, v in cache.items() if k in keep}, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    return {n: (cache.get(n) if _ok(cache.get(n)) else "") or out.get(n) or word_gloss(n) for n in names}


BAD = re.compile(r"#|\b(the|of|my|and|with|for|from|all|in|to|is|it|cock|ass|sex)\b", re.I)
def _ok(v):
    """Nepavykęs vertimas (liko angliški žodžiai ar „# … #“) – nerodom, geriau žodyninis paaiškinimas."""
    return bool(v) and not BAD.search(v)
