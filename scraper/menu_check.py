"""Tikrina menu.json: formatą, dienos kalorijas ir baltymus, ir ar kiekviena „shop“ prekė randama akcijose
(tas pats atrinkimas kaip programėlės pirkinių sąraše – žr. shopMatch index.html). Paleidimas: python3 scraper/menu_check.py"""
import datetime, json, math, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Eg0 meniu NEDEDAMA: kiauliena, žuvis ir jūros gėrybės, grikiai (taip pat ir menu_ctx.py jų nerodo)
NO = re.compile(r"kiaul|šonin|lašin|kumpi|dešr|sardel|servelat|skiland|žuv|menk|ešer|lašiš|silk|tuno|tunų|tunas|krevet|jūros|jūrų|"
                r"kalmar|midij|austr|lydek|upėtak|skumbr|šprot|karp|ikr|surimi|grik", re.I)
END = "iais|iams|iai|iu|ius|ais|ams|ai|as|is|ys|us|es|os|ems|ui|e|a|o|u|i|y"
PLT = "iuose|uose|iais|iams|ais|ams|omis|emis|oms|ems|iai|ai|ius|us|iu|u|os|es|ys|as|ose|ese|is"


def norm(s):
    s = unicodedata.normalize("NFD", s.lower().replace("dėž.", "dzt."))      # „1 dėž.“ – ne „dez.“ (dezodorantas)
    s = "".join(c for c in s if not ("\u0300" <= c <= "\u036f"))
    return re.sub(r"['’`´]", "", s).replace(",", ".")


# kaip programėlėje (index.html INFL, AMB, SYN, term2): linksniai, sutrumpinimai („višt.“), sinonimai
INFL = ("iosiomis|osiomis|iesiems|iaisiais|aisiais|iuosius|uosius|iosios|osios|iajame|ajame|iajam|ajam|iojoje|ojoje|iojo|ojo|iuju|uju|ioji|oji|iaja|aja|"
        "ieji|asis|ysis|usis|iuose|iomis|uose|iams|iais|imis|omis|emis|umis|ioms|iose|iems|ams|ais|iai|iui|ius|ims|ies|ios|oje|oms|ose|eje|ems|ese|"
        "yje|yse|aus|umi|uje|ums|imi|as|ai|ui|us|is|io|iu|ys|os|es|ei|am|ia|ie|o|a|u|e|i|y")
AMB = {"saus", "sald", "kons", "salt", "virt", "make", "mine", "kald", "liet"}
AB3 = [("ed", "edal"), ("ger", "gerim"), ("pom", "pomidor"), ("kap", "kapsul"), ("mis", "misin"), ("ruk", "rukyt"), ("vyt", "vytint"), ("lyd", "lydyt"), ("kuk", "kukuruz"), ("put", "putoj"), ("mot", "moter"),
       ("vyr", "vyru"), ("vyr", "vyram"), ("vyr", "vyrisk"), ("kn", "knyg"), ("gaz", "gazuot"), ("dz", "dziovint"), ("tep", "tepam"), ("svz", "sviez"), ("sep", "sepet"), ("pad", "padaz"), ("pop", "popier"), ("zal", "zali"), ("rut", "rutul"), ("gel", "geli")]
SYN = [(r"^led(ai|u|ams|us|ais)?$", r"(^|[^a-z])(plomb|eskimo|sorbet|gelat|ledin(iai|is) desert)"),
       (r"^vistien", r"(^|[^a-z])(visciuk|broiler)"), (r"^visciuk", r"(^|[^a-z])(vistien|broiler)"),
       (r"^(malt(a|os|ai|oji|osios)?|fars(as|o|ai|u)?|smulkint(a|os|ai|as|i)?)$", r"(^|[^a-z])(malt|smulkint|fars)"),
       (r"^mes(a|os|ai|oje)$", r"(^|[^a-z])(kiaulien|jautien|vistien|kalakutien|avien|erien|triusien|antien|zasien|versien|fars|visciuk|broiler|kiaul\.|jaut\.|vist\.|kalak\.)"),
       (r"^sauskeln", r"(^|[^a-z])(sausk\.|sauskel)"), (r"^(cipsai|cipsu|cips)$", r"(^|[^a-z])(traskuc|chips)"),
       (r"^traskuc", r"(^|[^a-z])(cips|chips)"), (r"^vand(uo|ens|eni|eniu)$", r"(^|[^a-z])vanden"),
       (r"^sult(ys|ims|is)$", r"(^|[^a-z])sulc(iu|ia)"), (r"^dezodorant", r"(^|[^a-z])(dez\.|dezodor)"), (r"^gelzele$", r"(^|[^a-z])(gel(is|io|iai|\.)|zel(e|es|ei|\.))(?![a-z])"),
       (r"^energin(is|iai|io|iu)$", r"(^|[^a-z])(energijos ger|superenergin)"),
       (r"^(kaciu|kat(es?|ems|ei|inui|inams))$", r"(^|[^a-z])(kat(em|ei|in)|kaci(u|uk))"), (r"^(sunu|suo|sun(ims|iui|iukams))$", r"(^|[^a-z])(sun(ims|iui|iuk)|sunu\b)"),
       (r"^maist(as|o)$", r"(^|[^a-z])(edal|ed\.|pasar)"), (r"^(edal|pasar)(as|o)$", r"(^|[^a-z])(edal|ed\.|pasar|maist)")]


class _Or:
    def __init__(self, *rx): self.rx = rx
    def search(self, s): return next((m for m in (r.search(s) for r in self.rx) if m), None)


def term(w):
    m = len(w) >= 4 and re.match(r"^([a-z0-9]{3,}?)(" + END + r")$", w)
    ab = [w[:k] for k in range(4, len(w))] if len(w) >= 5 and re.fullmatch(r"[a-z]+", w) else []
    ab = [x for x in ab if x not in AMB] + [a for a, b in AB3 if w.startswith(b)]
    abr = ("|(?:" + "|".join(map(re.escape, ab)) + r")\.") if ab else ""
    if not m: r = re.compile(r"(^|[^a-z0-9])(" + re.escape(w) + abr + ")")
    else:
        tail = "(?:" + PLT + ")" if re.match(r"^(iai|ai|ys)$", m.group(2)) else "(?:" + INFL + ")"
        r = re.compile(r"(^|[^a-z0-9])(" + re.escape(m.group(1)) + tail + r"(?![a-z])|" + re.escape(w) + abr + ")")
    sy = next((re.compile(b) for a, b in SYN if re.match(a, w)), None)
    return _Or(r, sy) if sy else r


CNT = re.compile(r"(\d+)\s*(?:x\s*(\d+)\s*)?(vnt|rit|ritin\w*|skalb\w*|tab|tabl\w*|kaps\w*)\.?(?![a-z])")


ROLL = re.compile(r"tualet\w*\.?\s*pop|\bpop\w*\.?\s*ranksl")
WETP = re.compile(r"dregn\w* (tualet|pop)|tualet\w*\.?\s*pop\w*\.?,? dregn")


NONFOOD = {"namai", "vaikai", "kosmetika", "buitine", "augalai", "gyvunai"}


def by_kg(n, s="", c=""):
    """Sveriama prekė, kurios pavadinime – dėžės ar gabalo svoris („8,5kg luz“, „max. 2kg“, „~2,5 kg“, „Apie 1,8–2,5 kg“): kaina yra už 1 kg."""
    if c in NONFOOD: return False
    t = norm(n)
    return bool(re.search(r"(?:\b|kg)luz(em)?(?![a-z])", t) and re.search(r"\d\s*kg", t) or re.search(r"\bmax\.?\s*\d+(\.\d+)?\s*k?g\b|~\s*kg\b|\bapie\s+\d[\d.\s–-]*kg\b|\d\s*[-–]\s*\d+(\.\d+)?\s*kg\b", t)
                or s == "Promo" and re.search(r"~\s*\d+(\.\d+)?\s*k?g\b", t) and "rinkin" not in t)


def unit2(n, p, s="", c="", deal=""):
    """Kaip programėlėje (index.html unit): (kaina už kg/l arba už vienetą, tipas) – „w“ (kg/l) arba „vnt.“/„rit.“/„skalb.“."""
    if p is None: return None
    if by_kg(n, s, c): return p, "w"
    sizes = {re.sub(r"\s", "", x).lower() for x in re.findall(r"\d+(?:[.,]\d+)?\s*(?:kg|g|ml|l)(?![\wąčęėįšųūž])", n, re.I)}
    if len(sizes) >= 3 or re.search(r"rinkinys nr", n, re.I): return None      # keli dydžiai viename pavadinime – kaina už kg neaiški
    # „GRANINI,75 l“ – 0,75 l; „100–150 g, 1 kg“ – gabalėliai, o pakuotė – 1 kg
    dn = re.search(r"(\d+) vnt\. už|kaina už (\d+) vnt", deal or ""); dn = int(dn.group(1) or dn.group(2)) if dn else 0
    if re.search(r"kaina už \d+ vnt", deal or ""): p = p / dn
    t = re.sub(r"\d+\s*[-–]\s*\d+ ?g\b(?=.*\b1 ?kg\b)", "", re.sub(r"(^|[^\d\s])\.(\d{2,3}) ?(l|kg)\b", r"\1 0.\2 \3", norm(n), count=1), count=1)
    per = re.search(r"skalb|sauskel|vystykl|\bpran(ia|ie)?\b|pieluch|chusteczk|\d\s*[-–]\s*\d+(?:\.\d+)?\s*kg", t)
    w = re.search(r"(\d+(?:\.\d+)?)\s*(?:eur|€|zl)\s*/\s*(kg|l)\b", t)
    if w: return float(w.group(1)), "w"
    if not per and (re.search(r"(^|[^0-9])\s*kg\.?$", t) and not re.search(r"\d\s*kg\.?$", t) or re.search(r"\bna ?wage\b|[a-z]na wage\b", t)): return p, "w"
    # „8 pak. × 100 g“, „25 vnt. x 2 g“ – visas svoris (jei kaina ne už vieną tokį vienetą: „2 vnt. už 0,99 €“); „31/40,400g“ – 400 g
    t = re.sub(r"(\d/\d+)\.(\d{3} ?(?:g|ml))\b", r"\1 \2", t)
    m = None if per else re.search(r"(?:(\d+(?:\.\d+)?)\s*(?:(?:vnt|vet|szt|pak|but|skard|rit|kub|maisel\w*)\.?\s*)?(?:[x×]|\bpo\b)\s*(?:\d+(?:\.\d+)?\s*[-–]\s*)?)?(\d+(?:\.\d+)?)\s*(kg|g|ml|l)\b", t)
    if m:
        q = float(m.group(2)) * (float(m.group(1)) if m.group(1) and not (dn and float(m.group(1)) == dn) else 1)
        return (p / q * (1000 if m.group(3) in ("g", "ml") else 1), "w") if q else None
    roll = ROLL.search(t)      # tualetinis popierius: „16 vnt“ – 16 ritinių; drėgnas – lapeliai; „1 rit. (24 vnt.)“ – 24
    if roll and WETP.search(t): return None
    q = 0
    for c in CNT.finditer(t):
        q = int(c.group(1)) * (int(c.group(2)) if c.group(2) else 1)
        if 2 <= q <= 1000: break
    else: return None
    return p / q, "rit." if c.group(3).startswith("rit") or roll and c.group(3) == "vnt" else "skalb." if c.group(3).startswith("skalb") else "vnt."


def unit(n, p, s="", c="", deal=""):
    u = unit2(n, p, s, c, deal)
    return u[0] if u else None


def rows():
    j = json.load(open(ROOT / "prices.json", encoding="utf-8"))
    today = datetime.date.today().isoformat(); out = []
    for a in j["items"]:
        if (a[3] or "l") != "l" or (a[4] and a[4] < today) or a[2] is None: continue
        out.append(dict(s=j["stores"][a[0]], name=a[1], price=a[2], c=j["cats"][a[7]]["id"], old=a[6], deal=a[8] or "",
                        n=norm(a[1] + " " + j["stores"][a[0]]), **dict(zip(("u", "uf"), unit2(a[1], a[2], j["stores"][a[0]], j["cats"][a[7]]["id"], a[8]) or (None, "")))))
    return out


# ---------- parinkimas kaip programėlėje (index.html: PROC, OTHK, wordIn, toks, misfit, shopMatch) ----------
# Kuri prekė tikrai yra tai, ko ieškoma, sprendžiama pagal pavadinimo sandarą; tests/test_app.py tikrina, kad abu variantai sutaptų.
PROC = re.compile(r"(^|[^a-z])(kept|kep\.|rukyt|ruk\.|vytint|keps|marin|mar\.|dziov|dz\.|konserv|kons\.|traskuc|paniru|skonio|sk\.|uzkand|guminuk|saldain|gerim|padaz|sriub|pyrag|sausain|troskin|maltin|desr|salot|pastet|kokteil|desert(?!in)|batonel|putpel|tyrel|sultin|teslo|kump|raugint|slapim|korejiet|savo sult|nulupt|liezuv|kepen|sirdel|skrandel|uztepel|drebuc|garnyr|saltien|kasel|juostel|juostos|sardel|sosis|karpac|kumpel|slegt)")
PROCQ = re.compile(r"^(duon|kiausin|suris|suriai|riesut|pupel|jogurt)")
OTHK = re.compile(r"(^|[^a-z])(gerim(as|ai)|gerim\.|sultys|sulc|nektar|limonad|cola\b|pepsi|gira\b|sriub(a|os)\b|pyrag|keks|bandel|spurg|sausain|sald\.|saldain|guminuk|traskuc|cipsai|padaz|kokteil|desert(?!in)|jogurt|surel|led(ai|as|u|in\w*)\b|plombyr|arbat|sampun|duso|muil|losjon|kremas|zvak|kvap|dvelksm|batonel|sokolad|zefyr|marmelad|vafli|likeri|degtin|trauktin|uogien|dzem|sirup|glotn|tyrel|kos(e|es)\b|ryziai|makaron|pica\b|edal|ed\.|kraikas|sultin|konstruktor|knyga|zaisl|brusket|skrebuc|duonel|duoniuk|kreker|trapuc|riesut|prieskon|sekl|branduol|rugst|aliejus|actas|dazai|misin|desr|pastet|sakel|dekorac|servetel|maisel|valikl|daili|sufle)")
MEATQ = re.compile(r"^(\w+ien(a|os)|mes(a|os)|lasis\w*|menk\w*|upetak\w*|silk\w*|skumbr\w*|tun(as|o|ai)|krevet\w*|karp\w*|visciuk\w*|broiler\w*|zuv\w*|fars\w*)$")
GENOK = re.compile(r"^(mocarel|mozzarel|fet(a|os)$|rikot|ricot|maskarpon|parmigian)")
PETN = re.compile(r"\bkraikas\b|edal|\bed\.|\bdog\b|\bcat\b|(sun|kat|kac)(ims|ems|iukams|iukui)\b|\bsunu\b|\bkaciu\b")
CATQ = [(re.compile(r"^(obuol|kriaus|banan|apelsin|mandarin|citrin|laim|greipfrut|vynuog|brask|aviet|melyn|silauog|gervuog|spanguol|vysn|tresn|slyv|persik|nektarin|abrikos|mang(as|ai|o)$|ananas|granat|kiv(is|iai)|arbuz|melion|avokad|figos|figa|pomidor|agurk|paprik|bulv|mork|burok|svogun|cesnak|porai|poras|salier|kopust|brokol|spinat|cukinij|baklazan|moliug|ridik|petrazol|krap|bazilik|imbier|gryb|pievagryb|voverait|batat|kalafior|smidr|sparag)"), {"vaisiai", "saldyta", "konservai", "augalai"}),
        (re.compile(r"^(\w{4,}ien(a|os)|mes(a|os)|visciuk\w*|broiler\w*|fars\w*)$"), {"mesa", "saldyta", "kulinarija"}),
        (re.compile(r"^(zuv(is|ies|ys)|lasis\w*|menk\w*|silk\w*|upetak\w*|skumbr\w*|tun(as|o|ai)|karp\w*|krevet\w*)$"), {"zuvis", "saldyta", "konservai", "kulinarija"}),
        (re.compile(r"^(kiausin(is|iai)|pienas|sviestas|varske|grietine|kefyras|jogurta(s|i))$"), {"pienas", "saldyta"}, 1)]
NOTQ = [(re.compile(r"^popier(ius|iai)$"), re.compile(r"dregn\w* (tualet|pop)|pop\w*\.?,? dregn")), (re.compile(r"^pupel"), re.compile(r"kav(os|a)\b")),
        (re.compile(r"^kukuruz"), re.compile(r"spragin|traskuc|lazdel|rutuliuk")),
        (re.compile(r"^arbat"), re.compile(r"\bsalt|\bsalat|ice tea|nestea|xixo|fuze|\bgaz|gaiv|\d ?(ml|l)\b")),
        (re.compile(r"^kava$"), re.compile(r"\bsalt|gerim|\d ?(ml|l)\b")),
        (re.compile(r"^drusk"), re.compile(r"voni|technin|indaplov|kelia|barstom|traskuc|kreker|pretzel")),
        (re.compile(r"^(jaut|kalakut|vist)ien"), re.compile(r"kiaulien")),
        (re.compile(r"^cukr"), re.compile(r"pudra|vanilin|pyrag|keks")),
        (re.compile(r"^pien(as|o)$"), re.compile(r"sokolad|kunui|veid|plauk")),
        (re.compile(r"^zel(e|es)$"), re.compile(r"plauk|skalb|duso")),
        (re.compile(r"^sviest"), re.compile(r"kunui|kakav\w* sviest")),
        (re.compile(r"^aliej"), re.compile(r"varikl|plauk|kunui|ricin|duso|barzd|masaz|vonios|nagu|kvap|aromat")),
        (re.compile(r"^tofu$"), re.compile(r"kraik")),
        (re.compile(r"^makaron"), re.compile(r"greit|momentin|mivina|instant")),
        (re.compile(r"^(banan|brask|aviet|vysn|mang|apelsin|spanguol|slyv|obuol|citrin|datul)"), re.compile(r"sokolad|guminuk")),
        (re.compile(r"^(grik|ryz)"), re.compile(r"\bsu (vist|jaut|kiaul|kalak|darz|gryb|mes)")),
        (re.compile(r"^med(us|aus)$"), re.compile(r"dirbtin")),
        (re.compile(r"^krevet"), re.compile(r"surimi|krabu")),
        (re.compile(r"^vand(uo|ens)$"), re.compile(r"tualetin|parfum|perfum|kvap|veid|burnos|micel|odekolon")),
        (re.compile(r"^baterij"), re.compile(r"fejerverk|romen|petard|maisytuv|suvi|pyro")),
        (re.compile(r"^paprik"), re.compile(r"idar|\bmalt|prieskon"))]
IVD = {"asis": "as", "ysis": "ys", "usis": "us", "ioji": "ia", "oji": "a", "ieji": "i", "iosios": "ios", "osios": "os"}
QFIX = [(r"\b([a-z]{3,}?)(asis|ysis|usis|ioji|oji|ieji|iosios|osios)\b", lambda m: m.group(1) + IVD[m.group(2)]), (r"([a-ząčęėįšųūžł]{2,})-(?=[a-ząčęėįšųūžł]{2,})", r"\1 "), (r"\briesutu sviest\w*", "riesutu kremas"), (r"\bavizini\w* dribsn\w*|\bdribsn\w* avizini\w*", "aviz dribsniai"), (r"\b(riesut\w* )?kesju( riesut\w*)?\b", "anakardziai"),
        (r"^kola$|\bkoka kola\b", "cola"), (r"\bdus(o|ui) (gel(is|io|iai|i)|zel(e|es))\b", "duso gelzele"), (r"\benergetin", "energin"), (r"\bparmezan\w*", "parmigiano")]
def qfix(s):
    for a, b in QFIX: s = re.sub(a, b, s)
    return s


VAR = {"as": "as|ai", "ai": "as|ai|us|ys", "is": "is|iai|ys", "iai": "is|iai|ys|ius|us", "ys": "ys|iai|is", "us": "us|ai|iai", "a": "a|os", "os": "a|os",
       "e": "e|es", "es": "e|es", "uo": "uo|enys", "enys": "uo|enys"}
FOODC = {"vaisiai", "mesa", "zuvis", "pienas", "duona", "kulinarija", "konditerija", "saldyta", "saldumynai", "uzkandziai", "bakaleja", "konservai", "kava", "gerimai", "alkoholis"}


# būdvardis ar dalyvis po daiktavardžio („Bulvės sveriamos“) – ta pati prekė
ADJN = re.compile(r"([yiau]nt|uot|yt|aut|irt|ust|ūst|ėt|elt|ept|upt|okl|išk|[aio]m)(a|os)[,;.)]*$|osios[,;.)]*$|"
                  r"^(raudon|gelton|balt|juod|žali|šviesi|tamsi|saldži|švieži|didel|maž|jaun|stambi|smulki|kiet|minkšt|naujos)(a|os|ės|ė)?[,;.)]*$")


class Toks:
    """Pavadinimo žodžiai ir jų požymiai (skyryba, didžiosios raidės) – kaip programėlės toks()."""
    def __init__(self, name):
        W = [x for x in re.split(r"[\s/&+–-]+", re.sub(r"([^\W\d_][.,;:])(?=\w)", r"\1 ", name)) if any(c.isalnum() for c in x)][:24]
        isup = lambda x: (lambda y: len(y) > 1 and y == y.upper())("".join(c for c in x if c.isalpha()))
        self.W = W; self.w = [re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", norm(x).replace("ł", "l")) for x in W]
        self.end = [x[-1] in ",;:)" for x in W]; self.dot = [bool(re.search(r"\.[,;]?$", x)) for x in W]
        self.low = [x[0].islower() for x in W]; self.up = [isup(x) for x in W]; self.caps = isup(name)

    def su(self, i):
        for k in range(i - 1, max(-1, i - 6), -1):
            if self.w[k] in ("su", "be"): return True
            if self.end[k] and not self.dot[k]: return False
        return False

    def sk(self, i):
        return any(re.match(r"(skoni(o|u)|kvapo|aromato)$", self.w[k]) or re.match(r"sk(on)?$", self.w[k]) and self.dot[k] for k in range(i + 1, min(len(self.w), i + 7)))

    def noun(self, k):
        if k >= len(self.w) or not self.low[k]: return False
        if self.dot[k] and not re.match(r"(sver|fas|plaut|sald|vnt|iv|kl|pak|dz)$", self.w[k]): return True
        x = self.W[k]
        return bool(re.search(r"(([^a]|^)is|as|ys|us|a|ė|ai|os|ės|uo|ūs)[,;.)]*$", x)) and not ADJN.search(x) and self.w[k] not in ("arba", "ar")


SZ = re.compile(r"(\d+\s*[x×]\s*)?\d+(?:[.,]\d+)?(?:\s*[–-]\s*\d+(?:[.,]\d+)?)?\s*(kg|g|ml|l|vnt\.?|rit\.?|pak\.?)(?![\wąčęėįšųūž])", re.I)


def phrase(name, old=0):
    """Stebimos prekės frazė (programėlės pjo): pavadinimo pradžia be kiekių; old – senasis variantas jau išsaugotoms frazėms."""
    def seg(x):
        b = norm(re.sub(r"\d+([.,]\d+)?\s*%?" if old else r"\S*\d\S*", " ", SZ.sub(" ", x)))
        L = re.sub(r"[^a-z0-9\s-]", " ", b if old else b.replace("ł", "l")).split()
        return [w for w in (L if old else [w.strip("-") for w in L]) if len(w) > 1]
    a = seg(name.split(",")[0] or name)
    return seg(name) if not old and len(a) == 1 and re.search(r"(u|enos|io|aus)$", a[0]) else a


def word_in(T, w, t, last):
    m = re.match(r"([a-z0-9]{3,}?)(iai|enys|ai|as|is|ys|us|uo|os|es|a|e)$", w) if len(w) >= 4 else None
    rx = re.compile("^" + (re.escape(m.group(1)) + "(?:" + VAR[m.group(2)] + ")" if m else re.escape(w)) + "$"); best = (9, -1)
    am = None if last else re.match(r"([a-z0-9]{3,}?)(ios|ias|ia|as|us|ys|is|os|es|a|e|i)$", w)
    for i, x in enumerate(T.w):
        v = 9
        if x == w or rx.match(x) or am and re.match(re.escape(am.group(1)) + r"(asis|ysis|usis|i?oji|ieji|i?osios|i?ojo|i?uju)$", x):
            v = 0
            if last:
                if re.search(r"(os|es)$", x) and not T.caps and not T.end[i] and T.noun(i + 1): v = 2
                if re.search(r"[aes]$", x) and not re.search(r"(as|is|us|ys)$", x) and (T.su(i) and (T.caps or not T.up[i]) or T.sk(i)): v = 5
                if x != w and T.up[i] and not T.caps and any(not u for u in T.up[:i]) and not MEATQ.search(w): v = 50
        elif t.search(" " + x + ("." if T.dot[i] else "")):
            sy = isinstance(t, _Or) and not t.rx[0].search(" " + x)
            v = 5 if T.su(i) else .15 if T.dot[i] and w.startswith(x) else 0 if sy and not re.match(r"(sult|vand)", w) else 2
        if v < best[0]: best = (v, i)
        if not v: break
    return best


def misfit(r, q):
    """0 – tikrai ta prekė; 20 ir daugiau – kita prekė, kurioje žodis tik paminėtas."""
    tr = (r.get("tr") or "").split(" · ")[0]; a = _misfit(r, q, tr or r["name"])
    return min(a, _misfit(r, q, r["name"])) if tr and a >= 20 else a


def _misfit(r, q, name):
    T = r.setdefault("_t", {}).get(name) or r["_t"].setdefault(name, Toks(name)); W, t = q["W"], q["t"]
    raw = norm(r.get("tr") or r["name"]); sc, at, up = 0.0, 99, False
    for k, w in enumerate(W):
        if k > q["h"]: break      # „lietiniai su varške“: po „su“ einantys žodžiai tik tikslina
        if not w: continue
        last = k == q["h"]; v, i = word_in(T, w, t[k], last)
        if v == 9: sc += 20 if last else 6; continue
        if v == 2 and last and r["price"] is None and re.search(r"([aeio]ms|ui|ai|ei)$", T.w[i]): v = 0      # grupinė nuolaida: „Kavai LAVAZZA“
        at = min(at, i)
        if T.up[i] and T.w[i] == w and not (i and T.up[i - 1] and T.w[i - 1] not in W): up = True
        if v >= 5: sc += v * 4 if last else 4
        elif v == 2: sc += 1 if not last else .4 if (MEATQ.search(w) or GENOK.search(w)) and re.search(r"(os|es|ies|u)$", T.w[i]) else 20
        else:
            sc += v
            if v == .15 and last and not q["oth"] and OTHK.search(raw): sc += 20
        if i > 7: sc += 2
    if not q["oth"] and not up and at < 99 and OTHK.search(" ".join(x + ("." if T.dot[i] else "") for i, x in enumerate(T.w[:at]))): sc += 20
    for w in W:
        for a, b in NOTQ:
            if a.search(w) and not b.search(q["s"]) and b.search(raw): sc += 20
    if q["cat"] and r["c"] not in q["cat"]: sc += 1 if r["c"] == "kita" else 20
    if not q["pet"] and (q["cat"] or at > 0) and (r["c"] == "gyvunai" or PETN.search(raw)): sc += 20
    if r["c"] == "vaikai": sc += 3
    if raw.startswith("knyga ") and "knyg" not in q["s"]: sc += 200
    if not q["proc"] and (q["cat"] or PROCQ.search(q["s"])) and PROC.search(raw): sc += 1.5
    # stebima frazė – pavadinimo pradžia: tai ta pati prekė, kad ir kaip sudėtingai ji parašyta
    if sc >= 20 and len(W) > 1 and any((re.sub(r"[ -]+", " ", re.sub(*QFIX[0], " ".join(phrase(r["name"], k)))) + " ").startswith(re.sub(r"[ -]+", " ", q["s"]) + " ") for k in (0, 1)): return 0
    return sc


# pagrindinis žodis – paskutinis („apelsinų sultys“), o atvirkščiai parašytose frazėse – pirmas („sultys apelsinų“, „kava malta“, „kremas veidui“)
ADJQ = re.compile(r"(isk|uot|[iyu]nt|yt|aut|irt|elt|ept|upt|ust)(as|a|i|os)$|[^a]in(is|e|iai|es)$|^(raudon|balt|juod|gelton|zali?|rud|tamsi?|sviesi?|saldz?i?|rugs(ci)?|"
                  r"karc?t?i?|astri?|sviezi?|didel|didzi|maz|stambi?|smulki?|jaun|lies|riebi?|kiet|minkst|malt|aitri?)(as|a|i|os|us|iai|es|e|is)$")
NOUNIN = re.compile(r"^(krutin|sonin|sprandin|nugarin|mentin|kepsnin|lazdin|paplotin)")
AGR = [(re.compile(a), re.compile(b)) for a, b in ((r"(as|is|ys|us)$", r"(as|is|us)$"), (r"(ai|us|ys)$", r"(i|us)$"), (r"(a|e)$", r"(a|e)$"), (r"(os|es|ys)$", r"(os|es)$"))]


# parduotuvės vardas frazėje („pienas rimi“) tik atrenka parduotuvę
STW = re.compile(r"(maxima|rimi|lidl|iki|norfa|promo|silas|vynoteka|aibe|kubas|koops|gulbele|gruste|biedronka|kaufland|dino|polomarket|aldi|rossmann|action)$")


def headw(W, h):
    adj = lambda x: bool(ADJQ.search(x)) and not NOUNIN.match(x)
    while h > 0 and not W[h]: h -= 1
    while h > 0:
        j = h - 1
        while j > 0 and not W[j]: j -= 1
        w, p = W[h], W[j]
        if len(p) < 3 or re.match(r"(kat|kac|sun|gyvun|pauks|papug|ziurken)", w): break
        if (w.endswith("ti") or len(w) > 4 and re.search(r"(ui|[aeio]ms)$", w) or adj(w) and any(a.search(p) and b.search(w) for a, b in AGR)
                or len(w) > 3 and not adj(p) and (re.search(r"[^fu]u$", w) and not re.search(r"(u|o|os|es|aus)$", p) or w.endswith("ienos") and not re.search(r"(u|io)$", p))): h = j
        else: break
    return h


def mkq(q0):
    """Ieškoma frazė, paruošta palyginimui: žodžiai, pagrindinis žodis, skyrius, kuriame tokia prekė turi būti."""
    s = qfix(norm(q0))
    A = s.split(); W = [re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", w.replace("ł", "l")) for w in A]
    if any(w and not STW.match(w) for w in W): W = ["" if STW.match(w) else w for w in W]
    hs = next((i for i, w in enumerate(W) if i and w in ("su", "be")), 0); h = headw(W, hs - 1 if hs else len(W) - 1)
    oth, proc = bool(OTHK.search(s)), bool(PROC.search(s)); cat = None
    if not oth and not proc:
        for n, (a, c, *one) in enumerate(CATQ):
            if not (one and len(W) > 1) and any(a.search(w) and (k == h if not n else not (k and W[k - 1] in ("su", "be"))) for k, w in enumerate(W)): cat = c; break
    return {"s": s, "W": W, "t": [term(w) for w in A], "h": h, "oth": oth, "proc": proc, "cat": cat,
            "pet": bool(re.search(r"kat(e|in|ems)|kac(iu|ei)|suni(ms|ui)|\bsunu\b|gyvun|kraik|edal|papug", s))}


def shop_match(q0, R):
    """Pigiausia tinkama prekė kiekvienoje parduotuvėje: ({parduotuvė: prekė}, lygis); lygis 0 – tikrai ta, 1 – sutrumpinta ar perdirbta. None – nėra."""
    q = mkq(q0)
    if not q["t"]: return None
    c = [r for r in R if all(x.search(r["n"]) for x in q["t"])]
    if not c: return None
    sc = [(misfit(r, q), r) for r in c]; best = min(x for x, _ in sc)
    if best >= 20: return None
    c = [r for x, r in sc if x <= best + .5]
    cc = {}
    for r in c: cc[r["c"]] = cc.get(r["c"], 0) + 1
    dom = "vaisiai" if cc.get("vaisiai", 0) >= len(c) * .15 and cc.get("vaisiai") and not q["proc"] else max(cc, key=cc.get)
    c = [r for r in c if r["c"] == dom]
    wu = [r for r in c if r["u"]]; allu = bool(wu) and len(wu) >= 0.6 * len(c)
    if allu:   # lyginama tik to paties tipo kiekiai (kg/l kartu, vienetai atskirai)
        fc = {}
        for r in wu: fc[r["uf"]] = fc.get(r["uf"], 0) + 1
        F = max(fc, key=fc.get); c = [r for r in wu if r["uf"] == F]
    val = (lambda r: r["u"]) if allu else (lambda r: r["price"])
    by = {}
    for r in c:
        if r["s"] not in by or val(r) < val(by[r["s"]]): by[r["s"]] = r
    vs = sorted(val(r) for r in by.values())
    if len(vs) >= 3:
        # „10 kg“ šokoladas už 12,94 € – klaidingas kiekis pavadinime (didelė pakuotė, o už kg 5 kartus pigiau nei kitur)
        md = vs[len(vs) // 2]; by = {k: r for k, r in by.items() if val(r) <= md * 3 and not (allu and re.search(r"\dkg|\d kg", norm(r["name"])) and r["price"] / r["u"] >= 5 and r["u"] * 5 < md)}
    return by, 0 if best < 1 else 1


RECIPE = ("t", "name", "kcal", "p", "ing", "how", "buy")
TYPES = ("Pusryčiai", "Pietūs", "Vakarienė", "Užkandis")
ALT_MIN = {"Pusryčiai": 3, "Pietūs": 2, "Vakarienė": 4, "Užkandis": 2}


def resolve(m):
    """Dienų patiekalai su išspręstais likučiais (kaip programėlėje be pakeitimų)."""
    out = []
    for di, d in enumerate(m.get("days", [])):
        day = []
        for x in d.get("meals", []):
            if x.get("left"):
                pd = out[di - 1] if di else []
                dn = next((y for y in pd if y.get("t") == "Vakarienė"), None)
                if dn and dn.get("batch"):
                    x = {"t": x["t"], "name": dn["name"] + " – likutis", "kcal": dn.get("kcal", 0), "p": dn.get("p", 0), "buy": [], "_lo": 1}
                else:
                    x = {"t": x["t"], "name": "?", "kcal": 0, "p": 0, "buy": [], "_bad": 1}
            day.append(x)
        out.append(day)
    return out


def agg(meals):
    o = {}
    for x in meals:
        if x.get("fixed"): continue
        for b in x.get("buy", []):
            k = norm(b["q"]); e = o.setdefault(k, {"q": b["q"], "n": 0.0})
            e["n"] += float(b.get("n") or 0)
    for e in o.values(): e["n"] = max(1, math.ceil(round(e["n"] - 0.05, 2)))
    return list(o.values())


def main():
    m = json.load(open(ROOT / "menu.json", encoding="utf-8"))
    err, warn = [], []
    v2 = m.get("v", 1) >= 2
    for k in ("week", "to", "title", "days", "created") + (("alt",) if v2 else ("shop",)):
        if k not in m: err.append(f"trūksta „{k}“")
    w0 = datetime.date.fromisoformat(m["week"])
    if len(m.get("days", [])) != 7: warn.append(f"dienų {len(m.get('days', []))}, turėtų būti 7")
    tk, tp = m.get("target", {}).get("kcal", 2000), m.get("target", {}).get("p", 130)
    print(f"{m.get('title')}  ({m['week']} – {m.get('to')})")
    days = resolve(m) if v2 else [d.get("meals", []) for d in m.get("days", [])]
    for i, d in enumerate(m.get("days", [])):
        if d.get("date") != (w0 + datetime.timedelta(days=i)).isoformat(): err.append(f"{d.get('date')}: neteisinga data (turi būti {(w0 + datetime.timedelta(days=i)).isoformat()})")
        ms = days[i]
        kcal = sum(x.get("kcal") or 0 for x in ms); p = sum(x.get("p") or 0 for x in ms)
        fest = any(x.get("fixed") or re.search(r"šventin", x.get("name", ""), re.I) for x in ms)
        flag = "" if fest else ("  ← mažai/daug kcal" if abs(kcal - tk) > 250 else "") + ("  ← mažai baltymų" if p < tp - 10 else "")
        print(f"  {d.get('date')} {d.get('name', ''):<14} {kcal:>5} kcal {p:>4} g baltymų{flag}")
        for x, raw in zip(ms, d.get("meals", [])):
            if x.get("_bad"): err.append(f"{d.get('date')} pietūs „left“, bet vakar nebuvo vakarienės su \"batch\": true")
            if raw.get("left") or raw.get("fixed"): continue
            for k in (RECIPE if v2 else RECIPE[:-1]):
                if k not in raw: err.append(f"{d.get('date')} {raw.get('name', '?')}: trūksta „{k}“")
            if raw.get("t") not in TYPES: err.append(f"{d.get('date')} {raw.get('name', '?')}: „t“ turi būti vienas iš {TYPES}")
        if flag: warn.append(f"{d.get('date')}: {kcal} kcal, {p} g baltymų (tikslas ~{tk} kcal, ≥{tp} g)")
    alt = m.get("alt", []) if v2 else []
    if v2:
        cnt = {t: sum(1 for a in alt if a.get("t") == t) for t in TYPES}
        print("\nAlternatyvūs receptai:", ", ".join(f"{t} {c}" for t, c in cnt.items()))
        for t, n in ALT_MIN.items():
            if cnt.get(t, 0) < n: warn.append(f"alternatyvų „{t}“ tik {cnt.get(t, 0)} (reikia bent {n})")
        week_names = {x.get("name") for d in m.get("days", []) for x in d.get("meals", [])}
        for a in alt:
            for k in RECIPE:
                if k not in a: err.append(f"alternatyva {a.get('name', '?')}: trūksta „{k}“")
            if a.get("t") not in TYPES: err.append(f"alternatyva {a.get('name', '?')}: „t“ turi būti vienas iš {TYPES}")
            if a.get("t") == "Vakarienė" and not a.get("batch"): warn.append(f"alternatyva „{a.get('name')}“ – vakarienė be \"batch\" (kitą dieną pietūs be likučio)")
            if a.get("name") in week_names: warn.append(f"alternatyva „{a.get('name')}“ jau yra meniu")
            print(f"  {a.get('t', '?'):<10} {a.get('kcal', 0):>4} kcal {a.get('p', 0):>3} g  {a.get('name')}")
    allm = [x for d in m.get("days", []) for x in d.get("meals", [])] + alt
    for x in allm:
        f = NO.search((x.get("name") or "") + " " + (x.get("ing") or ""))
        if f: err.append(f"„{x.get('name')}“: draudžiamas produktas („{f.group(0)}“) – be kiaulienos, žuvies ir grikių")
    shop = agg([x for d in days for x in d]) if v2 else m.get("shop", [])
    qs = {norm(b["q"]): b["q"] for x in allm for b in x.get("buy", [])} if v2 else {}
    for it in shop + [{"q": e} for e in m.get("extra", [])] + [{"q": q} for q in qs.values()]:
        f = NO.search(it.get("q") or "")
        if f: err.append(f"pirkinys „{it.get('q')}“: draudžiamas produktas („{f.group(0)}“)")
    R = rows(); print("\nPirkinių sąrašas savaitei (pigiausia parduotuvėse):")
    stores = {}
    for it in shop:
        q, n = it.get("q", ""), it.get("n", 1)
        res = shop_match(q, R)
        if not res: err.append(f"„{q}“ – akcijose nerasta (pakeisk žodžius arba perkelk į „extra“)"); print(f"  ✗ {q}: NERASTA"); continue
        by, tier = res
        bad = [r["name"] for r in by.values() if NO.search(r["name"])]
        if bad: warn.append(f"„{q}“ randa ir draudžiamų prekių: {bad[0]} – patikslink žodžius")
        b = sorted(by.values(), key=lambda r: r["price"])
        top = ", ".join(f"{r['s']} {r['price']:.2f} € ({r['name'][:45]})" for r in b[:3])
        print(f"  {'✓' if tier == 0 else '~'} {n}× {q}: {top}")
        if tier: warn.append(f"„{q}“ – tikslaus atitikmens pavadinimo pradžioje nėra (tier {tier}); patikrink ar tinka: {b[0]['name']}")
        for s, r in by.items(): stores.setdefault(s, [0, 0]); stores[s][0] += 1; stores[s][1] += r["price"] * n
    N = len(shop)
    if stores:
        print("\nParduotuvės (rasta / suma):", ", ".join(f"{s} {v[0]}/{N} {v[1]:.2f} €" for s, v in sorted(stores.items(), key=lambda x: (-x[1][0], x[1][1]))))
    extra_q = [q for k, q in qs.items() if k not in {norm(x["q"]) for x in shop}]
    if extra_q:
        print("\nTik alternatyvų pirkiniai:")
        for q in extra_q:
            res = shop_match(q, R)
            if not res: err.append(f"„{q}“ (alternatyvoje) – akcijose nerasta"); print(f"  ✗ {q}: NERASTA"); continue
            b = sorted(res[0].values(), key=lambda r: r["price"])
            print(f"  {'✓' if res[1] == 0 else '~'} {q}: " + ", ".join(f"{r['s']} {r['price']:.2f} € ({r['name'][:45]})" for r in b[:3]))
            if res[1]: warn.append(f"„{q}“ – tikslaus atitikmens nėra (tier {res[1]}); patikrink: {b[0]['name']}")
    for w in warn: print("ĮSPĖJIMAS:", w)
    for e in err: print("KLAIDA:", e)
    if err: sys.exit(1)
    print("\nGerai." if not warn else "\nKlaidų nėra (peržiūrėk įspėjimus).")


if __name__ == "__main__":
    main()
