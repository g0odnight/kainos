"""Lenkų → lietuvių prekių žodynas (žodžio pradžia → vertimas).
Naudojamas: 1) patikrinti automatinį vertimą (ar išverstas pagrindinis žodis – „Napój“ turi virsti „gėrimu“, ne „kanapių sėklomis“);
2) kai automatinis vertimas netinka – verčiama žodis po žodžio (aiškiau nei klaidingas „sklandus“ vertimas).
Raktas su „=“ gale – tik tikslus žodis. Ilgesni raktai tikrinami pirmiau.
Papildymai iš scraper/pl_extra.json (pildoma peržiūrėjus naujų prekių vertimus, žr. scraper/tr_review.py)."""
import json, pathlib, re

PHRASES = {
    "woda toaletowa": "tualetinis vanduo", "woda perfumowana": "parfumuotas vanduo", "woda kolońska": "odekolonas",
    "żel pod prysznic": "dušo želė", "pod prysznic": "dušo", "patyczki zapachowe": "aromatinės lazdelės", "patyczki higieniczne": "ausų krapštukai", "pasta do zębów": "dantų pasta", "szczoteczka do zębów": "dantų šepetėlis",
    "szczoteczki do zębów": "dantų šepetėliai", "nić dentystyczna": "dantų siūlas", "płyn do płukania jamy ustnej": "burnos skalavimo skystis",
    "jamy ustnej": "burnos", "płyn do płukania": "skalbinių minkštiklis", "płyn do prania": "skalbimo skystis", "żel do prania": "skalbimo gelis",
    "kapsułki do prania": "skalbimo kapsulės", "proszek do prania": "skalbimo milteliai", "płyn do naczyń": "indų ploviklis",
    "do zmywarki": "indaplovei", "tabletki do zmywarki": "indaplovių tabletės", "płyn do wc": "WC valiklis", "płyn uniwersalny": "universalus valiklis",
    "papier toaletowy": "tualetinis popierius", "ręcznik papierowy": "popieriniai rankšluosčiai", "ręczniki papierowe": "popieriniai rankšluosčiai",
    "ręczniki kuchenne": "virtuviniai rankšluosčiai", "worki na śmieci": "šiukšlių maišai", "odświeżacz powietrza": "oro gaiviklis",
    "różne rodzaje": "įvairių rūšių", "różne wzory": "įvairių raštų", "różne kolory": "įvairių spalvų", "do wyboru": "pasirinktinai",
    "w zestawie": "rinkinyje", "na wagę": "sveriami", "o smaku": "skonio", "bez kości": "be kaulų", "ze skórą": "su oda", "bez skóry": "be odos",
    "kalendarz adwentowy": "advento kalendorius", "gwiazda betlejemska": "puansetija", "suplement diety": "maisto papildas",
    "zimne ognie": "žiežirbos (Bengalijos ugnelės)", "boże narodzenie": "Kalėdos", "świętego mikołaja": "Kalėdų Senelio", "święty mikołaj": "Kalėdų Senelis",
    "dla kota": "katėms", "dla kotów": "katėms", "dla psa": "šunims", "dla psów": "šunims", "dla dzieci": "vaikams", "dla kobiet": "moterims",
    "dla mężczyzn": "vyrams", "dla niemowląt": "kūdikiams", "dla dorosłych": "suaugusiems", "dla dziewczynek": "mergaitėms", "dla chłopców": "berniukams",
    "do twarzy": "veido", "do ciała": "kūno", "do rąk": "rankų", "do stóp": "pėdų", "do włosów": "plaukų", "do ust": "lūpų", "do paznokci": "nagų",
    "do demakijażu": "makiažo valymo", "do golenia": "skutimosi", "po goleniu": "po skutimosi", "do kąpieli": "vonios", "do higieny intymnej": "intymiai higienai",
    "pod oczy": "paakių", "na noc": "naktinis", "na dzień": "dieninis", "do pieczenia": "kepimui", "do smażenia": "kepimui", "do gotowania": "virimui",
    "do kawy": "kavai", "do herbaty": "arbatai", "do wina": "vynui", "do mięsa": "mėsai", "do ciasta": "tešlai", "do sałatek": "salotoms", "do kuchni": "virtuvei",
    "w czekoladzie": "šokolade", "w sosie": "padaže", "w oleju": "aliejuje", "w occie": "acte", "w galarecie": "drebučiuose", "w puszce": "skardinėje",
    "w kulce": "rutulinis", "w sztyfcie": "pieštukinis", "w sprayu": "purškiamas", "w płynie": "skystas", "w proszku": "miltelių", "w plastrach": "griežinėliais",
    "w kostce": "kubeliais", "z kością": "su kaulu", "z nadzieniem": "su įdaru", "po grecku": "graikiškai", "po kaszubsku": "kašubiškai",
    "kurczak zagrodowy": "laisvai augintas viščiukas", "filet z piersi": "krūtinėlės filė", "pierś z kurczaka": "vištienos krūtinėlė",
    "udo z kurczaka": "vištienos šlaunelė", "mięso mielone": "malta mėsa", "owoce morza": "jūros gėrybės", "paluszki rybne": "žuvies piršteliai",
    "ptasie mleczko": "„Ptasie Mleczko“ (zefyriniai saldainiai)", "masa krówkowa": "karamelinė masė", "masa makowa": "aguonų masė",
    "bułka tarta": "džiūvėsėliai", "płatki śniadaniowe": "pusryčių dribsniai", "płatki owsiane": "avižiniai dribsniai", "płatki kukurydziane": "kukurūzų dribsniai",
    "mleko zagęszczone": "sutirštintas pienas", "ser żółty": "fermentinis sūris", "ser pleśniowy": "pelėsinis sūris", "serek homogenizowany": "homogenizuotas sūrelis",
    "serek wiejski": "grūdėta varškė", "twaróg półtłusty": "pusriebė varškė", "śmietana": "grietinė", "kwaśna śmietana": "rūgščioji grietinė",
    "ser topiony": "lydytas sūris", "masło ekstra": "sviestas „Extra“", "olej rzepakowy": "rapsų aliejus", "oliwa z oliwek": "alyvuogių aliejus",
    "wody mineralnej": "mineralinio vandens", "woda mineralna": "mineralinis vanduo", "woda źródlana": "šaltinio vanduo", "napój gazowany": "gazuotas gėrimas",
    "napój niegazowany": "negazuotas gėrimas", "napój energetyczny": "energinis gėrimas", "kawa mielona": "malta kava", "kawa ziarnista": "kavos pupelės",
    "kawa rozpuszczalna": "tirpi kava", "herbata ekspresowa": "arbata maišeliuose", "sok jabłkowy": "obuolių sultys", "sok pomarańczowy": "apelsinų sultys",
    "frytki": "bulvytės fri", "lody": "ledai", "pierogi ruskie": "virtiniai su bulvėmis ir varške", "ćwikła z chrzanem": "burokėliai su krienais",
    "ogórki kiszone": "rauginti agurkai", "ogórki konserwowe": "marinuoti agurkai", "kapusta kiszona": "rauginti kopūstai",
    "karma sucha": "sausas pašaras", "sucha karma": "sausas pašaras", "mokra karma": "drėgnas pašaras", "karma mokra": "drėgnas pašaras",
    "pełnoporcjowa": "visavertis", "wyrzutnia": "fejerverkų baterija", "efekt kolorowych": "spalvotų efektas",
    "zdalnie sterowany": "nuotoliniu būdu valdomas", "zdalnie sterowane": "nuotoliniu būdu valdomi", "gra planszowa": "stalo žaidimas",
    "gra karciana": "kortų žaidimas", "gra logiczna": "loginis žaidimas", "zestaw kreatywny": "kūrybinis rinkinys", "piasek kinetyczny": "kinetinis smėlis",
    "lampki choinkowe": "eglutės lemputės", "łańcuch świetlny": "lempučių girlianda", "oświetlenie świąteczne": "kalėdinis apšvietimas",
    "sztuczna choinka": "dirbtinė eglutė", "choinka sztuczna": "dirbtinė eglutė", "bombki choinkowe": "eglutės žaisliukai",
    "kuchnia dla dzieci": "vaikiška virtuvėlė", "skarpety damskie": "moteriškos kojinės", "skarpety męskie": "vyriškos kojinės",
    "z możliwością ponownego uzupełnienia": "papildomas", "wielokrotnego użytku": "daugkartinis", "ze stali nierdzewnej": "iš nerūdijančio plieno",
    "stali nierdzewnej": "nerūdijančio plieno", "na baterie": "su baterijomis", "na sernik": "sūrio pyragui", "na pieczeń": "kepsniui",
    "wolno gotowane": "lėtai virta", "pakowane próżniowo": "vakuuminėje pakuotėje", "pakowana próżniowo": "vakuuminėje pakuotėje",
}

WORDS = {
    # bendri, mažieji
    "z=": "su", "ze=": "su", "i=": "ir", "lub=": "arba", "oraz=": "ir", "bez=": "be", "od=": "nuo", "do=": "", "dla=": "", "na=": "", "w=": "", "we=": "",
    "o=": "", "po=": "", "pod=": "", "za=": "", "przy=": "", "a=": "", "nr=": "nr.", "szt=": "vnt.", "opak=": "pak.", "poj=": "talpa", "wym=": "matmenys",
    "rozm=": "dydis", "śr=": "skersm.", "dł=": "ilgis", "wys=": "aukštis", "wiek=": "amžius", "lat=": "m.", "cm=": "cm", "ml=": "ml", "tł=": "riebumas",
    "max=": "max", "mini=": "mini", "maxi=": "maxi", "xxl=": "XXL", "mix=": "mix", "mega=": "mega", "extra=": "extra", "ekstra=": "ekstra",
    "premium=": "premium", "classic=": "classic", "gold=": "gold", "light=": "light", "zero=": "zero", "fresh=": "fresh", "original=": "original",
    "unisex=": "unisex", "men=": "vyrams", "women=": "moterims", "hot=": "hot", "the=": "", "of=": "", "and=": "&", "for=": "", "la=": "", "de=": "",
    "różn": "įvairūs", "rodzaj": "rūšys", "wzor": "raštai", "wzór": "raštas", "kolor": "spalvos", "warian": "variantai", "wybor": "pasirinkimas",
    "wszystkie": "visi", "wszystkich": "visų", "każd": "kiekvienas", "nowy=": "naujas", "nowa=": "nauja", "duż": "didelis", "mał": "mažas",
    "zestaw": "rinkinys", "komplet": "komplektas", "akcesori": "priedai", "element": "elementai", "sztuk": "vnt.", "paczk": "pakuotė", "opakowan": "pakuotė",
    "pudełk": "dėžutė", "pudełek": "dėžučių", "puszk": "skardinė", "butelk": "butelis", "słoik": "stiklainis", "torb": "krepšys", "torebk": "maišelis",
    "karton": "kartonas", "worek": "maišas", "worki": "maišai", "paka=": "pakuotė", "pak=": "pak.", "box=": "dėžutė", "luzem": "biri", "porcj": "porcija",
    "prezent": "dovanų", "upominkow": "dovanų", "okolicznościow": "progai", "świąteczn": "kalėdinis", "bożonarodzeniow": "kalėdinis", "święta": "šventės",
    "zimow": "žieminis", "sylwestrow": "Naujųjų metų", "noworoczn": "naujametinis", "mikołaj": "Kalėdų Senelis", "renifer": "šiaurės elnias",
    "bałwan": "senis besmegenis", "anioł": "angelas", "gwiazd": "žvaigždė", "śnieżyn": "snaigė", "śnieżn": "sniego", "choink": "eglutė", "bombk": "eglutės žaisliukas",
    "świerk": "eglė", "jodła": "kėnis", "sosna": "pušis", "poinsecj": "puansetija", "storczyk": "orchidėja", "bukiet": "puokštė", "kwiat": "gėlės",
    "roślin": "augalas", "doniczk": "vazonas", "donic": "vazonas", "róża": "rožė", "róż=": "skaistalai", "stokrotk": "ramunėlės", "piwoni": "bijūnų",
    # maistas
    "mleko": "pienas", "mleka": "pieno", "mleczn": "pieno", "mleczko": "pienelis", "masło": "sviestas", "masła": "sviesto", "maślan": "sviestinis",
    "ser=": "sūris", "sery=": "sūriai", "sera=": "sūrio", "serem": "su sūriu", "serek": "sūrelis", "serkiem": "su sūreliu", "serki": "sūreliai",
    "twaróg": "varškė", "twarożek": "varškės sūrelis", "jogurt": "jogurtas", "kefir": "kefyras", "maślank": "pasukos", "śmietan": "grietinėlė",
    "skyr": "skyras", "jaja": "kiaušiniai", "jajk": "kiaušinis", "jajeczn": "kiaušinių", "margaryn": "margarinas", "mozzarell": "mocarela",
    "mascarpone": "maskarponė", "camembert": "kamamberas", "gouda": "gauda", "parmez": "parmezanas", "feta": "feta", "halloumi": "halumis",
    "homogenizowan": "homogenizuotas", "półtłust": "pusriebis", "tłust": "riebus", "chud": "liesas", "pleśniow": "pelėsinis", "topion": "lydytas",
    "żółt": "geltonas", "biał": "baltas", "czarn": "juodas", "czerwon": "raudonas", "zielon": "žalias", "złot": "auksinis", "srebrn": "sidabrinis",
    "różow": "rožinis", "niebiesk": "mėlynas", "pomarańczow": "apelsinų", "fiolet": "violetinis", "brązow": "rudas", "kolorow": "spalvotas",
    "chleb": "duona", "bułk": "bandelė", "bułecz": "bandelės", "bagiet": "batonas", "rogal": "ragelis", "croissant": "kruasanas", "tortill": "tortilija",
    "graham": "grahamo", "pieczyw": "pyragaičiai", "ziarn": "grūdų", "orkisz": "speltos", "żytni": "ruginis", "pszenn": "kvietinis", "razow": "rupių miltų",
    "ciasto": "pyragas", "ciasta": "pyrago", "ciast": "pyragas", "ciacho": "pyragaitis", "sernik": "sūrio pyragas", "makowiec": "aguonų vyniotinis",
    "piernik": "meduolis", "pierniczk": "meduoliai", "babk": "keksas", "keks": "keksas", "tort": "tortas", "pączk": "spurgos", "drożdżówk": "mielinė bandelė",
    "muffin": "keksiukas", "babeczk": "keksiukai", "rolad": "vyniotinis", "panettone": "panetonė", "sękacz": "šakotis", "strucl": "vyniotinis",
    "kremówk": "kreminis pyragaitis", "beza": "morengas", "bezy": "morengai", "pinsa": "pinsa", "wafl": "vafliai", "wafel": "vaflis", "wafelk": "vafliukai",
    "ciastk": "sausainiai", "ciastecz": "sausainiai", "herbatnik": "sausainiai", "biszkopt": "biskvitas", "krakers": "krekeriai",
    "czekolad": "šokoladas", "czekoladow": "šokoladinis", "czekoladk": "šokoladukai", "cukierk": "saldainiai", "pralin": "praliné saldainiai",
    "bombonier": "saldainių dėžutė", "baton": "batonėlis", "żelk": "guminukai", "lizak": "ledinukai", "landrynk": "ledinukai", "krówk": "karvutės (saldainiai)",
    "karmel": "karamelė", "marcepan": "marcipanas", "chałw": "chalva", "draż": "dražė", "trufl": "triufeliai", "nadzieni": "įdaras", "nadz": "įdaru",
    "lukrowan": "glaistytas", "polew": "glajus", "kakao": "kakava", "kakaow": "kakavos", "orzech": "riešutai", "orzeszk": "riešutai", "laskow": "lazdyno",
    "migdał": "migdolai", "pistacj": "pistacijos", "nerkow": "anakardžiai", "ziemne": "žemės", "ziemn": "žemės", "pestk": "sėklos", "słonecznik": "saulėgrąžos",
    "rodzynk": "razinos", "daktyl": "datulės", "suszon": "džiovinti", "bakali": "džiovinti vaisiai ir riešutai", "kandyz": "cukruoti",
    "chips": "traškučiai", "chrupk": "traškučiai", "prażynk": "traškučiai", "paluszk": "lazdelės", "popcorn": "spragėsiai", "precl": "riestainiai",
    "solon": "sūdyti", "sól=": "druska", "sol=": "druska", "soli=": "druskos", "solą": "su druska", "pieprz": "pipirai", "przypraw": "prieskoniai",
    "cukier": "cukrus", "cukru": "cukraus", "cukrow": "cukraus", "miód": "medus", "miodu": "medaus", "dżem": "uogienė", "powidł": "povidla",
    "konfitur": "konfitiūras", "mąka": "miltai", "mąki": "miltų", "mak=": "aguonos", "makow": "aguonų", "drożdż": "mielės", "budyń": "pudingas",
    "kisiel": "kisielius", "galaretk": "želė", "wanili": "vanilė", "waniliow": "vanilinis", "cynamon": "cinamonas", "imbir": "imbieras",
    "makaron": "makaronai", "spaghetti": "spagečiai", "penne": "penne", "tortellini": "tortelinai", "tortelloni": "tortelonai", "durum": "kietųjų kviečių",
    "ryż": "ryžiai", "ryżem": "su ryžiais", "kasz": "kruopos", "kaszk": "košelė", "płatki": "dribsniai", "musli": "musli", "granol": "granola",
    "olej": "aliejus", "oleju": "aliejaus", "oliw": "alyvuogių aliejus", "oliwk": "alyvuogės", "ocet": "actas", "sos=": "padažas", "sosie": "padaže",
    "sosem": "su padažu", "ketchup": "kečupas", "majonez": "majonezas", "musztard": "garstyčios", "chrzan": "krienai", "ćwikł": "burokėliai su krienais",
    "koncentrat": "koncentratas", "przecier": "tyrė", "passat": "pomidorų tyrė", "pesto": "pesto", "kiszon": "rauginti", "konserwow": "konservuoti",
    "marynowan": "marinuoti", "groszek": "žirneliai", "fasol": "pupelės", "fasolk": "šparaginės pupelės", "ciecierzyc": "avinžirniai", "soczewic": "lęšiai",
    "kukurydz": "kukurūzai", "złocist": "auksinė",
    "zupa": "sriuba", "zupy": "sriubos", "barszcz": "barščiai", "żurek": "raugintų miltų sriuba (žurek)", "rosół": "sultinys", "krupnik": "kruopų sriuba",
    "bigos": "troškinti kopūstai su mėsa (bigos)", "flaki": "flakai (skrandžio sriuba)", "gołąbk": "balandėliai", "pierog": "virtiniai (pierogi)",
    "uszk": "ausytės (mažieji virtiniai)", "kopytk": "bulviniai kukuliai", "klusk": "kukuliai", "naleśnik": "blynai", "krokiet": "kroketai",
    "pasztecik": "pyragėliai", "lasagne": "lazanija", "danie": "patiekalas", "dania": "patiekalai", "sushi": "suši", "hummus": "humusas",
    "surówk": "salotos", "sałatk": "salotos", "nudl": "greitai paruošiami makaronai", "zapiekank": "apkepas", "pizza": "pica", "pizz": "pica",
    "frytk": "bulvytės fri", "ziemniaczan": "bulvių", "purée": "tyrė", "puree": "tyrė",
    "mięs": "mėsa", "mięso": "mėsa", "mięsem": "su mėsa", "wieprz": "kiaulienos", "wołow": "jautienos", "wołowin": "jautiena", "cielęc": "veršienos",
    "jagnię": "ėriena", "kurczak": "vištiena", "kurczaka": "vištienos", "kurczakiem": "su vištiena", "drob": "paukštienos", "drób": "paukštiena",
    "indyk": "kalakutiena", "indyka": "kalakutienos", "kaczk": "antiena", "kaczka": "antis", "gęś": "žąsis", "gęsi": "žąsies", "perliczk": "patarška",
    "pierś": "krūtinėlė", "piersi": "krūtinėlės", "udo": "šlaunelė", "uda": "šlaunelės", "udk": "šlaunelės", "podudzi": "blauzdelės",
    "skrzyd": "sparneliai", "noga=": "koja", "tuszk": "skerdena", "filet": "filė", "polędwic": "nugarinė", "polędwiczk": "išpjova", "schab": "nugarinė",
    "karków": "sprandinė", "karkówk": "sprandinė", "karku": "sprandinės", "łopatk": "mentė", "boczek": "šoninė", "boczk": "šoninė", "żeberk": "šonkauliukai",
    "golonk": "kojos (golonka)", "szynk": "kumpis", "szynki": "kumpio", "kiełbas": "dešra", "kiełb": "dešra", "kiełbask": "dešrelės", "parówk": "dešrelės",
    "frankfurter": "frankfurto dešrelės", "kabanos": "kabanosai (vytintos dešrelės)", "salami": "saliamis", "pasztet": "paštetas", "pasztetow": "paštetinė",
    "wątrob": "kepenys", "wątróbk": "kepenėlės", "serca": "širdelės", "żołąd": "skilvelis", "mielon": "malta", "kotlet": "kotletas", "stek": "kepsnys",
    "pieczeń": "kepsnys", "rostbef": "rostbifas", "wędlin": "mėsos gaminiai", "wędzon": "rūkytas", "wędzarni": "rūkyklos", "wędzeni": "rūkymo",
    "salceson": "skilandis (salceson)", "kaszank": "vėdarai (kaszanka)", "mortadel": "mortadela", "baleron": "rūkyta sprandinė", "słonin": "lašiniai",
    "smalec": "taukai", "sznycel": "šnicelis", "gulasz": "guliašas", "paski": "juostelės", "plastr": "griežinėliai", "kostk": "kubeliai",
    "krakowsk": "krokuviškė", "śląsk": "sileziškė", "żywieck": "Žyviecko", "myśliwsk": "medžiotojų", "sopock": "sopotiška", "podwawelsk": "podvavelio",
    "głogowsk": "glogovo", "kielecki": "kielcų", "eksportow": "eksportinė", "biała=": "balta", "surow": "žalias", "gotowan": "virtas", "pieczon": "keptas",
    "parzon": "plikytas", "smażon": "keptas", "duszon": "troškintas", "panierowan": "panieruotas", "faszerowan": "įdarytas", "rolowan": "vyniotas",
    "ryba": "žuvis", "ryby": "žuvys", "rybn": "žuvies", "łoso": "lašiša", "łososia": "lašišos", "łososiow": "lašišos", "karp": "karpis", "karpia": "karpio",
    "śledź": "silkė", "śledzi": "silkės", "śledziow": "silkių", "dorsz": "menkė", "dorsza": "menkės", "mintaj": "polakas", "morszczuk": "jūrų lydeka",
    "pstrąg": "upėtakis", "makrel": "skumbrė", "tuńczyk": "tunas", "szprot": "šprotai", "sardyn": "sardinės", "sandacz": "sterkas", "szczupak": "lydeka",
    "krewet": "krevetės", "kalmar": "kalmarai", "małż": "midijos", "surimi": "krabų lazdelės", "matjas": "matjes silkė", "matias": "matjes silkė",
    "atlantyck": "Atlanto", "bałtyck": "Baltijos", "tęczow": "vaivorykštinis", "koreczk": "suktinukai",
    "ziemniak": "bulvės", "ziemniaczk": "bulvytės", "kartof": "bulvės", "marchew": "morkos", "marchewk": "morkos", "cebul": "svogūnai", "czosn": "česnakai",
    "czosnkow": "česnakinis", "pomidor": "pomidorai", "pomidorow": "pomidorų", "ogór": "agurkai", "korniszon": "kornišonai", "papryk": "paprika",
    "kapust": "kopūstai", "kapustą": "su kopūstais", "brokuł": "brokoliai", "kalafior": "žiedinis kopūstas", "sałat": "salotos", "rukol": "rukola",
    "szpinak": "špinatai", "pieczark": "pievagrybiai", "grzyb": "grybai", "grzybami": "su grybais", "grzybow": "grybų", "podgrzyb": "baravykai",
    "borowik": "baravykai", "kurk": "voveraitės", "burak": "burokėliai", "seler": "salierai", "pietruszk": "petražolės", "koper": "krapai",
    "cukini": "cukinija", "bakłażan": "baklažanas", "dyni": "moliūgas", "dynia": "moliūgas", "rzodkiew": "ridikėliai", "warzyw": "daržovės",
    "warzywn": "daržovių", "owoc": "vaisiai", "owocow": "vaisių", "jabłk": "obuoliai", "jabłko": "obuolys", "jabłkow": "obuolių", "jabłkiem": "su obuoliais",
    "banan": "bananai", "mandaryn": "mandarinai", "pomarańcz": "apelsinai", "cytryn": "citrinos", "cytrynow": "citrinų", "limonk": "žaliosios citrinos",
    "grejpfrut": "greipfrutai", "winogron": "vynuogės", "gruszk": "kriaušės", "śliwk": "slyvos", "śliwką": "su slyvomis", "brzoskwin": "persikai",
    "nektaryn": "nektarinai", "morel": "abrikosai", "kiwi": "kiviai", "mango": "mangai", "ananas": "ananasai", "awokado": "avokadai", "granat": "granatai",
    "arbuz": "arbūzas", "melon": "melionas", "truskaw": "braškės", "malin": "avietės", "borówk": "mėlynės", "jagod": "uogos", "żurawin": "spanguolės",
    "porzeczk": "serbentai", "wiśni": "vyšnios", "wiśnia": "vyšnia", "czereśn": "trešnės", "kaki": "persimonai", "figa": "figa", "figi": "figos",
    "kokos": "kokosas", "pitaj": "pitaja", "deserow": "desertinis", "deserowe": "desertiniai",
    "kawa": "kava", "kawy": "kavos", "espresso": "espresso", "cappuccino": "kapučinas", "latte": "latte", "rozpuszczaln": "tirpi", "mielon=": "malta",
    "mielona": "malta", "ziarnist": "pupelės", "herbat": "arbata", "herbatk": "arbatėlė", "ekspresow": "maišeliuose", "ziołow": "žolelių",
    "napój": "gėrimas", "napoj": "gėrimas", "napoje": "gėrimai", "woda=": "vanduo", "wody=": "vanduo", "sok=": "sultys", "soki=": "sultys", "soku=": "sulčių",
    "nektar": "nektaras", "syrop": "sirupas", "mus=": "tyrelė", "mięt": "mėtos", "musy=": "tyrelės", "gazowan": "gazuotas", "niegazowan": "negazuotas", "mineraln": "mineralinis",
    "źródlan": "šaltinio", "energetyczn": "energinis", "izoton": "izotoninis", "oranżad": "limonadas", "lemoniad": "limonadas", "kompot": "kompotas",
    "piwo": "alus", "piwa": "alaus", "wino": "vynas", "wina": "vyno", "wódk": "degtinė", "whisky=": "viskis", "whiskey=": "viskis", "likier": "likeris", "nalewk": "trauktinė",
    "szampan": "šampanas", "prosecco": "prosecco", "cydr": "sidras",
    "lody": "ledai", "lodów": "ledų", "rożek": "ledai kūgelyje", "rożk": "ledų kūgeliai", "mrożon": "šaldytas", "mrożona": "šaldyta", "mrożone": "šaldyti",
    "familijn": "šeimos dydžio", "rodzinn": "šeimos", "tradycyjn": "tradicinis", "domow": "naminis", "wiejsk": "kaimiškas", "polsk": "lenkiškas",
    "włosk": "itališkas", "francusk": "prancūziškas", "grecki": "graikiškas", "śwież": "šviežias", "naturaln": "natūralus", "klasyczn": "klasikinis",
    "kremow": "kreminis", "delikatn": "švelnus", "pikantn": "aštrus", "ostr": "aštrus", "słodk": "saldus", "kwaśn": "rūgštus", "lekk": "lengvas",
    "chrupiąc": "traškus", "kruch": "trapus", "miękk": "minkštas", "twardy": "kietas", "jasn": "šviesus", "ciemn": "tamsus", "pełnoziarn": "viso grūdo",
    "bezglutenow": "be glitimo", "wegańsk": "veganiškas", "wegetariańsk": "vegetariškas", "probiotyczn": "probiotinis", "proteinow": "baltyminis",
    "białk": "baltymai", "witamin": "vitaminai", "smak": "skonis", "smaku": "skonio", "smaki": "skoniai", "zapach": "kvapas", "zapachu": "kvapo",
    "zapachow": "kvapnus", "korzenn": "prieskoninis", "śmietankow": "grietinėlės", "truskawkow": "braškių", "malinow": "aviečių", "wiśniow": "vyšnių",
    "orzechow": "riešutų", "karmelow": "karamelinis", "miętow": "mėtų", "kokosow": "kokosų",
    # kosmetika, higiena
    "perfum": "kvepalai", "perfumowan": "parfumuotas", "toaletow": "tualetinis", "dezodorant": "dezodorantas", "antyperspirant": "antiperspirantas",
    "szampon": "šampūnas", "odżywk": "kondicionierius", "żel=": "gelis", "żelu": "gelio", "krem=": "kremas", "kremy": "kremai", "balsam": "balzamas",
    "serum": "serumas", "maseczk": "kaukė", "maska": "kaukė", "maski": "kaukės", "tonik": "tonikas", "peeling": "šveitiklis", "mydło": "muilas",
    "mydła": "muilo", "olejek": "aliejus", "olejkiem": "su aliejumi", "mgiełk": "dulksna", "pianka": "putos", "płyn=": "skystis", "płynie": "skystas",
    "spray": "purškiklis", "sprayu": "purškiamas", "sztyft": "pieštukinis", "kulk": "rutulinis", "tusz=": "tušas", "tusza=": "skerdena", "rzęs": "blakstienų", "brwi": "antakių",
    "powiek": "vokų", "cieni": "šešėliai", "cień": "šešėliai", "podkład": "makiažo pagrindas", "puder": "pudra", "róż=": "skaistalai", "bronzer": "bronzantas",
    "rozświetlacz": "švytėjimo suteikiantis produktas", "korektor": "maskuoklis", "konturówk": "kontūro pieštukas", "kredk": "pieštukas",
    "pomadk": "lūpų dažai", "szmink": "lūpų dažai", "błyszczyk": "lūpų blizgis", "lakier": "lakas", "paznokci": "nagų", "eyeliner": "akių apvadas",
    "baza=": "bazė", "primer": "bazė", "makijaż": "makiažo", "demakijaż": "makiažo valymo", "twarz": "veido", "twarzy": "veido", "ciała": "kūno",
    "ciało": "kūnas", "rąk": "rankų", "dłoni": "delnų", "stóp": "pėdų", "włos": "plaukų", "włosów": "plaukų", "ust=": "lūpų", "oczu": "akių", "oczy": "akys",
    "skór": "odos", "skóry": "odos", "farba": "dažai", "farb": "dažai", "rozjaśniacz": "šviesiklis", "amoniak": "amoniako", "trwał": "ilgalaikis",
    "nawilżaj": "drėkinamasis", "odżywcz": "maitinamasis", "regenerując": "atkuriamasis", "matując": "matinamasis", "wygładzaj": "glotninamasis",
    "przeciwzmarszczk": "nuo raukšlių", "wydłużaj": "ilginamasis", "pogrubiaj": "storinamasis", "wodoodporn": "atsparus vandeniui", "kryjąc": "dengiamasis",
    "matow": "matinis", "utrwalaj": "fiksuojamasis", "wybielaj": "balinamasis", "antybakteryjn": "antibakterinis", "higieniczn": "higieninis",
    "intymn": "intymus", "podpask": "higieniniai paketai", "wkładk": "įklotai", "tampon": "tamponai", "pieluch": "sauskelnės", "pieluszk": "sauskelnės",
    "chusteczk": "servetėlės", "nawilżan": "drėgnos", "patyczk": "ausų krapštukai", "płatki kosmetyczne": "kosmetiniai diskeliai", "golen": "skutimosi",
    "maszynk": "skustuvas", "maszynki": "skustuvai", "ostrz": "peiliukai", "szczoteczk": "šepetėlis", "zęb": "dantų", "zębów": "dantų", "pasta=": "pasta",
    "kosmetyk": "kosmetika", "kosmetyczn": "kosmetinis", "kosmetyczk": "kosmetinė", "kąpiel": "vonios", "kule do kąpieli": "vonios burbulai",
    "gąbk": "kempinė", "męsk": "vyriškas", "męski": "vyriškas", "mężczyzn": "vyrų", "damsk": "moteriškas", "kobiet": "moterų", "dziecięc": "vaikiškas",
    "dziewczęc": "mergaitiškas", "chłopięc": "berniukiškas", "suplement": "papildas",
    # buitis
    "pran": "skalbimo", "płukan": "skalavimo", "naczyń": "indų", "zmywark": "indaplovės", "kapsułk": "kapsulės", "tabletk": "tabletės", "proszek": "milteliai",
    "proszku": "miltelių", "odplamiacz": "dėmių valiklis", "odświeżacz": "gaiviklis", "powietrza": "oro", "uniwersaln": "universalus", "czyszcz": "valymo",
    "podłóg": "grindų", "papier": "popierius", "papierow": "popierinis", "ręcznik": "rankšluostis", "ręczniki": "rankšluosčiai", "serwetk": "servetėlės",
    "folia": "plėvelė", "aluminiow": "aliuminio", "ściereczk": "šluostės", "ścierk": "šluostės", "mop=": "šluota", "wkład": "įdėklas", "wkłady": "įdėklai",
    "kurz": "dulkių", "kurzu": "dulkių", "tkanin": "audinių",
    # gyvūnai
    "karma": "pašaras", "karmy": "pašaro", "kota=": "katėms", "kotów": "katėms", "psa=": "šunims", "psów": "šunims", "kotek": "kačiukas", "przysmak": "skanėstai",
    "żwirek": "kraikas", "saszetk": "maišeliuose", "dorosł": "suaugusiems", "pupil": "augintiniui",
    # namai, drabužiai, technika
    "kubek": "puodelis", "kubki": "puodeliai", "talerz": "lėkštė", "talerzyk": "lėkštutės", "misk": "dubenėlis", "miseczk": "dubenėlis", "salaterk": "salotinė",
    "półmisek": "lėkštė patiekti", "patera": "padėklas", "szklank": "stiklinė", "kieliszek": "taurė", "kieliszki": "taurės", "dzbanek": "ąsotis",
    "filiżank": "puodelis", "garnek": "puodas", "garnki": "puodai", "garnków": "puodų", "patelni": "keptuvė", "rondel": "puodelis", "tortownic": "torto forma",
    "forma=": "forma", "blacha": "skarda", "naczyni": "indai", "naczynie": "indas", "pojemnik": "indelis", "pojemników": "indelių", "pokrywk": "dangtis",
    "deska": "lentelė", "nóż": "peilis", "noże": "peiliai", "sztućc": "stalo įrankiai", "łyżk": "šaukštas", "widelc": "šakutė", "szpatułk": "mentelė",
    "tarka": "tarka", "mikser": "mikseris", "blender": "trintuvas", "robot": "virtuvinis kombainas", "rozdrabniacz": "smulkintuvas", "ekspres": "kavos aparatas",
    "czajnik": "virdulys", "toster": "skrudintuvas", "frytkownic": "gruzdintuvė", "gofrownic": "vaflinė", "opiekacz": "sumuštinių keptuvė",
    "suszark": "džiovintuvas", "odkurzacz": "dulkių siurblys", "żelazk": "lygintuvas", "termometr": "termometras", "waga": "svarstyklės", "wag=": "svarstyklės",
    "lamp": "lempa", "lampk": "lemputės", "lampion": "žibintas", "oświetlen": "apšvietimas", "świetln": "šviečiantis", "świecąc": "šviečiantis", "led=": "LED",
    "diod": "diodų", "bateri": "baterijos", "akumulator": "akumuliatorius", "akumulatorow": "akumuliatorinis", "ładowar": "kroviklis", "kabel": "kabelis",
    "głośnik": "garsiakalbis", "słuchawk": "ausinės", "bluetooth": "bluetooth", "bezprzewodow": "belaidis", "elektryczn": "elektrinis", "elektroniczn": "elektroninis",
    "inteligentn": "išmanusis", "zegar": "laikrodis", "radio": "radijas", "kamer": "kamera", "konsol": "konsolė", "kontroler": "pultelis", "tablet": "planšetė",
    "poduszk": "pagalvė", "kołdr": "antklodė", "pościel": "patalynė", "koc=": "pledas", "koce": "pledai", "obrus": "staltiesė", "dywan": "kilimas",
    "zasłon": "užuolaida", "świec": "žvakė", "świeczk": "žvakutė", "podgrzewacz": "arbatinės žvakutės", "znicz": "kapų žvakė", "girland": "girlianda",
    "zawieszk": "pakabukas", "kokard": "kaspinas", "dekorac": "dekoracija", "dekoracyjn": "dekoratyvinis", "ozdob": "puošmena", "figurk": "figūrėlė",
    "szopk": "prakartėlė", "stroik": "kalėdinė kompozicija", "wieniec": "vainikas", "kompozycj": "kompozicija", "sopel": "varveklis", "dyfuzor": "difuzorius",
    "skarpet": "kojinės", "skarpetki": "kojinės", "rajstop": "pėdkelnės", "piżam": "pižama", "bokserk": "bokseriai", "majtk": "kelnaitės",
    "biustonosz": "liemenėlė", "koszul": "marškiniai", "bluz": "džemperis", "sweter": "megztinis", "spodni": "kelnės", "legginsy": "tamprės",
    "dresow": "sportinis", "kurtk": "striukė", "czapk": "kepurė", "szalik": "šalikas", "rękawic": "pirštinės", "rękawiczk": "pirštinės", "kapci": "šlepetės",
    "buty": "batai", "śniegowc": "žieminiai batai", "kalosz": "guminiai batai", "klapki": "šlepetės", "plecak": "kuprinė", "walizk": "lagaminas",
    "portfel": "piniginė", "parasol": "skėtis", "kaszkiet": "kepurė su snapeliu", "bawełn": "medvilnė", "bawełnian": "medvilninis", "wełn": "vilna",
    "polar": "flisas", "ocieplan": "šiltintas", "flanelow": "flanelinis", "rozmiar": "dydis", "narzędz": "įrankiai", "wkrętar": "suktuvas",
    "wiertar": "grąžtas", "wierteł": "grąžtų", "bitów": "antgalių", "szlifier": "šlifuoklis", "piła": "pjūklas", "klucz": "raktas", "kluczy": "raktų",
    "młot": "plaktukas", "udarow": "smūginis", "nasadow": "galviniai", "stojak": "stovas", "wieszak": "pakaba", "kosz": "krepšys", "organizer": "dėklas",
    "drewnian": "medinis", "metalow": "metalinis", "szklan": "stiklinis", "ceramiczn": "keraminis", "porcelanow": "porcelianinis", "żeliwn": "ketinis",
    "emaliowan": "emaliuotas", "silikonow": "silikoninis", "stalow": "plieninis", "plastikow": "plastikinis", "skórzan": "odinis", "termiczn": "terminis",
    "żaroodporn": "karščiui atsparus", "nierdzewn": "nerūdijantis", "składan": "sulankstomas", "wisząc": "kabantis", "masażer": "masažuoklis",
    "masażu": "masažo", "długopis": "tušinukas", "zeszyt": "sąsiuvinis", "flamast": "flomasteriai", "marker": "žymekliai", "klej": "klijai",
    "nożyczk": "žirklės", "grill": "kepsninė", "sanki": "rogutės", "wiadro": "kibiras", "lusterk": "veidrodėlis", "ramk": "rėmelis",
    "fotel": "kėdė", "nakładk": "užvalkalas", "samochodow": "automobilio", "karnet": "abonementas",
    # vaikai, žaislai
    "zabawk": "žaislas", "zabawki": "žaislai", "zabawkow": "žaislinis", "zabawy": "žaidimo", "klock": "kaladėlės", "lalk": "lėlė", "lalek": "lėlių",
    "bobas": "lėlė kūdikis", "syrenk": "undinėlė", "maskotk": "minkštas žaislas", "pluszak": "pliušinis žaislas", "pluszow": "pliušinis",
    "puzzle": "dėlionė", "układank": "dėlionė", "gra=": "žaidimas", "gry=": "žaidimai", "gier": "žaidimų", "planszow": "stalo", "karcian": "kortų",
    "logiczn": "loginis", "edukacyjn": "lavinamasis", "interaktywn": "interaktyvus", "sensoryczn": "sensorinis", "kreatywn": "kūrybinis",
    "tworzeni": "kūrimo", "rysowan": "piešimo", "malowan": "spalvinimo", "kolorowank": "spalvinimo knygelė", "naklejk": "lipdukai", "książk": "knyga",
    "książeczk": "knygelė", "bajk": "pasaka", "samochód": "automobilis", "samochodzik": "automobiliukas", "samochodzików": "automobiliukų", "auta=": "automobiliai",
    "autek": "automobiliukų", "pojazd": "transporto priemonė", "ciężarówk": "sunkvežimis", "traktor": "traktorius", "koparka": "ekskavatorius",
    "dźwig": "kranas", "helikopter": "sraigtasparnis", "samolot": "lėktuvas", "statek": "laivas", "pociąg": "traukinys", "kolejk": "geležinkelis",
    "kolejow": "geležinkelio", "tor=": "trasa", "wyścigow": "lenktyninis", "strażack": "gaisrinė", "policyjn": "policijos", "budowlan": "statybinis",
    "sterowan": "valdomas", "zdalnie": "nuotoliniu būdu", "domek": "namelis", "kuchnia": "virtuvėlė", "dinozaur": "dinozauras", "jednoroż": "vienaragis",
    "kapibar": "kapibara", "miś": "meškiukas", "piłk": "kamuolys", "brelok": "raktų pakabukas", "breloczek": "raktų pakabukas", "squishy": "minkštukas",
    "konstruktor": "konstruktorius", "projektor": "projektorius", "mikroskop": "mikroskopas", "tablica": "lenta", "grzechotk": "barškučiai",
    "niemowl": "kūdikių", "maluszk": "mažyliams", "kalendarz": "kalendorius", "adwentow": "advento", "niespodziank": "staigmena",
    "kolekcjonersk": "kolekcinis", "figurek": "figūrėlių", "kart=": "kortos", "karty": "kortos", "jedzenie": "maistas", "kreatywny": "kūrybinis",
    "fajerwerk": "fejerverkai", "petard": "petardos", "rakiet": "raketos", "komet": "kometų", "palmy": "palmės", "wierzby": "gluosnio",
    "ognie": "ugnys", "efekt": "efektas", "strzał": "šūvių",
}

# ---- papildymai (2026-12): dažni žodžiai, kurių žodyne trūko (dėl jų automatinis vertimas likdavo nepatikrintas) ----
WORDS.update({
    "luz=": "sveriami", "luzem=": "sveriami", "tarty=": "tarkuotas", "tarta=": "pyragas", "dzieci=": "vaikų", "dziecka=": "vaiko", "prysznic": "dušo",
    "wyrzutni": "saliutų baterija", "półtrwał": "pusiau ilgalaikis", "pary=": "poros", "par=": "porų", "para=": "pora", "mycia=": "plovimo",
    "pieczenia=": "kepimo", "dzień=": "diena", "dnia=": "dienos", "noc=": "naktis", "nocy=": "nakties", "kości=": "kaulų", "kość=": "kaulas",
    "suchar": "džiūvėsiai", "such": "sausas", "kształ": "formos", "sztyf": "pieštukas", "gramów=": "gramų", "mieszank": "mišinys",
    "przeciw": "nuo", "wadze=": "svorio", "przechowywan": "laikymo", "sowa=": "pelėda", "sowy=": "pelėdos", "ptasie=": "paukščių", "ptak": "paukštis",
    "szczotk": "šepetys", "płacht": "lakštinis", "kuchenn": "virtuvinis", "opask": "juosta", "satynow": "satininis", "pszenic": "kviečių",
    "pakowania=": "pakavimo", "pakowan": "supakuotas", "życia=": "gyvenimo", "prasowan": "presuotas", "płat=": "filė", "płaty=": "filė",
    "próżniow": "vakuume", "rolek=": "ritinėlių", "rolki=": "ritinėliai", "rolka=": "ritinėlis", "śniadaniow": "pusryčių", "długopis": "tušinukas",
    "dług": "ilgas", "przekąsk": "užkandžiai", "szybk": "greitas", "szyb=": "langų", "szyby=": "langų", "niegaz": "negazuotas", "wstążk": "kaspinas",
    "uzupełnien": "papildymui", "wrażliw": "jautriai", "oddychając": "kvėpuojantis", "palet": "paletė", "stylizacj": "formavimo", "migocząc": "mirgantis",
    "mata=": "kilimėlis", "maty=": "kilimėliai", "pastylk": "pastilės", "serii=": "serijos", "seria=": "serija", "model": "modelis", "masa=": "masė",
    "fabryk": "fabrikas", "betlejemsk": "Betliejaus", "żywnoś": "maistas", "cukrem=": "cukrumi", "pingwin": "pingvinas", "napęd": "pavara",
    "palenia=": "degimo", "wibrator": "vibratorius", "sojow": "sojų", "blond=": "šviesus", "puszce=": "skardinėje", "bezpestkow": "besėklės",
    "deser": "desertas", "magiczn": "magiškas", "połów": "puselės", "zimne=": "šaltos", "ręczn": "rankinis", "pędzel": "teptukas", "smażen": "kepimo",
    "stali=": "plieno", "stal=": "plienas", "powerbank": "išorinė baterija", "liściast": "lapinė", "energetyzując": "energinis", "energetyczn": "energinis",
    "magnetyczn": "magnetinis", "łazienk": "vonios", "środek=": "priemonė", "środki=": "priemonės", "hydrożel": "hidrogelio", "objętoś": "apimtis",
    "diet": "dietos", "żelatyn": "želatina", "pieca=": "krosnies", "twarogow": "varškės", "pitn": "geriamasis", "łuskan": "lukštenti",
    "strzyżen": "kirpimo", "beztłuszcz": "neriebus", "słodycz": "saldumynai", "karbowan": "gofruotas", "koron": "karūna", "lawet": "techninės pagalbos auto",
    "kot=": "katė", "micelarn": "micelinis", "robocz": "darbo", "śwink": "kiaulytė", "płask": "plokščias", "dzwonko=": "griežinys", "dzwonka=": "griežiniai",
    "dzwonek=": "varpelis", "dzwonki=": "varpeliai", "łyżecz": "šaukšteliai", "drabin": "kopėčios", "kubecz": "puodelis", "laktoz": "laktozės",
    "udziec": "šlaunis", "udźc": "šlaunys", "puszyst": "purus", "wysokobiałkow": "daug baltymų", "smarowan": "tepimo", "pestek=": "sėklų",
    "rzepakow": "rapsų", "krojenia=": "pjaustymo", "krojon": "pjaustytas", "magnez": "magnis", "szlachetn": "kilnusis", "klarowan": "lydytas",
    "galaret": "drebučiai", "drożdżow": "mielinis", "drożdże=": "mielės", "pełnoziarnist": "viso grūdo", "pełnotłust": "nenugriebtas", "pełn": "pilnas",
    "krajank": "pjaustytas", "wycieraczk": "valytuvas", "dmuchaw": "pūstuvas", "wiertł": "grąžtai", "wkrętak": "atsuktuvas", "szkoł": "mokykla",
    "materac": "čiužinys", "ziarnist": "grūdinė", "proszku=": "milteliai", "w proszku": "milteliai", "ćwikł": "burokėliai su krienais",
    "żurek": "raugintų miltų sriuba", "żurku": "raugintų miltų sriubos", "barszcz": "barščiai", "rosół": "sultinys", "flaki": "dryžiai",
    "bigos": "troškinti kopūstai", "gołąbk": "balandėliai", "kopytk": "kukuliai", "kluski": "kukuliai", "placki": "blynai", "naleśnik": "blynai",
    "babk": "keksas", "makowiec": "aguonų vyniotinis", "sernik": "varškės pyragas", "piernik": "meduolis", "pierniczk": "meduoliai", "pączk": "spurgos",
    "faworki": "žagarėliai", "rogal": "ragelis", "kajzerk": "bandelė", "chałk": "pyragėlis", "drożdżówk": "mielinė bandelė", "kruch": "trapus",
    "polędwic": "nugarinė", "polędwiczk": "išpjova", "karkówk": "sprandinė", "żeberk": "šonkauliai", "golonk": "kojos", "boczek": "šoninė",
    "słonin": "lašiniai", "kaszank": "kraujinė dešra", "salceson": "skilandis", "pasztet": "paštetas", "pasztecik": "pyragėlis", "parówk": "dešrelės",
    "kabanos": "kabanosai", "frankfurterk": "dešrelės", "mielon": "malta", "skrzydeł": "sparneliai", "podudzi": "blauzdelės", "ćwiartk": "ketvirčiai",
    "tuszk": "skerdena", "wątrób": "kepenėlės", "żołąd": "skrandžiai", "serc": "širdelės", "kaczk": "antiena", "gęś": "žąsiena", "perliczk": "patarška",
    "królik": "triušiena", "dorsz": "menkė", "mintaj": "polakas", "halibut": "paltusas", "pstrąg": "upėtakis", "makrel": "skumbrė", "szprot": "šprotai",
    "paluszk": "lazdelės", "chrupk": "traškučiai", "wafel": "vaflis", "wafl": "vafliai", "batonik": "batonėlis", "baton=": "batonėlis",
    "drops": "saldainiai", "landryn": "ledinukai", "żelk": "guminukai", "pianki=": "zefyrai", "krówk": "karvutės (saldainiai)",
    "praliny": "šokoladiniai saldainiai", "bombonier": "saldainių dėžutė", "kakao=": "kakava", "posypk": "pabarstukai",
})
PHRASES.update({
    "ptasie mleczko": "paukščių pienas (saldainiai)", "w różnej wadze": "įvairaus svorio", "na noc": "nakčiai", "na dzień": "dieną",
    "pakowany próżniowo": "vakuuminėje pakuotėje", "pakowana próżniowo": "vakuuminėje pakuotėje", "pakowane próżniowo": "vakuuminėje pakuotėje",
    "na gorąco": "karštai", "na zimno": "šaltai", "w galarecie": "drebučiuose", "w puszce": "skardinėje", "w słoiku": "stiklainyje",
    "w sosie": "padaže", "w zalewie": "sūryme", "w syropie": "sirupe", "w oleju": "aliejuje", "w czekoladzie": "šokolade",
    "masło klarowane": "lydytas sviestas", "mleko w proszku": "pieno milteliai", "kawa ziarnista": "kavos pupelės", "kawa mielona": "malta kava",
    "kawa rozpuszczalna": "tirpi kava", "herbata ekspresowa": "arbata pakeliuose", "herbata liściasta": "biri arbata",
    "płatki śniadaniowe": "pusryčių dribsniai", "płatki owsiane": "avižiniai dribsniai", "płatki kukurydziane": "kukurūzų dribsniai",
    "sos do makaronu": "makaronų padažas", "do makaronu": "makaronams", "z kotła": "virtas", "do żucia": "kramtomieji", "patyczki do żucia": "kramtomosios lazdelės",
    "płyn do szyb": "langų valiklis", "płyn do spryskiwaczy": "langų apiplovimo skystis", "środek do czyszczenia": "valiklis",
    "do mycia": "plovimui", "do pieczenia": "kepimui", "do smażenia": "kepimui", "do włosów": "plaukams", "do twarzy": "veidui", "do ciała": "kūnui",
    "do ust": "lūpoms", "do rąk": "rankoms", "do stóp": "pėdoms", "do zębów": "dantims", "pod oczy": "paakiams", "bez laktozy": "be laktozės",
    "bez cukru": "be cukraus", "bez glutenu": "be glitimo", "bez soli": "be druskos", "bez pestek": "be sėklų", "z pestkami": "su sėklomis",
    "maska w płachcie": "lakštinė kaukė", "w sztyfcie": "pieštukinis", "w kulce": "rutulinis", "w kostce": "gabalu", "w kostkach": "kubeliais",
    "w plastrach": "griežinėliais", "w plasterkach": "griežinėliais", "na wagę": "sveriami", "za kg": "už kg", "z kością": "su kaulu",
})

WORDS.update({
    "nóżk": "kojelės", "nóżek": "kojelių", "przechodząc": "pereinančių", "deszcz": "lietaus", "brokat": "blizgučių", "świętego=": "šventojo",
    "palm": "palmės", "wierzb": "gluosnio", "szar": "pilkas", "policzk": "skruostų", "stylu=": "stiliaus", "silikon": "silikoninis",
    "zapiekan": "apkepas", "diamentow": "deimantinis", "szarpan": "plėšytas", "zewnętrzn": "lauko", "transformator": "transformeris",
    "metalizowan": "metalizuotas", "tubie=": "tūbelėje", "tubk": "tūbelė", "próchnic": "ėduonies", "zwiększając": "didinantis", "ochron": "apsauga",
    "układan": "dėliojamas", "belgijsk": "belgiškas", "chłodzon": "atšaldytas", "spadając": "krintančių", "iskier": "kibirkščių", "nasadek": "antgalių",
    "nasadk": "antgaliai", "serow": "sūrio", "serów=": "sūrių", "wysokoś": "aukštis", "tle=": "fone", "licencj": "licencijos", "żeberek=": "šonkaulių",
    "marki=": "prekės ženklo", "łagodn": "švelnus", "zalewan": "užpilamas", "płytk": "plytelės", "kielichow": "taurės formos", "wielopędow": "daugiastiebis",
    "tworzyw": "plastiko", "mikrofal": "mikrobangų", "stojąc": "stovintis", "wielopoziomow": "daugiaaukštis", "szablast": "kardo formos",
    "młod": "jaunas", "jadaln": "valgomas", "funkcyjn": "funkcinis", "chmurk": "debesėlis", "spożywcz": "maisto", "torcik": "tortas",
    "rozetk": "rozetė", "babecz": "keksiukai", "śnież": "sniego", "szarpak": "virvinis žaislas", "konstrukcyjn": "konstruktoriaus",
    "swojsk": "naminis", "karmę=": "pašarą", "kwasem=": "rūgštimi", "kwas=": "rūgštis", "kulce=": "rutulinis", "ssania=": "čiulpti",
    "podkręcając": "riečiantis", "kostce=": "gabalu", "automatyczn": "automatinis", "miodow": "medaus", "nadwrażliwoś": "jautrumas",
    "reaktywn": "reaguojanti", "pielęgnując": "puoselėjantis", "musując": "putojantis", "wydłużając": "ilginantis", "rzęs": "blakstienų",
    "brwi=": "antakių", "paznokc": "nagų", "lakier": "lakas", "pomadk": "lūpdažis", "błyszczyk": "lūpų blizgis", "tusz=": "tušas", "konturówk": "kontūrų pieštukas",
    "podkład": "makiažo pagrindas", "korektor": "maskuoklis", "puder=": "pudra", "róż do policzków": "skaistalai", "cień=": "šešėliai", "cienie=": "šešėliai",
    "matując": "matinantis", "nawilżając": "drėkinantis", "kryjąc": "dengiantis", "rozświetlając": "švytėjimo", "przeciwzmarszcz": "nuo raukšlių",
    "odżywcz": "maitinamasis", "regenerując": "atkuriamasis", "oczyszczając": "valomasis", "złuszczając": "šveičiamasis", "kojąc": "raminamasis",
})
# Trečia partija (žaislai, virtuvė, kepimo priedai, drabužiai) – žodžiai, kuriuos automatinis vertimas dažnai iškraipo
WORDS.update({
    "robot": "robotas", "pasek": "diržas", "paski=": "diržai", "lukier": "glajus", "lukru=": "glajaus", "pisak": "flomasteris", "żelow": "gelinis",
    "ciuchci": "traukinukas", "wiatracz": "vėjo malūnėlis", "bieżnik": "stalo takelis", "parownic": "garintuvas", "przytulank": "pliušinis žaislas",
    "wywrotk": "savivartis", "plastyczn": "plastilino", "bańk": "burbulai", "kompresor": "kompresorius", "posiłek": "patiekalas", "posiłk": "patiekalai",
    "pełnowartościow": "visavertis", "okolicznościow": "proginis", "butelce=": "buteliuke", "ryflowan": "rifliuotas", "gładk": "lygus",
    "frezark": "frezeris", "węgorz": "ungurys", "patroszon": "išdarinėtas", "doktor": "gydytojo", "lekarz": "gydytojo", "nożn": "futbolo",
    "foliow": "folinis", "balon": "balionas", "bolid": "lenktyninis automobilis", "nieprzywierając": "nepridegantis", "powłok": "danga",
    "fitness": "fitneso", "dobranock": "pasakos prieš miegą", "huśtawk": "sūpynės", "mikrowłók": "mikropluošto", "soda=": "soda",
    "motocykl": "motociklas", "farm": "ūkis", "maszyn": "mašinos", "rolnicz": "žemės ūkio", "gotow": "paruoštas", "dubajsk": "dubajietiškas",
    "lusterk": "veidrodėlis", "kapsuł": "kapsulė", "świątyni": "šventykla", "skórki=": "odelės", "skórek=": "odelių", "kuchenn": "virtuvinis",
    "torb": "krepšys", "wycieraczk": "valytuvas", "dywanik": "kilimėlis", "wieszak": "pakaba", "kosz=": "krepšys", "koszyk": "krepšelis",
    "pojemnik": "indas", "patelni": "keptuvė", "rondel": "puodas", "garnk": "puodas", "garnek": "puodas", "czajnik": "virdulys", "sztućc": "stalo įrankiai",
    "noż": "peilis", "deska=": "lentelė", "ręcznik": "rankšluostis", "pościel": "patalynė", "poduszk": "pagalvė", "koc=": "pledas", "koce=": "pledai",
    "zasłon": "užuolaida", "firan": "užuolaida", "świec": "žvakė", "lampk": "lemputė", "girland": "girlianda", "bombk": "eglutės žaisliukas",
    "skarpet": "kojinės", "rękawicz": "pirštinės", "czapk": "kepurė", "szalik": "šalikas", "piżam": "pižama", "kapcie=": "šlepetės", "bluz": "džemperis",
    "spodnie=": "kelnės", "legginsy=": "tamprės", "majtki=": "kelnaitės", "bokserki=": "trumpikės", "biustonosz": "liemenėlė", "kurtk": "striukė",
    "sweter": "megztinis", "swetr": "megztinis", "koszul": "marškiniai", "kalesony=": "apatinės kelnės", "rajstopy=": "pėdkelnės",
    "hulajnog": "paspirtukas", "rower": "dviratis", "sanki=": "rogutės", "sanek=": "rogučių", "łyżwy=": "pačiūžos", "kask=": "šalmas",
    "wózek": "vežimėlis", "domek": "namelis", "garaż": "garažas", "tor=": "trasa", "pistolet": "pistoletas", "miecz": "kardas", "zdalnie": "nuotoliniu būdu",
    "sterowan": "valdomas", "figur": "figūrėlė", "dinozaur": "dinozauras", "jednorożec": "vienaragis", "jednoroż": "vienaragio",
    "kieliszk": "taurės", "bluzk": "palaidinė", "farmersk": "ūkininkų",
    "średnic": "skersmuo", "pojemnoś": "talpa", "długoś": "ilgis", "szerokoś": "plotis", "głębokoś": "gylis",
    "prześcierad": "paklodė", "grafik": "grafika", "urządzen": "prietaisas", "kalambur": "šarados", "groch": "žirniai", "rwaniec": "mielinis pyragas",
    "piasek": "smėlis", "piasku=": "smėlio", "mop=": "plaušinė šluota", "mopa=": "plaušinės šluotos", "donut": "spurga", "głow": "galva",
    "nototeni": "nototenija", "irysy=": "irisai", "irys=": "irisas", "przepis": "receptas", "klementyn": "klementinos",
    "perełk": "perliukai", "zaparzacz": "arbatos sietelis", "podświetlan": "apšviečiamas", "odkrywcz": "tyrinėtojo", "miniaparat": "mini fotoaparatas",
    "piankolin": "putų plastilinas", "smocz": "drakono", "kreatyn": "kreatinas", "bieliz": "apatiniai", "pomocni": "pagalbininkai",
    "pianink": "pianinas", "psi=": "šunų", "walkie-talkie": "racijos", "tatar": "tartaras",
    "oczyszcz": "valymo", "kawałk": "gabaliukai", "kawałeczk": "gabalėliai", "ciastek=": "sausainių",
    "niesłodz": "nesaldintas", "zagęszcz": "sutirštintas", "towarzysk": "stalo", "obrazk": "paveikslėlis", "jak=": "kaip",
    "lokomotyw": "lokomotyvas", "wagonik": "vagonėlis", "świeci=": "šviečia", "świecą=": "šviečia",
    "stolnic": "kočiojimo kilimėlis", "ostrokrzew": "bugienis", "czepek": "kepuraitė", "czepk": "kepuraitė",
})
PHRASES.update({
    "robot kuchenny": "virtuvinis kombainas", "robot planetarny": "planetinis kombainas", "robot wielofunkcyjny": "daugiafunkcis kombainas",
    "robot sprzątający": "robotas dulkių siurblys", "robot odkurzający": "robotas dulkių siurblys", "mix wzorów": "įvairių raštų",
    "mix kolorów": "įvairių spalvų", "mix smaków": "įvairių skonių", "piłka nożna": "futbolo kamuolys", "masa plastyczna": "plastilinas",
    "bańki mydlane": "muilo burbulai", "do ubrań": "drabužiams", "do skórek": "odelėms", "do szyb": "langams", "w alkoholu": "alkoholyje",
    "z/gł": "su galva", "bez/gł": "be galvos", "zdalnie sterowany": "valdomas nuotoliniu būdu", "zdalnie sterowane": "valdomi nuotoliniu būdu",
    "deska do krojenia": "pjaustymo lentelė", "dla dziewczynek": "mergaitėms", "dla chłopców": "berniukams", "na prezent": "dovanai",
    "bez głowy": "be galvos", "z głową": "su galva",
})

# Lenkiškos parduotuvių santrumpos (dažnos POLOmarket, Dino) – prieš verčiant išskleidžiamos į pilnus žodžius
ABBR = {"szyn": "szynki", "karm": "karmelowe", "sł": "słone", "galar": "galaretki", "nadz": "nadzieniem", "rozpuszczal": "rozpuszczalne", "śmiet": "śmietankowe", "trusk": "truskawkowe", "truskawk": "truskawkowe", "czek": "czekoladowe", "wędz": "wędzony", "gor": "gorąco",
        "natur": "naturalny", "kawał": "kawałki", "szarp": "szarpane", "drob": "drobiu", "wołow": "wołowina", "nadzien": "nadzienie",
        "kiełb": "kiełbasa", "herb": "herbata", "piecz": "pieczony", "grzyb": "grzybowy", "rozp": "rozpuszczalna", "ener": "energetyczny",
        "energet": "energetyczny", "wiś": "wiśniowe", "miesz": "mieszanka", "inst": "instant", "czerw": "czerwony",
        "wanil": "waniliowe", "jabłk": "jabłkowe", "niegaz": "niegazowana", "akum": "akumulatorowy", "zewn": "zewnętrzny", "prez": "prezentowy",
        "półtł": "półtłusty", "atl": "atlantycki", "nieprz": "nieprzywierająca", "cielęci": "cielęciną", "elektr": "elektryczny", "kokos": "kokosowe",
        "mlecz": "mleczna", "orzech": "orzechowe", "malin": "malinowe", "konserw": "konserwowa", "zło": "złota", "chrup": "chrupiące",
        "jabł": "jabłkowe", "trus": "truskawkowe", "hom": "homogenizowany", "wan": "waniliowe", "woł": "wołowina", "śmietan": "śmietankowe",
        "ziel": "zielony", "pieprz": "pieprzem", "czekol": "czekoladowe", "krem": "kremowy", "truska": "truskawkowe", "jago": "jagodowe", "kwaś": "kwaśne", "ściółkow": "ściółkowego", "kart": "karton",
        "wiep": "wieprzowy", "zag": "zagęszczone", "zagęszcz": "zagęszczone", "gaz": "gazowana", "mineral": "mineralna", "energet": "energetyczny"}
_ABBR_DOT = re.compile(r"(?<![^\W\d_])(" + "|".join(sorted(map(re.escape, ABBR), key=len, reverse=True)) + r")\.", re.I)


DIM = {"śr": "średnica", "wys": "wysokość", "dł": "długość", "szer": "szerokość", "gł": "głębokość", "poj": "pojemność", "rozm": "rozmiar"}
_DIM = re.compile(r"(?<![^\W\d_])(" + "|".join(DIM) + r")\.\s*(?=\d)", re.I)


def expand_abbr(text):
    """„lody śmiet.trusk.1L“ -> „lody śmietankowe truskawkowe 1L“. Be taško išskleidžiamos tik „półtł“, „konserw“, „zło“ (aiškios)."""
    t = re.sub(r"(?<![^\W\d_])w\s*czek(?:ol)?(?:\.|(?=\s|$))", "w czekoladzie ", text, flags=re.I)      # „w czek. mlecznej“
    t = _ABBR_DOT.sub(lambda m: " " + ABBR[m.group(1).lower()] + " ", t)
    t = re.sub(r"(?<![^\W\d_])(półtł|konserw|zło|trus|galar|nadz|rozpuszczal)(?=\s|$)", lambda m: ABBR[m.group(1).lower()], t, flags=re.I)
    t = _DIM.sub(lambda m: DIM[m.group(1).lower()] + " ", t)   # „śr. 14 cm“ -> „średnica 14 cm“ (ne „vytos“)
    return re.sub(r"\s+", " ", t).strip()


# vienetai (lenkiškai liekantys kiekiai) -> lietuviškai
_UNITS = [(re.compile(r"(?i)(?<![^\W\d_])szt\.?(?![^\W\d_])|(?<![^\W\d_])sztuk[ia]?(?![^\W\d_])"), "vnt."), (re.compile(r"(?i)(?<![^\W\d_])opak\.?(?![^\W\d_])"), "pak."),
          (re.compile(r"(?i)(?<![^\W\d_])rolek(?![^\W\d_])"), "ritin."), (re.compile(r"(?i)(?<![^\W\d_])(?:par[ay]?)(?![^\W\d_])(?=\s*$|\s*[,)])"), "poros"),
          (re.compile(r"(?i)(?<![^\W\d_])(?:el\.|elem\.?|elementów|elementy)(?![^\W\d_])"), "dal."), (re.compile(r"(?i)(?<![^\W\d_])tabl\.?(?![^\W\d_])"), "tabl.")]


def units(s):
    for rx, v in _UNITS: s = rx.sub(v, s)
    return re.sub(r"\.\.", ".", s)

# kas savaitę peržiūrint vertimus papildomi žodžiai, frazės, prekės ženklai ir kategorijų taisyklės (žr. scraper/tr_review.py)
try: EXT = json.loads((pathlib.Path(__file__).parent / "pl_extra.json").read_text(encoding="utf-8"))
except FileNotFoundError: EXT = {}
WORDS.update(EXT.get("words") or {}); PHRASES.update(EXT.get("phrases") or {})

_PH = sorted(PHRASES.items(), key=lambda kv: -len(kv[0]))
_W = sorted(((k.rstrip("="), v, k.endswith("=")) for k, v in WORDS.items()), key=lambda x: -len(x[0]))
WRD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*|\d+(?:[.,]\d+)?%?|[,;:+&/()]")


def word(w):
    l = w.lower()
    for k, v, exact in _W:
        if (l == k) if exact else (len(k) >= 3 and l.startswith(k)): return v
    return None


# ---------- derinimas: žodyne būdvardžiai – vyriškosios giminės vienaskaita, o prekė gali būti „vynuogės“, „lėkštė“ ar „pomidorai“ ----------
ADJ = set("""akrilinis akumuliatorinis amerikietiškas antibakterinis apšviečiamas atkuriamasis atsparus atšaldytas auksinis automatinis aštrus balinamasis baltas baltyminis
barzdotas bekvapis belaidis belgiškas berniukiškas besisukantis cariškas daugiaaukštis daugiafunkcis daugiaspalvis deimantinis dekoratyvinis dengiantis desertinis didelis didinantis
dirbtinis drėkinamasis drėkinantis dubajietiškas dvipusis dėliojamas elektrinis elektroninis emaliuotas energinis fiksuojamasis firminis flanelinis folinis frotinis funkcinis garsinis
gazuotas gelinis geltonas geriamasis gilus glaistytas glotninamasis gofruotas grafinis graikiškas greitas hibridinis higieninis homogenizuotas ilgalaikis ilgas ilginamasis ilginantis
interaktyvus intymus ispaniškas itališkas izotoninis išdarinėtas išsiplečiantis jaunas juodas kabantis kaimiškas kalėdinis kanapinis karamelinis keptas keraminis kerpantis ketinis kietas
klasikinis kolekcinis koncentruotas kosmetinis kovinis kreminis krovininis kultinis kvadratinis kvapnus kvietinis kvėpuojantis kūrybinis lakštinis laukinis lavinamasis lengvas lenkiškas
lenktyninis liesas loginis lydytas lygus magiškas magnetinis maitinamasis matinantis matinis mažas medinis medvilninis megztinis mergaitiškas metalinis metalizuotas mineralinis minkštas
mirgantis moteriškas mėlynas naminis natūralus naujametinis naujas negazuotas nenugriebtas nepridegantis neriebus nerūdijantis nesaldintas odinis optinis panieruotas parafininis parfumuotas
paruoštas paryžietiškas pelėsinis pereinantis pieštukinis pikselinis pilkas pilnas pirmas pjaustytas plastikinis plieninis plikytas pliušinis plokščias plėšytas popierinis porcelianinis pradinis
prancūziškas praturtintas presuotas prieskoninis probiotinis proginis puoselėjantis purus purškiamas pusriebis putojantis raminamasis rankinis raudonas riebus rievėtas riečiantis rifliuotas
rožinis rudas ruginis rutulinis rūgštus rūkytas saldus satininis sausas sensorinis sicilietiškas sidabrinis silikoninis skystas smūginis spalvotas sportinis standinamasis stangrinamasis
statybinis stiklinis stiprus storinamasis stovintis sulankstomas supakuotas sutirštintas sviestinis sūdytas tamsus tarkuotas taškinis terminis tradicinis traškus troškintas tualetinis
universalus užpilamas vaikiškas valdomas valgomas valomasis vanilinis veganiškas vegetariškas veliūrinis vibruojantis vikrus vinilinis violetinis virtas virtuvinis visavertis vyniotas vyriškas
česnakinis įdarytas įpjautas šaldytas šarminis šiltintas šokantis šokoladinis šveičiamasis švelnus šviesus šviečiantis šviežias žaislinis žalias žieminis avietinis braškinis džiovintas marinuotas raugintas konservuotas cukruotas
tirpus drėgnas išvalytas skustas sveriamas birus pakuotas egzotinis nešukuotas lieknas ekologiškas sultingas saldžiarūgštis
norvegiškas argentinietiškas tropinis aromatingas smulkintas spaustas plonas slaviškas daugiagrūdis senoviškas granuliuotas sodrus kilpinis termoaktyvus pažeistas intensyvus gaivinantis daugkartinis apvalus
neslystantis sieninis teminis plaukiojantis hipoalerginis plaunamasis prabangus užpakalinis neutralizuojantis stiprinantis maitinantis raminantis atkuriantis valantis glotninantis dvifazis specializuotas
turistinis kelioninis čigoniškas ilgagrūdis lubinis viskoelastinis dažantis įspūdingas maskuojantis delikatesinis rinktinis""".split())
ADJ |= set(EXT.get("adj") or [])
_FPL = {"žuvys", "sultys", "krosnys", "ausys", "durys", "akys"}
# kilmininkas (pažyminys: „kakavos milteliai“), ne daugiskaitos vardininkas
_GEN = set("""mėsos duonos kavos arbatos vonios žuvies kakavos jūros baltijos grietinėlės grietinės varškės šeimos žemės sprandinės laktozės speltos menkės lašišos odos druskos rūkyklos
serijos kolekcijos formos policijos mašinos indaplovės kriauklės sistemos dienos licencijos žąsies gaisrinės sriubos dietos šluotos""".split())
_ATTR = re.compile(r"^(?!(?:mano|nuo|po|pesto|prosecco|espresso|latte|zero|bio|eko|retro)$)[^\W\d_]+(ų|ienos|[^aeiou]o|io|aus|ies)$")
_JOIN = {"arba", "ir", "/", "+"}


def _gn(w):
    """Daiktavardžio giminė ir skaičius pagal galūnę: m, f, mp, fp (None – ne vardininkas)."""
    w = w.lower()
    if w in _FPL: return "fp"
    if w in _GEN or re.search(r"(ienos|aus|ies)$", w): return None
    if re.search(r"(ai|ūs)$", w): return "mp"
    if re.search(r"(os|ės)$", w): return "fp"
    if re.search(r"[aė]$", w): return "f"
    if re.search(r"(as|is|ys|us|uo)$", w): return "m"
    return None


def inflect(a, gn):
    """„šviesus“ + fp -> „šviesios“, „rūkytas“ + f -> „rūkyta“."""
    if gn in (None, "m"): return a
    i = {"f": 0, "mp": 1, "fp": 2}[gn]
    if a.endswith("grūdis"): return a[:-3] + ("dė", "džiai", "dės")[i]
    for end, forms in (("masis", ("moji", "mieji", "mosios")), ("antis", ("anti", "antys", "ančios")), ("intis", ("inti", "intys", "inčios")),
                       ("us", ("i", "ūs", "ios")), ("ias", ("ia", "i", "ios")), ("as", ("a", "i", "os")), ("is", ("ė", "iai" if a.endswith(("inis", "alaikis", "pusis", "funkcis", "spalvis", "aukštis", "aidis", "vapis", "iebis", "ertis")) else "i", "ės"))):
        if a.endswith(end):
            st = a[:-len(end)]
            if end == "us" and i == 2: st = re.sub(r"d$", "dž", re.sub(r"t$", "č", st))
            return st + forms[i]
    return a


def _soft(st):
    """t, d minkštėjimas prieš -i-: „medis“ -> „medžiu“, „saldus“ -> „saldžiu“."""
    return re.sub(r"d$", "dž", re.sub(r"t$", "č", st))


def decline(w, gn, case, adj=False):
    """Įnagininkas (case „i“, po „su“) arba kilmininkas („g“, po „be“, „iš“, „nuo“) iš vardininko."""
    k = 0 if case == "i" else 1
    if adj:
        w = w if gn == "m" else inflect(w, gn)
        T = {"m": (("masis", ("muoju", "mojo")), ("antis", ("ančiu", "ančio")), ("intis", ("inčiu", "inčio")), ("ias", ("iu", "io")), ("as", ("u", "o")), ("us", ("~iu", "aus")), ("is", ("iu", "io"))),
             "f": (("moji", ("mąja", "mosios")), ("anti", ("ančia", "ančios")), ("a", ("a", "os")), ("ė", ("e", "ės")), ("i", ("~ia", "~ios"))),
             "mp": (("mieji", ("maisiais", "mųjų")), ("antys", ("ančiais", "ančių")), ("iniai", ("iniais", "inių")), ("iai", ("iais", "ių")), ("ūs", ("~iais", "~ių")), ("i", ("ais", "ų"))),
             "fp": (("mosios", ("mosiomis", "mųjų")), ("ančios", ("ančiomis", "ančių")), ("ios", ("iomis", "ių")), ("os", ("omis", "ų")), ("ės", ("ėmis", "ių")))}[gn]
    else:
        T = {"m": (("ias", ("iu", "io")), ("as", ("u", "o")), ("is", ("~iu", "~io")), ("ys", ("~iu", "~io")), ("us", ("umi", "aus")), ("uo", ("iu", "s"))),
             "f": (("a", ("a", "os")), ("ė", ("e", "ės"))),
             "mp": (("ai", ("ais", "ų")), ("ūs", ("umis", "ų"))), "fp": (("os", ("omis", "ų")), ("ės", ("ėmis", "~ių")), ("ys", ("imis", "ių")))}[gn]
    if w == "vanduo": return ("vandeniu", "vandens")[k]
    for end, f in T:
        if w.endswith(end):
            st, r = w[:-len(end)], f[k]
            return _soft(st) + r[1:] if r.startswith("~") else st + r
    return w


def agree(items):
    """items – [(tekstas, rūšis)], rūšis: adj, noun, oth arba prep-i / prep-g (prielinksnis, reikalaujantis įnagininko ar kilmininko).
    Būdvardžiai derinami su pagrindiniu daiktavardžiu, žodžiai po prielinksnio – linksniuojami."""
    out = [t for t, _ in items]; head, wait, case, sub, last = None, [], "", None, None
    def put(j, f):      # keičiamas paskutinis žodis; paaiškinimas skliaustuose („virtiniai (pierogi)“) lieka
        b, par = re.match(r"(.*?)(\s*\(.*)?$", out[j]).groups(); w = b.split(); out[j] = " ".join(w[:-1] + [f(w[-1])]) + (par or "") if w else out[j]
    gn = lambda t: _gn(re.sub(r"\s*\(.*", "", t).split()[-1]) if re.sub(r"\s*\(.*", "", t).split() else None
    for k, (t, kind) in enumerate(items):
        l = t.lower()
        if kind in ("prep-i", "prep-g"): case, sub, wait = kind[-1], None, []; continue
        if kind == "oth":
            if l in _JOIN:
                if case: sub = None                           # „su grybais ir sūriu“ – linksnis galioja ir po „ir“
                else: last, head, wait = head or last, None, wait if head is None else []
            elif re.fullmatch(r"[,;:()&]", t): case, sub = "", None
            continue
        if case:
            if kind == "noun":
                if sub is not None and len(items) > k and gn(t) is None: continue
                g = gn(t)
                if g is None: continue
                put(k, lambda w: decline(w, g, case)); sub = g
                for j in wait: put(j, lambda w: decline(w, g, case, True))
                wait = []
            elif sub: put(k, lambda w: decline(w, sub, case, True))
            else: wait.append(k)
            continue
        if kind == "noun":
            if head is None:
                head = gn(t)
                for j in wait: put(j, lambda w: inflect(w, head))
                wait = []
            continue
        if head: put(k, lambda w: inflect(w, head))
        else: wait.append(k)
    if last and head is None and not case:
        for j in wait: put(j, lambda w: inflect(w, last))
    return [x for x in out if x]


def _kind(v):
    w = re.sub(r"\s*\(.*", "", v).split() or v.split(); w = w[-1].lower() if w else ""
    if v.startswith(("su ", "be ", "iš ", "nuo ", "ant ")): return "oth"
    return "adj" if w in ADJ or w.endswith("iškas") else "noun" if _gn(w) and v.lower() not in ("arba", "du", "trys") and len(w) > 3 else "oth"


_INSTR = re.compile(r"(em|ą|ami|imi|ymi|ym|im)$")     # lenkiškas įnagininkas: „z serem“ – su sūriu, bet „z bawełny“ – iš medvilnės
_OF = {"vištiena", "kalakutiena", "kiauliena", "jautiena", "antis", "žąsis", "lašiša", "menkė", "silkė", "tunas", "upėtakis", "karpis", "kiaulienos", "krūtinėlė", "kumpis", "nugarinė"}


def gloss(text):
    """Žodis po žodžio. -> (vertimas, kiek žodžių atpažinta, kiek iš viso)."""
    t = " " + text.lower() + " "
    for k, v in _PH:
        t = re.sub(r"(?<![\w])" + re.escape(k) + r"(?![\w])", " §" + v.replace(" ", "§") + " ", t)
    toks = []
    for tok in t.split(): toks += [tok] if tok.startswith("§") or re.fullmatch(r"\d+w\d+", tok) else WRD.findall(tok)
    out, known, total = [], 0, 0   # out – [(tekstas, rūšis)]
    for i, p in enumerate(toks):
        if re.fullmatch(r"\d+w\d+", p): out.append((p.split("w")[0] + " viename", "oth")); continue
        if p.startswith("§"):
            v = p.strip("§").replace("§", " "); known += 1; total += 1
            if out and out[-1][1] == "prep-i" and v.startswith("su "): out.pop()
            out.append((v, _kind(v))); continue
        if re.fullmatch(r"[^\w]", p) or re.fullmatch(r"\d.*", p): out.append((p, "oth")); continue
        if p in ("z", "ze", "bez", "od"):
            total += 1; known += 1; nx = next((x for x in toks[i + 1:i + 2]), "")
            if p in ("bez", "od"): out.append(("be" if p == "bez" else "nuo", "prep-g")); continue
            if nx.startswith("§") or _INSTR.search(nx) or not nx: out.append(("su", "prep-i")); continue
            v = word(nx) or ""      # „filet z kurczaka“ – „vištienos filė“: be prielinksnio
            if re.search(r"(ienos|ų)$", v) or v.lower() in _GEN: continue
            out.append(("" if v in _OF else "iš", "prep-g")); continue
        parts = p.split("-"); vs = []
        for q in parts:
            total += 1
            v = word(q)
            if v is None: vs.append(q)
            else:
                known += 1; vs.append(v)
        v = "-".join(x for x in vs if x)
        if v:
            if out and out[-1][1] == "prep-i" and v.startswith("su "): out.pop()
            out.append((v, _kind(v) if any(word(q) for q in parts) else "oth"))
    # „skonio braškių“ -> „braškių skonio“, „skonio vanilinis“ -> „vanilinio skonio“
    for i, (v, kd) in enumerate(out):
        if v == "skonio" and i + 1 < len(out) and re.fullmatch(r"[^\W\d_ ]{3,}", out[i + 1][0]) and out[i + 1][1] != "prep-i":
            x, xk = out[i + 1]; x = decline(x, "m", "g", True) if xk == "adj" else decline(x, _gn(x), "g") if xk == "noun" and _gn(x) else x
            out[i], out[i + 1] = (x, "oth"), ("skonio", "oth")
    # „braškių“ + „skonio“ – vienas pažyminys; pažyminys lietuviškai eina prieš daiktavardį: „dešra kiaulienos“ -> „kiaulienos dešra“
    i = 1
    while i < len(out):
        if out[i][0] == "skonio" and out[i - 1][1] == "oth" and _ATTR.match(out[i - 1][0].lower()): out[i - 1:i + 1] = [(out[i - 1][0] + " skonio", "attr")]
        i += 1
    for i in range(len(out)):
        v, kd = out[i]
        if kd != "attr" and not (kd == "oth" and " " not in v and (v.lower() in _GEN or _ATTR.match(v.lower()))): continue
        j = i - 1
        while j >= 0 and out[j][1] in ("adj", "attr"): j -= 1
        if j >= 0 and out[j][1] == "noun": out.insert(j, (v, "attr")); del out[i + 1]
        elif kd == "oth": out[i] = (v, "attr")
    s = " ".join(agree([(v, "oth" if kd == "attr" else kd) for v, kd in out]))
    s = re.sub(r"\s+([,;:)])", r"\1", re.sub(r"\(\s+", "(", re.sub(r"\s+", " ", s))).strip(" ,;")
    if re.search(r"\bsaldainiai\b.*\(saldainiai\)", s): s = s.replace(" (saldainiai)", "")      # „saldainiai karvutės (saldainiai)“
    # tas pats žodis du kartus („šokoladiniai saldainiai šokoladiniai“) – paliekamas pirmas
    seen, L = set(), []
    for x in s.split():
        k = x.strip(",;").lower()
        if len(k) >= 6 and k in seen:
            if x[-1] in ",;" and L: L[-1] = L[-1].rstrip(",;") + x[-1]
            continue
        seen.add(k); L.append(x)
        if x[-1] in ",;" or k in _JOIN: seen = set()
    return " ".join(L), known, total


QUANT = {"wszystkie", "wszystkich", "wybrane", "wybranych", "różne", "różnych", "inne", "innych"}


def head_lt(text):
    """Pirmo atpažinto daiktavardžio vertimas (patikrai). „Wszystkie pierniki“ – pagrindinis „pierniki“, ne „wszystkie“."""
    t = text.lower()
    t = re.sub(r"^(?:(?:" + "|".join(QUANT) + r")\s+)+", "", t)
    for k, v in _PH:
        if t.startswith(k): return v
    for p in WRD.findall(t):
        if re.fullmatch(r"[^\w]|\d.*", p): continue
        v = word(p)
        if v: return v
        return None
    return None


SYN = {"pašar": ["ėdal", "maist", "pašar"], "virti": ["koldū", "pyrag", "virtin"], "gėrim": ["soda", "gėrim", "limon"], "skust": ["mašin", "skust"],
       "figūr": ["figūr", "statul"], "dėlio": ["galvos", "dėlio"], "pliuš": ["pliuš", "žaisl", "mešk"], "pyrag": ["pyrag", "tort", "keks"], "kumpi": ["kump"], "deš": ["dešr"],
       "figū": ["figū", "statul"], "dėli": ["galvos", "dėlio"], "kalė": ["kalėd"], "pliu": ["pliuš", "žaisl"], "pyra": ["pyrag", "tort", "keks"],
       "sald": ["sald"], "sūri": ["sūr"], "kepe": ["kepe"], "kopū": ["kopūs"], "grie": ["grietin"], "pien": ["pien"], "deši": ["dešr", "deše"],
       "tual": ["tualet"], "parf": ["parfum", "kvep"], "kvep": ["kvep", "parfum"], "kriš": ["kriš"],
       "priet": ["prietais", "įtais", "įrengin", "aparat"],
       "vyram": ["vyr"], "moter": ["moter"], "vaika": ["vaik"], "veidu": ["veid"], "ranko": ["rank"], "kūnui": ["kūn"], "plauk": ["plauk"], "lūpom": ["lūp"], "kojom": ["koj"], "akim": ["aki"], "extr": ["ekstr"],
       "gaud": ["gouda"], "žąsie": ["žąs"], "kvapn": ["kvap"], "dydi": ["dydž"], "prieš": ["nuo"], "įdėkl": ["įdėkl", "kaseč"], "maka": ["makar"]}


def _has(lt, m):
    for w in re.findall(r"[^\W\d_]{4,}", lt.lower()):
        k = w[:5] if len(w) >= 6 else w[:4]
        if k in m or any(x in m for x in SYN.get(k, [])): return True
    return False


def content(text):
    """Atpažinti turiniai žodžiai (ne prielinksniai, ne kiekiai) -> jų vertimai."""
    t = " " + text.lower() + " "; out = []
    for k, v in _PH:
        if re.search(r"(?<![\w])" + re.escape(k) + r"(?![\w])", t):
            out.append(v); t = re.sub(r"(?<![\w])" + re.escape(k) + r"(?![\w])", " ", t)
    for p in WRD.findall(t):
        if len(p) < 4 or re.fullmatch(r"[^\w]|\d.*", p): continue
        v = word(p)
        if v and len(v) >= 4 and v not in ("įvairūs", "rūšys", "rinkinys", "vnt.", "pakuotė", "visi", "visų"): out.append(v)
    return out


def _by_phrases(text):
    """Ar visas pavadinimas sudarytas iš žodyno frazių (žodis po žodžio nieko neliko)."""
    t = " " + text.lower() + " "
    for k, _ in _PH: t = re.sub(r"(?<![\w])" + re.escape(k) + r"(?![\w])", " ", t)
    return not re.search(r"[^\W\d_]", t)


def choose(text, mt):
    """Automatinis vertimas, jei jame yra pagrindinis žodis (ar sinonimas) ir dauguma kitų atpažintų žodžių;
    kitaip, jei žodynas atpažįsta beveik viską – žodis po žodžio (aiškiau nei sklandus, bet klaidingas vertimas)."""
    g, kn, tot = gloss(text)
    if not mt: return g if kn else ""
    if _by_phrases(text): return g      # visas pavadinimas – peržiūrėtos frazės
    h = head_lt(text)
    if kn == tot == 1: return g      # „cukierki“ – „saldainiai“ (automatinis vertimas: „mažas saldainis“)
    if not tot or kn / tot < 0.5: return mt
    m = mt.lower(); W = content(text)
    miss = sum(not _has(v, m) for v in W)
    if not h: return g if W and miss / len(W) >= 0.5 else mt      # pirmas žodis nežinomas, o iš kitų vertime nėra nė pusės
    if not _has(h, m): return g
    # „be kaulų kiaulių kumpis supakuotas dulkių siurblys“ – sakinys ne nuo prekės
    if kn / tot >= 0.6 and re.match(r"(su|be|iš|ant|nuo|arba|ir)\b", m) and not re.match(r"(su|be|iš|ant|nuo|arba|ir)\b", g): return g
    # vertimas daugiausia iš žodžių, kurių originale nėra („cukierki Michaszki“ – „mažas saldainis“)
    T = [w for w in re.findall(r"[^\W\d_]{4,}", m) if w not in text.lower()]; G = g.lower()
    if T and len(W) <= 3 and sum(not _has(w, G) and not any(_has(v, w) for v in W) for w in T) / len(T) >= 0.5: return g
    if len(W) >= 3 and kn / tot >= 0.75 and miss / len(W) > 0.5: return g
    # visi žodžiai žinomi, o automatinis vertimas kažką praleido ar suprato kitaip („pierś z gęsi“ – „žąsų krūtinėlė“ gerai, „Uszka“ – „ausis“ – ne)
    if kn == tot and len(W) >= 2 and miss and (len(W) <= 4 or miss / len(W) >= 0.34): return g
    # bent ketvirčio žinomų žodžių automatiniame vertime nėra – jis dažniausiai apie ką kita („krówka mleczna“ – „šviežių vištų medus“)
    # (jei žodynas pats nežino daugiau žodžių, nei vertimas praleido, lieka automatinis – žodyniniame būtų lenkiškų likučių)
    if miss / max(1, len(W)) >= 0.25 and miss >= tot - kn: return g
    return mt
