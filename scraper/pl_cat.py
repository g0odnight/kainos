"""Lenkiškų prekių kategorijos ir prekės ženklų atskyrimas.

Lenkiškame pavadinime prekės rūšį nusako pirmas daiktavardis („Miska na sałatkę“ – dubuo, ne salotos;
„Pizza z salami“ – pica, ne dešra), todėl:
  1) „stiprūs“ žodžiai bet kurioje vietoje (ne maisto daiktai, kosmetika, gyvūnams…);
  2) pirmas atpažintas žodis iki pirmo prielinksnio (z, w, na, do, dla…);
  3) pirmas atpažintas žodis visame pavadinime;
  4) lietuviško vertimo klasifikatorius.
"""
import re
import pl_dict

FOOD = {"vaisiai", "mesa", "zuvis", "pienas", "duona", "kulinarija", "konditerija", "saldyta", "saldumynai",
        "uzkandziai", "bakaleja", "konservai", "kava", "gerimai", "alkoholis"}

# --- šiukšlės (įspėjimai, OCR nuolaužos) ---
JUNK = re.compile(r"zawiera \d+ ?gram|czystego alkoholu|alkoholu etylowego|jest przestępstw|osobom (niepełnolet|nieletn)|"
                  r"sprzedaż (alkoholu|napojów alk)|szkodzi zdrowiu|cena regularna$|przy zakupie|^\W*polski\W*$|^\W*[\d\s]+(są|sa)\b|^to wychodzi|^tanio!?$|codziennie niskie ceny|\bbiedronka\b.{0,20}$|^\W*(nasz[aą] spiżarnia|codziennie niskie ceny)\W*\w?\W*$|^[<>{}\[\]|\\~^=]|\ufffd|"
                  # Biedronkos OCR: vien bendri žodžiai, iš kurių neaišku, kokia tai prekė („RÓŻNE RODZAJE“, „Do wyboru w cenie“, „Kraina Mięs“)
                  r"^\W*(?:(?:różne|rodzaje|do|wyboru|wyborui|w|cenie|cenę?|cer|codziennie|ceny|produkt|polski|płyn|wszystkie|wszys\w*|wolno|świąteczne|fast|kraina|mięs|wędlin|select|grafika|del|"
                  r"ultra|comfort|sensitive|długie|kolory|wzory|i|lub|ut|leb|każ|z|prez|ubranko|dla|nasze|smaki|mroźna|\d+)\W+)*(?:rodzaje|do|cenie|cer|ceny|polski|wolno|świąteczne|fast|mięs|wędlin|select|grafika|comfort|sensitive|kolory|wzory|prez|dla|smaki|kraina)?\W*\d*\W*$", re.I)

STRONG = [
    # prekės ženklai, pagal kuriuos skyrius aiškus (pats ženklas verčiant ir ieškant pagrindinio žodžio išimamas)
    ("buitine", r"cillit|żel do (wc|udrożni)|\bkret\b.{0,30}(rur|żel|granul)|udrożniani"),
    ("saldumynai", r"nałęczowsk|śliwka w czekol|śliwk\w* .{0,20}w czekol|\bconchador\b|bob snail|miodogryzk|\birysy\b|galaretk\w* .{0,25}(wawel|fruity|w cukrze|w czek|crazy|charlie)|"
                   r"(wawel|charlie|fruktonada) .{0,20}gal(ar|\.)|\bamoretta\b"),
    ("mesa", r"^rolada z (kacz|indyk|kurcz|boczk|szynk)"),
    ("kosmetika", r"\bcolgate\b"), ("buitine", r"płyn myjący|robotów mopuj|rol(k\w*|ek) do (czyszczenia )?ubrań"), ("zuvis", r"\brybhand\b"),
    ("vaikai", r"toys for boys|piratix|fuggler|znikopis|\bauto\b.{0,12}(jeep|z napędem)"), ("saldumynai", r"\bdelicje\b|raffaello|toffifee|zozole|bombonier"),
    ("vaikai", r"littlest pet|kr[óo]lik .{0,20}(wzor|kolor)|zdalnie sterowa|kopark|wywrotk"),
    ("namai", r"\btefal\b|\bnaczyń\b(?!.{0,12}(zmywar|\d+ ?(ml|l)\b))(?<!mycia naczyń)(?<!do naczyń)|\bserafin\b|wózek transport|\blampk|odmrażacz|^opask|\bbalon(y|ów)?\b|patyczki zapachow"),
    ("namai", r"komet|fajerwerk|petard|zimne ognie|wyrzutni\w* .{0,40}efekt|\bpluszak\w* dla (psa|kota)"),
    ("vaikai", r"pluszak|maskotk|\blalk[aię]|\bklock|puzzl|ciastolin|play-?doh|piasek kinetyczn|\bpojazd|samoch[oó]d (terenow|zdaln|wyścig)|monster truck|big rigs|"
               r"zestaw (tematyczn|kreatyw|do tworzenia)|thomas|projektor do odrysow|króliczek|zabawk|\bgra (logiczn|planszow)"),
    ("saldyta", r"mroźna kraina|paluszki rybne"),
    ("saldumynai", r"\bkinder\b(?!.{0,40}(zabawk|klock|figurk|pluszak))"),
    ("vaikai", r"\bhw\b|hot wheels|samochodzik|\bkolejk|\bvtech\b|\btrefl\b|lisciani|play house|hula-?hop|\bbluey\b|capi-capi|gniotek|toysinn|"
               r"\bferrari\b.{0,30}(lamborghini|porsche)|matchbox|\bpsi patrol|paw patrol|peppa|świnka peppa"),
    ("kosmetika", r"zestaw( prezentowy)?.{0,25}\b(nivea|dove|fa|pantene|walewska|old spice|adidas|playboy|gillette|garnier|ziaja|axe|rexona|palmolive|isana)\b|"
                  r"\b(dove|rexona|old spice|axe|palmolive)\b.{0,30}(żel|deo|antyperspir|mydło|balsam)"),
    ("augalai", r"\bgrudnik|\bcyprys|kalanchoe|\bgardenline\b|\bhortensj|\bbegoni|\bcyklamen|\bazali"),
    ("namai", r"akcesoria kuchenne|pasek skórzan|prześcieradł|apteczk|papier do pakowania|wstążk|skrobaczk|wykałaczk|wkład parafin|"
              r"\bzapach\b(?!.{0,20}(prania|wc))|szczypiec|wkrętak|\bworkzone\b|ferrex|\blumi(nica)?\b|panel .{0,20}marker"),
    ("bakaleja", r"mieszanka kompotow"),
    ("namai", r"śniegowc|\bobuwi"),
    ("kosmetika", r"do (ciała|twarzy|rąk|stóp|włosów|ust|demakij|higieny|kąpieli|golenia|zębów|paznokci|rzęs|brwi|opalania)|po goleniu|"
                  r"mycia (twarzy|ciała|rąk)|pod prysznic|jamy ustnej|woda (toaletowa|perfumowana|kolońska)|perfum|eau de|dezodorant|antyperspir|"
                  r"szampon|odżywk[ai] do|balsam|serum\b|maseczk|krem (do|pod|na|przeciw|nawil|uniwers|ochron|odżyw)|tusz do|pomadk|szmink|błyszczyk|"
                  r"podkład|\bpuder|cienie do|eyeliner|kredka do|lakier do paznok|\bmydł|żel pod|płatki kosmetyczne|patyczki higien|podpask|tampon|"
                  r"wkładki higien|golark|maszynk[ai] do golenia|\bgillette|\bnivea|\bziaja|\bgarnier|\beveline|\brimmel|\bmaybelline|\bnyx\b|"
                  r"\bbourjois|\bsyoss|schwarzkopf|vaseline|\bdermena|\bcleanic|\blattafa|\barmaf\b|\brasasi|\bafnan\b|calvin klein|hugo boss|"
                  r"\bguess\b|\bversace|lancôme|giorgio armani|\bazzaro|\bcerruti|\bdkny\b|cacharel|\bmexx\b|\bjoop|tommy hilfiger|ralph lauren|"
                  r"rabanne|\bmugler|yves saint|elizabeth arden|dolce ?& ?gabbana|\bvalentino|carolina herrera|jean paul gaultier|david beckham|"
                  r"kosmetyk|makijaż|\blakier|korektor|wkładki|\bkrem\b(?!.{0,25}(orzech|czekolad|kakao|wanili|budyni|kremówk|do (ciast|tort)))(?=.{0,40}(\d+ ?ml|spf|twarz|skór|ciał|rąk))"),
    ("buitine", r"do prania|do płukania (?!jamy)|płyn do (naczyń|mycia|wc|czyszcz|szyb|podłóg|płukania)|zmywar|(kapsułki|tabletki|proszek) do|"
                r"\bkapsułki\b(?!.{0,20}kaw)|odplamiacz|wybielacz|odkamieniacz|\bdomestos|\bcif\b|\bajax\b|\bpersil|\bariel\b|\bvizir|\blenor\b|"
                r"coccolino|\bfairy\b|\bfinish\b|\bludwik|worki (na śmieci|do|na)|papiery? toaletow|ręcznik(i)? papier|chusteczk|serwet|"
                r"folia (alumin|spożyw)|torebki (śniadan|na)|\bgąbk|ścierk|\bmop\b|vileda|swiffer|zmiotk|odświeżacz|kostka (do )?wc|zapach do (prania|wc)"),
    ("gyvunai", r"\bkarm[aeyę]\b|dla (psa|psów|kota|kotów|zwierząt|ptaków|gryzoni)|żwirek|przysmak\w* dla|\bsheba\b|\bwhiskas|\bpedigree|"
                r"\bpurina\b|\bfriskies|\bdoogy\b|\bactiv pet"),
    ("augalai", r"poinsecj|gwiazda betlejemsk|storczyk|\bbukiet|\bkwiat|\broślin|doniczk|w donicy|\bświerk|\bjodła|\bsosna\b|tulipan|amarylis|"
                r"hiacynt|chryzantem|\bwrzos|ziemia (do|uniwersal)|nasiona"),
    ("vaikai", r"zabawk|\bklock|zestaw (kreatyw|startow)|gravitrax|geomag|\bklej|dinozaur|wyścigówk|autobus|psi patrol|labyrinth|minecraft|science4you|\bnan optipro|mleko modyfikow|wyrzutni|\bnerf\b|resorak|zamek księż|kucyk|furby|pokémon|pokemon|malowanie po|zestaw artyst|sztucz\w* magiczn|kolorowani|koralik|\bflet|książk|bajk|\bjada\b|\blalk[aię]|puzzl|maskotk|pluszow|\blego\b|gra planszow|\bgr[ay]\b|kolorowank|dla dzieci|dziecięc|dziewczęc|"
               r"chłopięc|niemowl|pieluch|pieluszk|smoczek|lokomotyw|\btor\b|zdalnie sterowan|hot wheels|\bbarbie|majorette|bburago|squishy|"
               r"fisher[- ]price|playmobil|\blupilu|kaszk[ai] (mleczn|ryżow|zbożow)|\bbobovita|\bgerber\b|\bhipp\b|nutrici|\bbebiko|\bbebilon"),
    ("namai", r"\bmisk[aiy]\b|salaterk|półmis|\btalerz|\bkub(ek|ki|ków)\b|szklank|kieliszek|kieliszk|filiżank|dzban|\bgarn(ek|ki|ka|ków)\b|"
              r"patelni|rondel|tortownic|\bform[ay] (do|blach)|blach[ay] do|naczyni|pojemnik|stojak|desk[ai] do|\bnóż\b|\bnoże\b|sztućc|\błyżk|"
              r"widel|trzepaczk|\btark[ai]\b|mikser|blender|robot kuchen|maszynk|ekspres do kaw|ekspres ciśnien|młynek|czajnik|toster|frytkownic|gofrownic|opiekacz|"
              r"suszark|odkurzacz|żelazk|\blamp|oświetlen|świetln|\bled\b|bateri|akumulator|ładowark|głośnik|słuchawk|radio|termometr|\bzegar|"
              r"poduszk|kołdr|pościel|\bkoc\b|\bkoce\b|ręcznik(?! papier)|dywan|zasłon|firan|świec[aey]?\b|świeczk|podgrzewacz|znicz|bombk|"
              r"choink|girland|zawieszk|kokard|dekorac|ozdob|figurk(?!.{0,40}(czekolad|nadz|grześ|kinder|milka|wafl|\d+ ?g\b))|mikołaj(?!.{0,40}(czekolad|\d+ ?g\b))|świecąc|dekor|szopk|stroik|wian|"
              r"skarpet|rajstop|piżam|bokser|majtk|biustonosz|koszul|t-shirt|\bbluz|spodni|legginsy|kurtk|czapk|szalik|rękawic|kapci|\bbuty\b|"
              r"trzewik|klapki|kalosz|plecak|\btorb[aye]\b|torebk|walizk|portfel|parasol|narzędz|wkrętark|wiertar|szlifier|\bpiła\b|\bklucz|"
              r"\bparkside|silvercrest|\blivarno|\bcrivit|\besmara|kontroler|konsol|playstation|\bxbox|masażer|\bwag[ai]\b|lusterk|wieszak|"
              r"kosz (na|do)|organizer|pudełk|karnet|długopis|zeszyt|kredk|flamast|komplet|wałek|\bmata\b|krzes|stolik|półk|regał|"
              r"przedłużacz|żarów|kabel|uchwyt|\bsejf|nożyczk|kłódk|grzejnik|wentylator|oczyszczacz|nawilżacz|kamer|smartwatch|tablet|"
              r"laptop|telewizor|monitor|myszk|klawiatur|pendrive|karta pamięci|\btracer\b|dekoracyj|choinkow|świąteczn[ay] (dekor|ozdob|lamp)|sopel|kompozycj|ciśnieniomierz|wiadr|koszyk|sanki|maselnic|nadziewark|kartka|\belf\b|obraz|trymer|sylwestrow|zimne ognie|rakiet|wulkan|vulkan|petard|fajerwerk|termofor|obrus|spodek|haków|bitów|laminow|zapalniczk|nakładka na|wkład filtr|\bdafi\b|butelk[ai] (do|na|filtr|termi|szklan|sport)|wazon|ramk[ai] na zdj"),
    ("alkoholis", r"zlatý bažant|\btyskie\b|\bżywiec\b(?!.{0,10}zdrój)|\blech\b|\bwarka\b|\bharnaś|\bperła\b|\bokocim|\bheineken|\bcarlsberg|"
                  r"\bsoplica|\bżołądkowa|\bwyborowa|\bżubrówka|\bjack daniel|\bjameson|\bjägermeister"),
    # žaislai, virtuvė, kepimo priedai ir kt., kuriems pagrindinis žodis nežinomas (dažnai POLOmarket, Kaufland)
    ("vaikai", r"huśtawk|ciuchci|przytulank|wywrotk|\bbolid|masa plastyczn|bańk\w* mydl|\bmega bańk|polozaur|\bwelly\b|rummikub|\bblocki\b|"
               r"piłk\w* nożn|mały doktor|zestaw (małego )?(doktora|lekarza)|\bfarma\b.{0,30}(maszyn|zwierz|zabaw|traktor)|maszyny rolnicze|\bjednoroż|zdalnie sterowan"),
    ("namai", r"(?<!z )\bblach[aęy]\b|\bbieżnik|parownic|wycieraczk|kompresor|mikrowłók|nieprzywierając|\bpasek (męski|damski|do spodni|parciany)"),
    ("bakaleja", r"\blukier|\bposypk|dr\.? ?oetker(?!.{0,40}(pizz|ristorante|guseppe|feliciana))"),
    ("alkoholis", r"\bbudweiser\b|\bbudvar\b|\bpilsner urquell\b|\bkozel\b"),
    ("kosmetika", r"frezark\w* do (skórek|paznokci)|do skórek"),
]
STRONG += [tuple(x) for x in pl_dict.EXT.get("strong", [])]   # peržiūros metu pridėtos taisyklės (pl_extra.json)
STRONG_RX = [(c, re.compile(r, re.I)) for c, r in STRONG]

# žodžių pradžios -> kategorija (tikrinama pagal žodžio vietą pavadinime)
HEAD = {
    "vaisiai": "ziemniak kartof marchew marchwi cebul czosn pomidor ogórek jabł jabłk banan mandaryn pomarańcz cytryn limonk grejpfrut "
               "winogron gruszk śliwk brzoskw nektaryn morel kiwi mango ananas awokad granat arbuz melon truskaw malin borówk jagod "
               "porzeczk kaki= persymon kapust brokuł kalafior sałata sałaty rukol szpinak papryka papryki pieczark grzyb podgrzyb "
               "boczniak burak buraki seler pietruszk koper natk cukini bakłażan dynia dyni rzodkiew rzepa owoce owoc warzyw imbir "
               "batat pomelo liczi marakuj kokos pitaj kiwano granaty figa= ziemniaczk włoszczyzn avocado",
    "mesa": "kiełb mięs mięso wieprz wołow cielęc jagnię kurczak kurcz drób drobi indyk kaczk kaczka gęś gęsi perliczk pierś piersi udo= uda= "
            "udka udko podudzi skrzyd noga= nogi= schab karków łopatk boczek boczk żeberk polędwic szynk kiełbas parówk frankfurter "
            "kabanos salami pasztet wątrob wątróbk serca żołąd mielon kotlet golonk stek steki rostbef antrykot tuszk kaszank "
            "salceson mortadel baleron wędlin słonin smalec karkówk kiełbask konin dziczyzn sznycel pieczeń krakowsk kindziuk",
    "zuvis": "węgorz ryba ryby rybn karp łoso łosos śledź śledzi sledz dorsz mintaj morszczuk pstrąg makrel tuńczyk szprot sardyn "
             "halibut sandacz szczupak tilapi panga krewet kalmar małż ostryg krab surimi kawior ikra matjas matias flądr "
             "dorad okoń sum= śledziowe moskalik szprotk nototen pikling",
    "pienas": "mleko mleka ser= sery= serek serki= twaróg twarożek jogurt kefir maślank śmietan śmietank masło masła margaryn "
              "jaja jajk mozzarell mascarpone ricott feta gouda edam camembert brie parmez cheddar halloumi skyr "
              "danon serniczek śmietana tłuszcz benecol turek pleśni",
    "duona": "chleb bochen bochenek bułk bułeczk bagiet bagietk rogal rogalik croissant tortill pieczyw chałk bajgl pita= grzank sucharki tost "
             "kajzerk",
    "kulinarija": "sałatk zupa zupy barszcz krupnik żurek rosół bigos gołąbk pierog uszk uszka= kopytk klusk naleśnik krokiet pasztecik "
                  "wrap= hot= nudle nudlę lasagne lazanie danie dania sushi hummus surówk kebab burger zapiekank placki pyzy kotleciki "
                  "gulasz flaki leczo",
    "konditerija": "sernik makowiec piernik babk keks tort torcik pączk pączek drożdżówk strucl muffin babeczk eklerk rolad "
                   "panettone szarlotk bezy ciasto ciasta brownie stollen strucla sękacz rurk ciacho pinsa panini",
    "saldyta": "lody lód= frytki pizza mrożon",
    "saldumynai": "czekolad cukierk bombonier pralin baton żelk lizak landrynk krówk karmel wafl wafel wafelk ciastk ciasteczk "
                  "herbatnik pierniki pierniczk marcepan chałw raffaello ferrero toffifee delicje michałk mleczko ptasie kinder "
                  "draż trufl dropsy drops mentos cantuccini pianka guma= gumy= kalendarz mikołaj figurka słodycz",
    "uzkandziai": "chips chipsy chrupk prażynk paluszk krakers popcorn orzesz orzech migdał pistacj nerkow pestk słonecznik "
                  "nachos precl słomk",
    "bakaleja": "makaron spaghetti penne fusilli tagliatelle ryż kasz mąka mąki cukier sól= olej oliwa ocet przypraw pieprz "
                "płatki musli granola otręby drożdże budyń kisiel galaretk wanili cynamon bakalie rodzynk daktyl figi= suszon suska izolat "
                "miód makow mak= żelatyn barwnik kuwertur kukurydziane soczewic ciecierzyc kuskus bulgur kremy= krem=",
    "konservai": "sos sosy ketchup majonez musztard chrzan ćwikł koncentrat przecier passata konserw kiszon marynow dżem powidł "
                 "konfitur ogórki groszek fasola kukurydz oliwki pesto",
    "kava": "kawa kawy espresso cappuccino herbat herbatk herb= napar yerba kakao cafe= coffee",
    "gerimai": "woda wody sok= soki= soku= nektar napój napoje napoj oranżad lemoniad cola pepsi sprite fanta energet izoton "
               "syrop mus= musy= smoothie tonik kompot actimel muszyniank nałęczowiank cisowiank kropla",
    "alkoholis": "piwo piwa wino wina wódk whisk likier rum= gin= szampan prosecco nalewk brandy koniak cydr cider aperitif spirytus "
                 "radler bourbon tequila",
}
for _c, _ws in (pl_dict.EXT.get("head") or {}).items(): HEAD[_c] = (HEAD.get(_c, "") + " " + _ws).strip()
_HEAD = sorted(((w.rstrip("="), c, w.endswith("=")) for c, ws in HEAD.items() for w in ws.split()), key=lambda x: -len(x[0]))
EXTRA = set("wszystkie wszystkich produkty różne rodzaje rodzajów wybrane wybranych smaki smaków warianty kolory zestaw zestawy duży duża mały mała "
            "nowy nowa świeży świeża świeże polski polska polskie extra classic premium mini maxi xxl giga mega paka opak opakowanie".split())
PREP = {"z", "ze", "w", "we", "na", "do", "dla", "o", "od", "bez", "po", "pod", "lub", "i", "oraz", "a", "przy", "smaku"}
WORD = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
KNOWN_BRANDS = re.compile(r"\bK-(Stąd Takie Dobre|Classic|Gold Edition|Bio|Favourites|Take it Veggie|Purland|Free)\b|\bTANIO!?|"
                          r"\bChef Select\b|\bPilos\b|\bMarinero\b|\bGo Active\b|\bVital Fresh\b|\bKraina Wędlin\b|\bKraina Mięs\b|"
                          r"\bNasza Spiżarnia\b|\bMleczna Dolina\b|\bDobra Kaloria\b|\bBelbake\b|\bFreeway\b|\bSnack Day\b|\bAlesto\b|"
                          r"\bDeluxe\b|\bFavorina\b|\bOcean Sea\b|\bMilbona\b|\bPikok\b|\bSkiba\b|\bRzeźnik\b|"
                          r"\bMleczna Polana\b|\bMlekovita\b|\bMlekpol\b|\bKinder\b|\bPo Prostu\b|\bJak Dawniej\b|\bWędliniarnia\b|"
                          r"\bZaczarowany Ogród\b|\bNasze Smaki\b|\bMroźna Kraina\b|\bPlony Natury\b|\bAll Seasons\b|\bFurry Friends\b|"
                          r"\bKoci Domek Gabi\b|\bSokołów\b|\bŁowicz\b|\bKrakus\b|\bPudliszki\b|\bWiniary\b|\bTymbark\b|\bHortex\b|"
                          r"\bPiątnica\b|\bŁaciate\b|\bZielona Budka\b|\bE\.?\s?Wedel\b|\bWawel\b|\bGoplana\b|\bGrześki\b|\bPrince Polo\b|"
                          r"\bKubuś\b|\bBobo ?Frut\b|\bBoboVita\b|\bMichałki\b|\bKrówka Milanówek\b|\bSmakija\b|\bBakalland\b|\bPrymat\b|"
                          r"\bKamis\b|\bKotlin\b|\bRoleski\b|\bKrakowski Kredens\b|\bDolina Dobra\b|\bLuksja\b|\bZiaja\b|\bBielenda\b|"
                          r"\bTołpa\b|\bEveline\b|\bSoraya\b|\bDuda\b|\bMorliny\b|\bBerlinki\b|\bTarczy[nń]ski\b|\bIndykpol\b|\bDrosed\b|"
                          r"\bAnimex\b|\bGzella\b|\bBiałuch\b|\bSuempol\b|\bLisner\b|\bGraal\b|\bKrakowianka\b|\bSpomlek\b|\bZott\b|"
                          r"\bEloy\b|\bBacalis\b|\bLuminica\b|\bMajorette\b|\bNeutrogena\b|\bConchador\b|\bZaZiZo\b|\bBecky's\b|\bSence\b|"
                          r"\bDonegal\b|\bVavio\b|\bMomMe\b|\bSoxo\b|\bMustela\b|\bArganove\b|\bDiscreet\b|\bSyoss\b|\bGerlach\b|\bCarotina\b|"
                          r"\bCoca-Cola\b|\bNivea\b|\bWelly\b|\bHomla\b|\bLittlest Pet( Shop)?\b|\bSkarby Serowara\b|\bRefeel\b|\bPsi Patrol\b|\bFruktonada\b|\bKopernik\b|\bCafe d'Or\b|\bSmakowita\b|\bDan Cake\b", re.I)
if pl_dict.EXT.get("brands"):   # savaitinės peržiūros prekės ženklai
    KNOWN_BRANDS = re.compile(KNOWN_BRANDS.pattern + "".join(r"|(?<!\w)" + re.escape(b) + r"(?!\w)" for b in pl_dict.EXT["brands"]), re.I)


# retesni daiktai, kurių pagrindinio žodžio sąrašuose nėra (2026-12-23 „Kitos“ peržiūra)
LAST_CAT = [("vaisiai", r"jeżyn|physalis|pitaha[jy]|^por\b|klementynk"), ("mesa", r"ogonówk"), ("zuvis", r"\bmirun"), ("bakaleja", r"kurkum|\bgroch\b|soda oczyszcz|amoniak|borowik krojon"),
            ("saldyta", r"mieszanka zimowa"), ("konditerija", r"tiramisu|strudel"), ("pienas", r"almette|serenada"), ("konservai", r"antipasti"), ("saldumynai", r"w alkoholu|w likierze"),
            ("gerimai", r"ice tea|nestea|0,0 ?%"), ("alkoholis", r"guinness|\bargus\b|perlenbacher"), ("kosmetika", r"kreatyn|witamin"), ("gyvunai", r"zgrzebł|dla szczeni"),
            ("vaikai", r"kookyloos|(middle|tech) truck|smashers|hula ?-?hop|skakank|mojipops|sticki rolls|\bpopper\b|taczka|do piasku|łopata \+|^garaż|^domek|skala 1[:/]|k-pop|bańki|zielona sowa|dobranoc|\bnan nestle|auta\b|auto wyścig|atelier ?glamour|dla dziewcząt|pieczątk|ukulele|organy elektr|mikrofon|kolekcjoner|luminki|wóz strażack|stitch|\bserso\b"),
            ("namai", r"akcesoria|spryskiw|płyn zimowy|gaśnic|drabin|bagażnik|wózek na|brytfann|soda ?stream|bluza|kardigan|polar męsk|naszyjnik|przewody|kołnierz|wkład zalew|wiatraczek|tasiemk|taśma|osłona|aparat|zestaw (obiad|płyt|kołk|do sprz)|kołków|fontann|generator|wilgoci|głowa do")]


# kai pavadinime liko tik prekės ženklai („Coca-Cola, Fanta, Sprite“)
BRAND_CAT = [("gerimai", r"coca[- ]cola|\bpepsi\b|\bfanta\b|\bsprite\b|mirinda|schweppes|\bkinley\b|\b7 ?up\b|oshee|red bull|\bmonster\b(?=.*\d ?m?l)|monster (energy|ultra)|hellena|cisowianka|ustronianka|piccolo"),
             ("saldumynai", r"ferrero|\bmerci\b|knoppers|\bmentos\b|\bmilka\b|\bkinder\b|\bwawel\b|michaszki|fruktonada|\bskittles\b|\bsnickers\b|\btwix\b|\bmars\b"),
             ("bakaleja", r"pasta la vista|\blubella\b"), ("gyvunai", r"\bwhiskas|\bfelix\b|\bpedigree")]


def _head_cat(tok):
    for w, c, exact in _HEAD:
        if (tok == w) if exact else tok.startswith(w): return c
    return None


class Vocab:
    """Bendriniai lenkiški žodžiai (rašomi mažąja raide kituose pavadinimuose arba esantys žodyne) – visa kita didžiąja raide yra prekės ženklas."""
    def __init__(self, names, extra=()):
        self.low, caps = set(), set()
        for n in names:
            if n.upper() == n: continue
            for k, t in enumerate(WORD.findall(n)):
                if t.islower(): self.low.add(t)
                elif k: caps.add(t.lower())
        self.brandish = caps - self.low   # rašomi tik didžiąja raide – greičiausiai prekės ženklai
        self.low |= set(extra) | EXTRA

    def generic(self, t):
        l = t.lower()
        if l in self.low or l in PREP or _head_cat(l) is not None: return True
        # žodyne esantis daiktavardis („Materac“, „Portfel“, tiksliai įrašytas „Koc“) – ne prekės ženklas
        return (len(l) >= 4 or l + "=" in pl_dict.WORDS) and bool(pl_dict.word(l))

    def split(self, name):
        """-> (bendriniai žodžiai, prekės ženklai) – ženklai lieka originalūs."""
        n = KNOWN_BRANDS.sub(lambda m: " ", name) if not name.isupper() else name
        brands = [m.group(0).strip() for m in KNOWN_BRANDS.finditer(name) if not m.group(0).upper().startswith("TANIO")]
        toks = WORD.findall(n); allcaps = name.upper() == name; gen = []
        for k, t in enumerate(toks):
            # didžiosiomis parašytas žodis mišriame pavadinime – prekės ženklas („SMAKOWITA Margaryna“, „ALMETTE Puszysty serek“),
            # nebent kitur jis rašomas mažosiomis ar yra pagrindinis prekės žodis
            if not allcaps and len(t) >= 4 and t.isupper() and t.lower() not in self.low and _head_cat(t.lower()) is None:
                brands.append(t); continue
            if self.generic(t) or t.islower(): gen.append(t); continue
            if len(t) == 1: continue
            if allcaps:
                (brands if t.lower() in self.brandish else gen).append(t); continue
            if k == 0 and not (len(toks) > 1 and not toks[1].islower()):
                gen.append(t); continue
            brands.append(t)
        return gen, list(dict.fromkeys(brands))


def classify(name, vocab=None, lt_cat=None, store=""):
    n = name.lower()
    c = next((c for c, rx in STRONG_RX if rx.search(n)), None)
    if not c:
        toks = [t.lower() for t in (vocab.split(name)[0] if vocab else WORD.findall(name))]
        core = []
        for k, t in enumerate(toks):
            if k and t in PREP: break
            core.append(t)
        c = next((x for x in map(_head_cat, core) if x), None) or next((x for x in map(_head_cat, toks) if x), None)
        if not c:
            # sudėtiniai: „krem orzechowy“, „owoce morza“…
            if re.search(r"owoce morza", n): c = "zuvis"
    if not c and lt_cat != "kita": c = lt_cat
    if not c: c = next((x for x, rx in LAST_CAT if re.search(rx, n)), None)
    if not c: c = next((x for x, rx in BRAND_CAT if re.search(rx, n)), None)
    if c == "vaisiai" and re.search(r"kiszon|konserw|marynow|w (puszce|słoiku|zalewie|syropie)|krojone", n): c = "konservai"
    if c == "vaisiai" and re.search(r"suszon|kandyzow", n): c = "bakaleja"
    if c == "mesa" and re.search(r"\bpizz", n): c = "saldyta"
    if c in FOOD and c not in ("saldyta", "alkoholis", "gerimai", "kava") and re.search(r"mrożon|mrozon", n): c = "saldyta"
    if not c: c = lt_cat or "kita"
    if store == "Rossmann" and (c in FOOD or c == "kita") and not re.search(r"herbat|kawa|czekolad|baton|cukierk|napój|sok\b|przekąsk|chips|żelk|orzech", n): c = "kosmetika"
    if store in ("Action", "Aldi") and c == "kita": c = "namai"      # Aldi be skyriaus lieka fejerverkai ir namų prekės
    return c


SIZE = re.compile(r"(?<![\w,])(?:\d+(?:[.,]\d+)?\s*[x×]\s*)?\d+(?:[.,]\d+)?\s*(?:kg|g|mg|ml|cl|l|szt\.?|sztuk[ia]?|cm|mm|m|elementów|elementy|elem\.?|el\.?|"
                  r"pak|tabl\.?|kaps\.?|W|V|mAh|plast(?:ry|rów)?|porcj[ie]|rolk[ia]?|listk[ió]w|par[ay]?)(?![\w])\.?", re.I)
