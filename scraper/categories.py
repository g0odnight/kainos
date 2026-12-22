"""Prekių kategorijos pagal pavadinimą.
Regex taikomi normalizuotam pavadinimui (mažosios raidės, be lietuviškų diakritikų).
Tvarka svarbi: tikrinama iš eilės, laimi pirma tinkanti taisyklė."""
import re, unicodedata

# Rodymo tvarka programėlėje
META = [
    ("vaisiai", "Vaisiai ir daržovės", "🥦"),
    ("mesa", "Mėsa ir mėsos gaminiai", "🥩"),
    ("zuvis", "Žuvis ir jūros gėrybės", "🐟"),
    ("pienas", "Pieno gaminiai ir kiaušiniai", "🥛"),
    ("duona", "Duona ir kepiniai", "🍞"),
    ("kulinarija", "Kulinarija", "🥗"),
    ("konditerija", "Konditerija", "🎂"),
    ("saldyta", "Šaldytas maistas", "🧊"),
    ("saldumynai", "Saldumynai", "🍫"),
    ("uzkandziai", "Užkandžiai ir riešutai", "🥨"),
    ("bakaleja", "Bakalėja", "🍝"),
    ("konservai", "Konservai ir padažai", "🥫"),
    ("kava", "Kava, kakava, arbata", "☕"),
    ("gerimai", "Gėrimai", "🥤"),
    ("alkoholis", "Alkoholiniai gėrimai", "🍷"),
    ("vaikai", "Kūdikių ir vaikų prekės", "🍼"),
    ("gyvunai", "Prekės gyvūnams", "🐾"),
    ("kosmetika", "Kosmetika, higiena, sveikata", "🧴"),
    ("buitine", "Buitinė chemija ir popierius", "🧽"),
    ("namai", "Namai, laisvalaikis, įrankiai", "🧰"),
    ("augalai", "Gėlės ir augalai", "🌱"),
    ("kita", "Kita", "🛒"),
]

# (kategorija, regex) – tikrinimo tvarka
RULES = [
    # tikslūs išimčių atvejai (prieš bendras taisykles)
    # 2026-12-23: naujų parduotuvių (Aibė, Čia, Kubas, Koops…) pavadinimai ir ilgai likusios klaidos
    ("kosmetika", r"(^(?!.*(gaivikl|aut\.|skalb|sk\.|minkst|valikl|kvapik|zvak)).*(parfum|perfum)|salinantis tonik|\bcosrx\b|it's skin|lakstin\w* .{0,20}kauk|got2b|\belseve\b)"),
    ("gyvunai", r"(\bkac\.? ?ed|\bsun\.? ?ed|prima dog|prima cat)"),
    ("namai", r"(\btwig\b|dirbtin\w* (sakel|gel|augal)|dvelksm|^sviestine\b(?!.* (bandel|kopustai|\d+ ?g)))"),
    ("duona", r"(sviestaini)"),
    ("vaisiai", r"^(krapai|bazilikas|petrazoles|laiskiniai|metos|rozmarinas|salotos|ciobreliai|kalendra)\b.{0,20}vazonel"),
    ("bakaleja", r"(citrinin\w* (pipir|zol)|citrinu rugst)"),
    ("uzkandziai", r"(^(?!.*(aliejus|sausain|duon|bandel|batonel)).*moliugu (branduol|sekl)|brusket)"),
    ("konservai", r"(pupel\w* .{0,20}padaze|(letai )?kept\w* .{0,20}pomidorai)"),
    ("konditerija", r"^(?!.*(saldyt|tesl|sausain)).*\bbandel(e|es) su\b"),
    ("mesa", r"^(?!.*(sumust|salot|sunims|katems|\bed|sriub|makaron|traskuc|ryzi)).*\b(vistien|kalakutien|jautien|kiaulien)\w* .{0,12}(file|sprandin|krutinel|slaunel)\w* (keps|gabal)"),
    ("gyvunai", r"(\bsheba\b|skanest\w* (kat|sun)|primacat|(edal|maist)\w* .{0,25}(katems|kaciuk|sunims|suniuk))"),
    ("vaikai", r"(\bhipp\b|\bponn\b|\borganix\b|^sauskeln|marmaluzi)"),
    ("buitine", r"((?<!laikiklis )(popierini|vienkartini)\w* ranksl|kanalizacij|balinimo priemon)"),
    ("namai", r"(^(lekste|salotine|saldainine|sausainine|padazine)\b|arbatinuk|kavinuk|(vonios|virtuvin\w*) ranksl|ranksluost\w*,? .{0,15}\d+ ?x ?\d+ ?cm|medzio angl|briketai|uzdegikl|degikliams|ziebtuvel|ugnies idegtoj|bengalisk|^element(ai|ams)\b|\belementams\b|\bvaz(a|os|ele)\b|atviruk|aso+tis|pedynems|\b(salikams|skaroms)\b)"),
    ("saldyta", r"(^sausainiu ledai|ploimbyr|\bserbet(as|ai)\b)"),
    ("alkoholis", r"^(?!.*(degtin\w* stikl|saldain|sok|skonio|marin|sausain|padaz)).*\b(degtine|viskis|konjakas|brendis|dzinas|tekila|likeris)\b"),
    ("mesa", r"(\bserrano\b|sparneliu tulp)"),
    ("kulinarija", r"(salotu dubenel|susiu rinkin|\bsusiai\b|\bsusi\b|dumplain)"),
    ("bakaleja", r"(maistini\w* daz|tortu? (pagrind|paploc)|grudu misin|(?<!pizza )(?<!pica )dr\.? ?oetker(?!.{0,30}(ristorante|guseppe|\bpic))|(?<!saldyta imbierine )sausaini\w* (tesl|misin)|\bklingai\b|obuoliu act(as|o)|bulviu virtinuk|gnocchi|maistine soda|javinuk|\bfoxi\b|kakavin\w* (kriaukl|rutul)|ustukiu malun|(sauleg|raps)\w*\b.{0,25}\baliejus\b)"),
    ("saldumynai", r"^(?!.*(kudik|vaikams|gerber|\bmen\b|sunims|sunu |katems|form(a|os|el|u)|kepimo|dekoracij|saldyt|tesl|tort|ledai|ledu\b|sausainiu sk|saldainiu sk|kava\b|gerim|sprei|indas|dezute(s|ms) saus)).*\b(saldaini(ai|u|ams|ui|s)|saldainis|sausaini(ai|u|ams))\b"),
    ("saldumynai", r"(sokoladin\w* kiausin|kiausin\w* su (kremu|siurpriz)|glaistyti zefyr|jelly bean|mynthon|\bhalls\b|\bricola\b|biskvitin\w* grybuk|riesut\w* kremas|pusrytiniai gaidelis)"),
    ("duona", r"(^(?!.*(traskuc|uzkand|gira|pyrag|tort|keks|kuciuk|marcipan|knyga|rinkinys|salot|saldyt|birzu duona|joniskio duona|mais(as|el)|prietais|forma|deze|deklas|misin)).*\bduona\b|barankel|raguoli)"),
    ("konditerija", r"(^(?!.*form).*\bspurg(a|os|yt)|ekleras|eklerai|plokstain|madeleine|sakociams|skrudelyn|skruzdelyn|\bpyne su|zagarel|biskvitas|^(?!.*(form|dezut|zvak|padekl|skonio|sk\.|virsune|saldain|dekor|saldyt)).*\btort(as|ai)\b|^(?!.*(form|misin|tesl|skonio|sk\.|padekl|saldyt|batonas)).*\bpyragas\b)"),
    ("mesa", r"(\blasini|^(?!.*(traskuc|\bsk\.|salot|saldyt|sunims|katems|konservuot)).*(sonkaul|liezuv)|^(?!.*(saldyt|sumust|salot|sun|kat|sriub|makaron|sk\.|zaisl)).*\b(antienos|visciukas|kiaul\w* zand)|(kark|nematek|mesin|kepen|kiaul|vistien)\w* .{0,20}vyniotin|rukyt\w* .{0,25}uzkandziu|(vistien|visciuk)\w* kepsnel|klaipedos maist)"),
    ("mesa", r"^(?!.*(sumust|sunims|sunu|katem|kaciu|desr\w* sk|salot|koldun|\bpic|surio desr|surio.{0,10} desr|pik-?nik|kebab|kruasan|bandel|tesloje|sriub|garstyc|padaz|peil|pjaust|zaisl)).*\bdesr(a|os|eles|elems|oms|eliu)\b"),
    ("zuvis", r"^(?!.*(saldyt|kat|sun|sumust|salot|sriub|skonio traskuc)).*(\bsam(o|u)\b.{0,15}(file|pjausn|kepsn)|siuliu fil|sikiu fil|\bsulke\b|\bpolak|pangasij|juostuotuju|surimio? |krabu lazdel|^zuvies|^tun(ui|as|ai|o)\b|\bzigmas\b)"),
    ("pienas", r"(pik-?nik|^(?!.*led(ai|u)\b).*(saldint|sutirstint|kondensuot)\w* .{0,30}pien(as|o|ui)|riebalu misin|philadelphia|^desertin\w* varsk|actimel|jogurt\w* gerim)"),
    ("pienas", r"^(?!.*(skonio|sk\.|traskuc|uzkand|sausain|trapuc|sumustin|kreker|kukuruz|pupel|alyvuog|obuoliu suris|galvos|kiaul|duon|bandel|rutuliuk|salot|katem|sunim|peil|lent|pjaust|rinkinys su|^rinkinys|vynas|zaisl)).*\bsur(is|iai)\b"),
    ("kulinarija", r"^(?!.*saldyt).*(didzkukul|misrain|suktini?nuk\w* su|\bblyneli)"),
    ("gerimai", r"(nealkohol)"),
    ("uzkandziai", r"(^(?!.*priesk).*\btrask\.|pomsticks|trapuci|kukuruz\w* .{0,3}(rutuliuk|spragin)|spragin\w* kukuruz|surio skonio (spragin|kukur)|surio kamuol|^(?!.*(arbat|tyrel|duon|dribs|kose|batonel|musli|sunims|katems|keks|pyrag|sausain|aguonu mas)).*dziovint\w* .{0,25}(vaisi|slyv|spanguol|mang|abrikos|datul|figos|vysn|anan|obuol|duonvaisi)|(slyvos|spanguoles|abrikosai|datules|figos) dziovint)"),
    ("konservai", r"(^(?!.*(\btun|skumbr|sardin|lasis)).*savo sultyse|^(?!.*sriub).*(nulupt|lupt|smulkint|pjaustyt|trint|konservuot)\w* .{0,20}pomidor|konservuot\w* .{0,20}(darzov|persik|vaisi|anan|kriaus|obuol|pupel|kukur|zirn)|marin\w*oti (burokel|kaukel|agurk|pomidor|svogun|cesnak)|^(?!.*(sriub|barsc)).*raugint\w* (kopust|agurk|burokel)|\bdzemas\b|\bdzemai\b|sviestin\w* .{0,25}pupel|pievagryb\w* bonduelle|ketchup|^(?!.*(\bsu kecup|traskuc|skonio|\bsk\.)).*kecup|humus|^(?!.*(makaron|koldun|\bpic|salot|sumust|kepsn|indel|indas|puod|samt)).*\bpad(az|ez)(as|ai|ams|ui|us)\b|paprika .{0,15}idaryt)"),
    # 2026-12 peržiūra: dažnos klaidos (prieš bendras taisykles)
    ("kosmetika", r"(micelin|valom\w*\.? ?tonik|gaivin\w*\.? ?tonik|veido tonik|\btonikas (veid|odai))"),
    ("vaikai", r"(slaim|\bnuo \d+ ?men|\b\d+ ?men\.? ?\+|kudikiu|\bsemper\b)"),
    ("gyvunai", r"(\bed\. kat|kons\. ed|ed\. sun|\bedal)"),
    ("namai", r"(\bbokal|\busb\b|adapter|ikrovikl|ikrov\.? ?laid|kabel|galvuciu rinkin|atsuktuv|indu (biriems|rinkin|komplekt)|maisto produktams rinkin)"),
    ("alkoholis", r"(krupnik)"),
    ("konditerija", r"(cannoli|kanoli)"),
    ("vaisiai", r"(salotu misin)"),
    ("zuvis", r"(silki\w* fil|silkes fil)"),
    ("mesa", r"(visiuk|saltien|viščiuk)"),
    ("gerimai", r"kisiel.*\b\d+([.,]\d+)? ?l\b"),     # skystas kisielius buteliuose
    ("bakaleja", r"(kisiel)"),
    # pavadinime yra „maisto“ žodis, bet prekė ne ta (2026-11 peržiūra)
    ("namai", r"(zvak|zvakut|kepsnine\b|spaustuv|smulkintuv|skustukas|\bindelis\b|pjaustykl|in\.? ?sviestui|sviestuv|kekso forma|kiaurasamt|silik\. forma|dekor\.? vais|uogu sakel|kavamal|kostium|decoris|kilimelis susiu|\bgrandikl)"),
    ("namai", r"^(?!.*(tesl|misin|\d+ ?g\b)).*kepimo (rinkin|rink\.|indas|irank)"),
    ("vaikai", r"(\bzaid\.|zaislas|zaislin|gerardo|\bspire\b|interaktyv|slaimo|smashers|lav\. rink|automod|traktori|siuksliavez|autovez|games for fun|car ?mania|\bkrass\b|lenkt\.? automobil|\bkosmos\b|captivz|constructor|playgro|plastilin|play.?doh|\bwelly\b|motociklas)"),
    ("kosmetika", r"(von\.? druska|vonios druska|lakst\.? kauke|veido kauke|pl\.? ?aliejus|plauku aliej|pedu sviest|kosmet\.? rink|kosmetikos rinkin|makiazo valikl|kirpimo masinel|kondicion\. elseve|pl\.? kondicion)"),
    ("buitine", r"(aut\.? ?gaiv|auto\.? oro gaiv|autom?\.? oro gaiv|autom\.? kvapas)"),
    ("saldumynai", r"(kinder surpri|^(?!.*gerber).*sviest\w*\.? sausain|sausainiai su sviest|saus\. .*su sviest|kiausiniu sausain|\boreo\b|sokoladine eglut|saldainiai .*\bgin\b|sald\.? rink|sokoladinis (kaledu )?senel)"),
    ("pienas", r"(sur(is|io) su viski|augalin\w* (kremas|rieb)|augaliniais rieb|creme cuisine)"),
    ("konservai", r"(padaz\w* .*(whisk|bourbon))"),
    ("saldyta", r"(plomb\.|plombyr)"),
    ("alkoholis", r"(spirtinis gerimas|(?<![\d,.])[1-9]\d?(?:[.,]\d)? ?% alk)"),
    ("zuvis", r"(samu plesik|\bsamu\b)"),
    ("mesa", r"(kulseliu mes)"),
    ("gerimai", r"^(?!.*dantu).*\bcola\b"),
    ("kava", r"(^arb\. (?!zvak))"),
    # grupinės nuolaidos (dažnai naudininku: „padažams“, „sūriams“, „vaikų maistui“)
    ("konservai", r"(padazams|kecupui|mutti)"),
    ("vaikai", r"(vaiku maist|vaiku prieziur|tommee|marmaluzi)"),
    ("kosmetika", r"(prezervatyv|lubrikant|\btaft\b|oral-b|sukuosenos formavimo)"),
    ("buitine", r"(buitin\w* chemij|coccolino|arbre vert|acappella|lappel)"),
    ("gyvunai", r"(optimeal|pavadel)"),
    ("namai", r"(automobili\w* (prek|prieziur)|automobiliniams|ledo grandikl|sniego sepet|maisto laikymo|maisto ruosimo (irank|priemon|medziag)|virtuves (prek|reikm)|klijams|tvirtinimo|dovanu pakavimo|kalendoriams|kaledine apranga|kaledinia?i? nykstuk|vienkartin\w* (dezut|irank|ind|lekst)|tortu padekl|daugkartinio naudojimo|varikliu alyv)"),
    ("mesa", r"(fasuotai mesai|krekenavos gaminiams|mazeikiu mesine|nematekas|giminiu produkcija)"),
    ("pienas", r"(suriams|pelesiniams)"),
    ("zuvis", r"(\btunams|sukutes)"),
    ("saldumynai", r"(saldumynams|saldumynai geisha|hematogen|magic of winter)"),
    ("bakaleja", r"(sausi[ae]ms pusryciams|sultiniams|sultiniai|sriuboms|(produkcij\w*|visai|produktams).{0,30}(maggi|knorr|santa maria|bonduelle|oetker|gourmet green|bornibus)|(maggi|knorr|bonduelle|oetker|bornibus).{0,20}produkcij|\bmedui\b)"),
    ("uzkandziai", r"(\bo!?nuts)"),
    ("gerimai", r"(\bgirai\b)"),
    ("vaikai", r"((?<!kirpimo )masinel|traukin|kaladel|gelezinkel|virtuvel|vagonel|lavinam|ridenimo|teleskop|sraigtaspar|kvadrokopter|nuotoliniu budu valdom|muzikos instrument|klavisin|sintezator|zemelap|mokomas|walkie|spalvoti piestuk)"),
    ("namai", r"(^(?!.*(zaisl|lego)).*(siurbl|valytuv|plaktuk)|uzuolaid|sildytuv|kilimas|irigator|kraujospud|masazinis pistolet|kompresor|pledas|paltas|puodu rinkin|klimato stotel|kroviklis|kedut|sluot|plakikl|trintuv|tualeto reikmen|paklode|rakt\w* pakabuk|puosu rinkin)"),
    ("saldumynai", r"(roulette|ritineliai|karamele su pieno|surio sausain)"),
    ("vaisiai", r"(^(?!.*(jogurt|varsk|dziovint)).*silauog)"),
    ("buitine", r"(nosinait)"),
    ("duona", r"(riestain)"),
    ("alkoholis", r"(^rinkinys nr)"),
    ("buitine", r"(valymo (pasta|priemon|servet|milt)|cillit|mr\.? ?soda)"),
    ("bakaleja", r"(stiklin\w* makaron)"),
    ("konservai", r"(sur\w*.{0,30}(pad\.|padaz))"),
    ("uzkandziai", r"(cheetos|doritos|sauleg\w*(?! aliej)\b(?!.{0,10}aliej)|traskuc)"),
    ("saldumynai", r"(^vafl|\bvafliai\b)"),
    ("pienas", r"(lyd\.? ?(ruk\.? ?)?sur|ruk\.? ?lyd|lydytas suris)"),
    ("augalai", r"(^(?!.*lego).*(\brozes\b|chrizantem|frezij|\bskint(?:os|u)\b|(?<!sparneliu )tulpes))"),
    ("saldumynai", r"(advento kalendoriai$|advento kalendorius .{0,30}(sokolad|kinder|milka|lindt|kit kat|ferrero|saldain)|tepamasis kremas|nutella|skanestu rinkin)"),
    ("alkoholis", r"(chardonnay|merlot|sauvignon|cabernet|riesling|cremant|appassimento|primitivo|tempranillo)"),
    ("zuvis", r"(pleksn|argentin|austres|sardines|sardin)"),
    ("mesa", r"(\bantis\b(?!\.)|anties)"),
    ("kulinarija", r"(kebabas|pietu rinkin|^(?!.*milt).*tempura|\bsusi\b)"),
    ("bakaleja", r"(tapijok|kataifi|\bfilo\b|^(?!.*saldyt).*\btesla\b)"),
    ("duona", r"(prancuziski batonai|batonai\b)"),
    ("vaisiai", r"(baklazan(as|ai)\b|(?<!dziovinti )\bmangai\b|salota iceberg|\bsalota\b)"),
    ("buitine", r"(valymo putos|kvapui|demems|tirpikl|valymo irengin)"),
    ("vaikai", r"(lipduk|automodel|automobilio model|modelis 1:|pies\. rinkin|piesimo rinkin|play-doh|littlest pet|slime|gleiv|mokyklin|^(?!.*(sald|sokolad)).*kamuol|\blel(e|ems|es|iu)\b|vienarag|mikroskop|eksperiment|paspirtuk|arkliuk|clementoni|mini brands|miniatiur|^(?!.*(sokolad|kinder|smarties|kit kat|saldain|favorina)).*figurel|zaisl|\blego\b|delion|konstrukt|kurybinis rinkinys|kurybos rinkin|hot wheels|barbie|stalo zaidim|\brc\b|balansinis|spalvinimo|plius\.|pliusin|kemperis|robotas|magnetuk|\d+ m\+)"),
    ("pienas", r"(\bkiausiniai\b|kiausiniu \d|kefyro gerim|pieno gerim|kastinys)"),
    ("saldyta", r"(alaus tesloje|\bledai\b|\bledams\b|\bledu\b(?! saldain))"),
    ("kulinarija", r"(\bkibin(as|ai)\b|sumustinis\b|kebabo)"),
    ("duona", r"(plesomosios bandel|brioche)"),
    ("konservai", r"(konservuoti|marinuoti .{0,30}agurk|sviestines pupel|pomidoru pasta|krienai|remulad)"),
    ("mesa", r"(servelat|sardel|kabanos|varliu slaunel)"),
    ("saldumynai", r"(saldumynu rinkin|saldainiu rinkin|saldiniu rinkin|ledinuk|celebrations|snow balls)"),
    ("buitine", r"(avalynes|impregnant|namu kvap|automobiliu kvap)"),
    ("namai", r"((torto|pyrago|keksiuk\w*|kepimo|sausainiu) form|^(?!.*(vaik|kudik|huggies|pampers)).*(kepur|pirstin|salikas|ausines|gobtuv|beret|slepet|kojin|apatiniai|marskinel|trumpik|kelnait|pizam|bokser|liemenel|megztin|striuk|dzemper|kelnes|marskiniai|tampres|pedkelnes|chalat|sortai)|(?<!pl\. )(?<!plauku )dazai|drob(e|iu)|pakabai|pjovimo|slifav|kombain|lygintuv|klaviatur|\bpele\b|fotoaparat|patefon|knyg|aukst\w* slegio|kaledin(e|es|iai|is) (dekor|egl|papuos|kepur)|dekoracij|girliand|dirbtine eglut|egles virsune|eglutes papuos|dubenel|tortine|\bsamtis|serviravimo|zirkles|atidarytuv|asotis|gertuve|termo |kanceliar|tusinuk|piesimo|kaledu senis su)"),
    ("duona", r"(\bbatonas\b|prancuziskas batonas|bagete)"),
    ("bakaleja", r"(pagalveles|kukuruzu dribs|avizin)"),
    ("gyvunai", r"(katem|kates\b|kaciu|kaciuk|katei\b|\bsun(ims|u|ys|iui|eliams)\b|sunim|sunu\b|gyvun|pasaras|pasaro|kraik|grauzik|papug|akvarium|pedigree|whiskas|felix|friskies|purina|kitekat|chappi)"),
    ("vaikai", r"(kudik|sauskel|vystykl|zinduk|pampers|huggies|nuo \d+ men|vaikisk|vaikams)"),
    ("buitine", r"(\bw5\b|svaros prek|skalb|indaplov|ploviklis|plovikl|valikl|minkstikl|balikl|dezinf|kalkiu|\bwc\b|siuksliu|maiseli|kempin|sluost|\bariel|\bpersil\b|lenor|fairy(?! things)|finish|domestos|vanish|calgon|\bcif\b|purio|formil|silan|tualetinis popier|popierinis ranksl|servetel|kvapikl|oro gaiv|allin ?(1|one)|\bdiscs\b|folija|kepimo popier|maistine pleve)"),
    ("kosmetika", r"(sampun|kondicionier|\bmuil|dantu|burnos|dezodor|antiperspir|kosmet|veido|rank(u|ų) krem|kuno|losjon|plauk|skutim|skustuv|higien|\bvatos|vatos|paklotel|tamponai|ikl(u|i)ot|kvepal|tualetinis vanduo|sensodyne|colgate|nivea|gillette|dus(o|ui) (gel|zele)|duso zel|vonios|nagu|lupu|makiaz|pastiles)"),
    ("augalai", r"(\begle\b|eglut(e|es)\b(?!.{0,20}(sokolad|saldain))|egle |kenis|puansetij|selagin|phalaenops|orchid(?!.{0,8}vanil)|\bgel(e|es|iu)\b|vazon|augal(?!in)|puokst|sodinuk|trasos|zemes misin|tulpi|amarili)"),
    ("namai", r"(akumuliator|grezt|slifuokl|\bpjuk|irankiu|irankis|parkside|silvercrest|ernesto|livarno|crivit|lupilu|esmara|lempa|lemput|zibint|girliand|baterij|kabel|patalyn|pagalv|antklod|rankslu|chalat|kojin|marskin|kelnes|striuk|\bbatai|slepet|zaisl|zaidim|\blego|\blel(e|es)\b|keptuv|puod(as|ai|ukas)|peili|\bindai\b|lekst|puodel|stiklin|taure|termos|zvak|dekoracij|elektrin|maisytuv|virdul|gruzdintuv|svarstykl|laikrod|kuprin|lagamin|dvirat|pieno putu|rinkinys martinelia|dollhouse|gabby|stitch|frozen|magic studio)"),
    ("alkoholis", r"(\bvyn(as|o|ai|u)?\b(?!uog)|vynas|sampan(?!.{0,10}skonio)|\balus\b|\balaus\b|degtin|\bviski|whisk|konjak|brendis|brandy|\bromas\b|\bgin\b|dzinas|likeris|likerio|trauktin|sidras|\bvodka|prosecco|martini|stiprus gerim|spiritin|captain morgan|tekila)"),
    ("kava", r"(kava|kavos|kavine|lavazza|jacobs|nescafe|paulig|pellini|dallmayr|arbat|kakava|kakavos (milt|gerim)|cikorij|karstas sokoladas)"),
    ("gerimai", r"(gerim|sultys\b|sulciu|nektar|vanduo|vandens|mineralin|limonad|gira\b|\bcola\b|coca|pepsi|fanta|sprite|energin|tonik|kokteil|smoothie|kombuc|depozit|nealkohol|tymbark|oshee|izotonin)"),
    ("uzkandziai", r"(trasku|traskios|\bcips|chips|popcorn|spragesi|krekeri|snack|lay.?s|pringles|estrella)"),
    ("bakaleja", r"(prieskon|makaron|lakst|ramen|nudel|sultinys|buljon|\bpadaz(as|ai)\b|marinat|kosė .*knorr|kose .*knorr)"),
    ("saldyta", r"((?<!at)saldyt(?!uv)|\bledai|ledai|\bledu\b|plombyr|\bpica|picos|koldun|virtiniai|ceburek|panzerotti)"),
    ("kulinarija", r"(kulinar|apkepel|rizotas|\bsalotos\b(?! lap)|salotos,|\bsalotu\b|susi\b|sushi|griliu? visti|kepta visti|paruostas maist|patiekal|cepelin|balandel|vedarai|kugel|suktinuk|wrap|kotlet|\bblynai|\bplovas|sriuba(?!.{0,20}(sausa|koncentr|kub))|paruosti valgyti|vitello|lasagn|lazanij)"),
    ("zuvis", r"((?<!lie)zuv|lasis|lasiu|lasisa|lasisos|silk|krevet|ikrai|\bikr(ai|u|us|ams|ais)\b|tun(as|ai|u)\b|sprot|skumbr|strimel|menk|upetak|karpi|lydek|kalmar|midij|krab|surimi|juru ?geryb|wide ocean|\beser|juri?nis eser|ersket|\bstint|omar|astuonkoj|polok|heke|tilapij|dorad|lasis)"),
    ("mesa", r"(mes(a|os)\b|mesos|visti|vistuk|visciuk|kiauli|jautien|versien|aviena|antien|kalakut|triusi|zverien|sernien|elnien|desr|sosis|kumpi|skiland|\bsonin|\bfars|kepsnin(?!e\b)|saslik|broiler|blauzdel|sparnel|kepenel|pastet|saliam|salami|mortadel|chorizo|prosciutto|iberico|bekon|vytint|nugarin|pjausn|mente\b|sprandin|karbonad|paukstien|\bfile\b|\bfile )"),
    ("pienas", r"(pien(as|o)(?!.{0,25}sokolad)|\buht\b|jogurt|kefyr|varsk|sur(is|io|iu|iai|elis|eliai)|sureli|sviest|grietin|kiausin|margarin|pudingas|mocarel|mozzarel|\bfeta\b|parmez|parmigiano|gouda|cheddar|maskarpon|mascarpon|rikota|ricotta|ayran|pasukos|rugpien|tvarog|glaistyt|lydytas|brie\b|camembert|gorgonzol)"),
    ("konditerija", r"(panet|pandoro|profitrol|sluoksniuot|tortas|\btort(o|ai|eliai|elis)\b|pyrag|keks|eklera|beze|spurg|kibin|desert|stolen|meduol|vyniotin|ruletas|tiramisu|kuciuk|sakot|bandel(e|es) su|cinamonin|kruasan|croissant)"),
    ("saldumynai", r"(sokolad|saldain|sausain|vafl|zefyr|marmelad|guminuk|kramtom|karamel|batonel|iriso|halva|praline|triufel|lindt|milka|kinder|ferrero|raffaello|toblerone|snickers|twix|\bmars\b|bounty|m&m|haribo|\bruta\b|marcipan|pinigeliai|\bnuga\b|drazes|draze|advento kalendorius|cukrines lazdel|lazdele ?mega)"),
    ("bakaleja", r"(cukruot|aliejus|aliejaus|sekl(u|os) aliej)"),
    ("duona", r"(baget|duon|grudaini|batonas|\bbaton\b|bandel|bandut|raguol|ciabat|bagete|\bbagel|tortilij|lavas|\bpita\b|skrebuc|tosto|kepinys|kepiniai|plutele|sumustiniu)"),
    ("uzkandziai", r"(riesut|migdol|lazdyn|anakard|pistacij|sauleg|moliugu sekl|uzkand|alyvuog(?!.{0,15}aliej))"),
    ("vaisiai", r"(mangas|mandar ?nai|obuol|banan|mandarin|apelsin|citrin|\bkiv|kiwi|agurk|pomidor|\bmork|bulv|kopust|svogun|darzov|vaisi(ai|u)\b|avokad|persimon|\buog(os|u)\b|braskes|avietes|melynes|spanguol|salotos lap|salotu lap|paprik|brokol|kalafior|grybai|grybu|pievagryb|ananas|vynuog|kriaus|cesnak|burokel|cukinij|moliug|granat|greipfrut|laim(as|ai)\b|petrazol|krapai|ridik|salier|porai|sparag|mango|slyv|abrikos|persik|nektarin|arbuz|melion|datul|figos|imbier|zalumyn|rukola|spinat|batat|artisok|kokos(as|ai)\b)"),
    ("konservai", r"(catnis|konserv|zirnel|pupel|kukuruz|pomidoru padaz|savo sultyse|marinuot|raugint|agurkeliai|troskin|uogien|dzem(?!per)|kompot|\bmedus|kecup|majonez|garstyc|padaz|uztepel|tyre|alyvuoges)"),
    ("bakaleja", r"(raviol|makaron|spagec|\bryz(iai|iu|ai)|balandos|dziuvesel|panko|kruop|grikiai|miltai|cukrus|cukraus|druska|druskos|aliejus|aliejaus|aliejui|\bactas|dribs|avizin|musli|granol|prieskon|pipir|cinamonas|vanil|mieles|sultinys|buljon|kubel|ramen|nudel|lakst|kuskus|bulgur|avinzirn|lesi(ai|u)|\bpasta\b|kepimo|glajus|glazur|papuosim|pabarstuk|sirup|cukruot|razin|dziovint|sekl(os|u)|kokoso droz|krakmol|zelatin|tagliolin|penne|fusilli|kepiniams)"),
    # paskutinės: sutrumpinti (Rimi) pavadinimai, kurių ankstesnės taisyklės neatpažino
    ("namai", r"(\bpedk\b|pedk\.|\bvyr\.? ?apat|pizama|aut\.? ?gaiv|automobilio gaiv|staltiese|\bdubuo\b|luminarc|mentele|serv\.? ?rinkin|indeliu|kaspin|dovanu (popier|krepsel|maisel)|krepinis popier|pakabinam|zvaigzd|girlaind|nykstuk|cozy home|dekor|atspindint|zvake|zvakid|lekst|puodel|taure|stiklin|padekl|rankine|kuprin|lagamin)"),
    ("vaikai", r"(matchbox|rastar|\blavin|staigmena|jellykings|metal mashines|automobiliuk|meskiuk|\bciul\.|avent|\bhipp\b|hot wheels|barbie|pliusin|minkstas zais)"),
    ("buitine", r"(tual\.? ?gaiv|tualeto gaiv|pop\.? ?ranksl|skal\.? ?pri|tri-bio|batu krem|\bindu plov|grindu|stiklu valy)"),
    ("zuvis", r"(\bkrev\.)"),
    ("gyvunai", r"(\bkat\.|\bed\.|edalas|\bsun\.)"),
    ("bakaleja", r"(balzam\w*\.? ?act)"),
    ("kosmetika", r"(hig\.? ?paket|drek\.|kilig|\bd\.? ?zele|dus\.? ?zel|puršk\.? ?kond|pursk\.? ?kond|pursk\.? ?dez|\bdez\.|balzam(?!.{0,6}act)|listerine|b\.? ?sk\.? ?skyst|rexona|neutrogena|garnier|loreal|l'oreal|dove\b|palmolive|schauma|syoss|head ?& ?shoulders|pantene|(?<!balzam\.)(?<!acto )kremas\b(?!.{0,20}act))"),
    ("kava", r"((^|\s)arb\.)"),
    ("gerimai", r"(\bgaz\.|cido|hohes c|vais\.? ?sult|\bsk\.? ?ger|\bger\.)"),
    ("konservai", r"(\bkons\.)"),
    ("bakaleja", r"(priesk|sausi pusryciai|miltu misin|\bmakar\.|tako\b|sriub)"),
    ("uzkandziai", r"(trapuc|siaudeliai|lazdeles|karaliskasis misinys|kraker)"),
    ("pienas", r"(\bvars\.|\bsur\.|\bjog\.)"),
    ("saldumynai", r"(\bsaus\. su|saus\..{0,15}(sok|sk\.)|sald\. rinkin|pien\. sald|\bsok\.)"),
    ("alkoholis", r"^(?!.*(nekt|sult|ger\.|gaz|vand|limon|sirup|\bvit\.)).*(0,75 l|0,7 l)$"),
    # Rimi trumpiniai ir ne maisto prekės, kurių skyrius nežinomas (2026-12-23 „Kitos“ peržiūra)
    ("vaisiai", r"(^(?!.*(sirup|gerim|led(ai|u)|jogurt)).*\b(tresn(es|ios)|papaj|tamarind|pasiflor|smidrai|smidru)|^baklazan|daigai\b)"),
    ("konservai", r"(bambuku ugl|^siupinine|kikkoman)"),
    ("pienas", r"(\bburata\b|^uat pien)"),
    ("konditerija", r"(tartalet)"),
    ("zuvis", r"(tuno (keps|gabal)|zuvies keps)"),
    ("mesa", r"(\bvyt\. ?des|arvi produkt)"),
    ("uzkandziai", r"(zemes ries\. ?luob)"),
    ("gyvunai", r"(dentalife|suns maudym|\blesykl|\blesal)"),
    ("kosmetika", r"(maisto pap|m\. ?papild|vitamin(ai|u)\b|multivitamin|kolagen|lasai\b.*\d ?ml|\bmagnis b6|\bhig\. ?ik\b|urolog|\bslap\. ?suger|\bsep\. ?galv|\bvaik\. ?(samp|kun)|prausimosi plausin|baltymu izol|\b(id|)c institute|actifood)"),
    ("buitine", r"(\btual\. ?(pop|valik)|\bunit\. ?val|valymo serv|\bserv\. ?plastik|vanden\w* minkstin|langu plov)"),
    ("vaikai", r"(slime|tapyba pagal|technok|bburago|\b1[:/]\d\d\b|grandymo rink|transformers|spider-?man|funville|cliptoys|nebulous stars|prizu gaudym|hipiu autobus|magisk\w* (lazdel|skrybel|kolekc)|gydytojo rink|\btrauk\. ?rink|staigm\.|lipnus voras|lipnus ir tamp|^tampri didel|guminis? akis|lcd rasymo lent|fluffy|bo truck|national geograph|muzikinis projektor)"),
    ("namai", r"(autom\w* kvap|\bbatu (blizg|valym|sepet)|blizg\. kemp|lip\. ?juost|(rastines|skaidri|dvipus\w*) .{0,20}juost|spalvo?t?\. ?(kart|pop)|liniuoc|teptuk|sasagel|laikmat|zadintuv|\bpoudel|stiklain|vidpadz|\bvaik\. ?(koj|pedkel)|tepal(as|u)\b|lauztuv|suktuv|vakuumavim|kreidel|\bpalete centrum|krepsel(is|iai) (fack|kraft|hs)|pintas krepsel|suvenyr|uzvalkal|virt\. ?reik|mentes rink|dub\. su|saltoji ugnel|salta ugnel|purskiamas snieg|(blizgan|rozini)\w* .{0,12}sak|alkotester|zenkliuk|segtuk|konvejer|bugn|papuosal(?!.*(studij|kurim|\bmir\b))|lizdu onex|saus\. form|kep\. ?form|apsaugines plevel|stirnos|televizor|saldytuv|\bsaldiklis|virykl|orkaite|kaitlent|dziovykl|laidyne|mesmale|siustuv|\bdurys\b|\bduru\b|spinta\b|spintel|komoda|\bsofa)"),
    ("gerimai", r"(glotnut|vaisvanden|\bnealk\.|\bkokt\.)"),
    ("uzkandziai", r"(\bdziov\. ?(minkst|mang|pasif|riek|vais|uog)|family garden)"),
    ("kosmetika", r"(old spice|\bsence\b)"),
    ("vaikai", r"(\bspalv\. ?kn|\bkn\. |sausk\.|\brudolfs\b|salling eko, (90|110|120) g|nerf\b|peppa|barb(e|ie)|lelyt|\buno\b|smart games|action zone|supertwings|superthing|\bmondo\b|\bsimba\b|make it real|\bmir \d|canal toys|\bcrayola\b|\b4m\b|never dry|stranger things|l\.o\.l|ambassador|minecraft|paw patrol|blind box|galvosuk|atomodel|auomodel|automobilis\b|lektuv|dronas|kinet\w* smel|modelin|barsk|gravitrax|piramide|pinbol|kapibara|drakon|dinozaur|r/c|valdomas|radijo bang|piratu laiv|kubas\b|kortos\b|aziotaz|ciulptuk|zais|fisher|bright st|tvirtove|rogutem)"),
    ("namai", r"(sasiuvin|\bsas(iuv)?\.|kalend(orius|\.)? \d{4}|\bkal\. \d{4}|kalendoriu|rasikl|piestuk|zymekl|markeri|flomaster|liniuot|\bklij|aplank|segikl|skriestuv|skaiciuotuv|kalkuliator|raso?m\w* popier|kop\. popier|popierius|guas|akvarel|lipni juost|korekci|teksto korektor|trintuk|drozt|vokas\b|zodynel|pratyb|parker|plunksnakot|rasalo|dovanu (mais|dez|pak|pop|vynioj|etiket|rinkin)|krepselis dov|celofan|kastuv|dez(ute|uciu|e)\b|\bind(as|ams|ai|u)\b|sietel|griebtuk|grustuv|plaktuv|kepurai|kocel|prikaistuv|skarda|kep\w*\.? ?f(orma|\.)|pjaustymo lent|lentel|kamst|kibir|samtis|kilimel|pakl\.|paklod|ranksl\.|laidas\b|\blaid\.|akumuliat|garsiakalb|garso kolon|ausinuk|klaviat|laikikl|laik\. forever|adap\.|atm\. ?kort|skaitytuv|\bled\b|radiator|generator|krosnel|skrudintuv|siuvo masin|epiliator|pistolet|graztai|verzliarak|darbo apsaug|irank|keltuv|degikl|termometr|batraisc|batu (raist|tepal|sepet)|\baval|magnet|pakabuk|veliav|apyrank|bandana|vainik|kankorez|kompozicij|egliut|egluciu|dirbtin|elfas|elnias|kaledinis (burbul|bambuk|skardin)|sniego|takelis|stalties|stalo|mot\w*\.? ped|pedut|golfas|megztuk|puskombin|\bapat\.|mikrof|trikoj|silikon\w* (tepal|forma|pursk)|semtuv|puku (rinkikl|surink)|vileda|spontex|canyon|\bkenner\b|banquet|altom|good ?cook|curver|dunya|lovario|anglys|radijo|kristal|mezgim|sporto prek|zvejo|malkin|autom\. laik|uzuolaid|zvakid|fejerverk|knyg|\bbook\b)"),
    ("kosmetika", r"(\bhig\.? ?(pak|ikl)|iklot|antipersp|\bdezod|deogel|\bpl\. ?(kauk|lak|sam|pur)|plauk|prausikl|serumas|esenc|paaki|pleistr|kreme|lup(daz|u)|veido|kaukė|kremine kauk|\bsk\. (gal|gel)|satin care|venus (br|ex|pl)|d\. ?sepet|jordan|kondicion|sampun|grozio|sence\b|byphasse|garnier|nivea|mixa|salling fri|vata\b|beauty of|medicube|dr\. pawpaw|priemones lupom|limfodrenaz|antkel|achil|kulnin)"),
    ("buitine", r"(indap\w*\.|\bind\. ?(kaps|plov|tab)|\baud\w*\.? min|\bsk\. ?(minkst|kaps|pr)|skal\.? ?mil|minkst\.|somat|mayeri|neutral (sens|col)|demes salin|dem\.|swiffer|carplan|ledo tirp|tualetiniam|langams|balance, \d+ plov|dezinfek|puslav)"),
    ("kava", r"(\bkav\. ?kap|starbucks|dolce gusto)"),
    ("bakaleja", r"(\bsaldva\b|aguon|kokosu drozl|\bcib(e|)r|cinamon|\bkanel|kuminas|kalendra|muskat|gvazdikel|\bzele\b|pabarst|\bpabar\.|gr\. ?paruos|\bmak\. |makaron|bolivin|balandu|aliejai|aliej\.|avizos|isostar|konditerin\w* (pried|krepsel)|konditerijos pried|teslos)"),
    ("konservai", r"(\bjuod\. alyv|\balyv\.|\bpad\.|pom\. ?pad|\bpest(o|as)\b|saulej dz|sauleje dz)"),
    ("uzkandziai", r"(rutuliuk\. taf|\btaffel\b|trap\.|\bpinij|arimex|studentu maist|nacho|pretzel|chrunchitos|dziov\.|family garden|surus saukst|sokoladas\b.*uzk)"),
    ("saldumynai", r"(\bgum\. |bubs|\bsaus\.(?!.*form)|kantuc|cantucc|favorina|javainis corny|\bcorny\b)"),
    ("vaisiai", r"(\blic(iai|iu)\b|kertuot|karambol|\banona\b|vaisiams ir uogoms)"),
    ("zuvis", r"(paltus|palija|krevec)"),
    ("pienas", r"(\bkiaus\.|cederis)"),
    ("mesa", r"(jauci\w* zand|rukyt|\br\. ?vist|vist\. gam|bajorisk|kalak\.|\bancius?k)"),
    ("gyvunai", r"(prima ?dog|nutribalance|\bkac\. )"),
    ("alkoholis", r"(\bbravoru\b|\bgenys\b|gubernija|scheyern|grape soju|jinro|ichiban|\bale\b|lager\b|gluhwein|devynerios|becherovka|wild turkey|nikka|torres 10|bajoru klasikine|chenet vs|mix margarita)"),
    ("mesa", r"(rokiskio mesin|samson|biovel|krekenav|krekevav|suslaviciaus|paukstyn|mazeikiu mesin|utenos mes|vigest|nematek|bajoru(?!.*\d ?l\b)|klebonisk|kumpel|skinkis|\bkark(a|os)\b|kaledinis zuikut)"),
    ("pienas", r"(zemaitijos|rokiskio\b|pieno zvaigzd|hochland|tilsit|\bgermantas)"),
    ("zuvis", r"(\bvici\b|nowaco|fjord|norvelita)"),
    ("konservai", r"(\bheinz\b|kedainiu|mamos konserv|develey)"),
    ("saldumynai", r"(roshen|\bselga\b|pergale)"),
    ("bakaleja", r"(santa maria|colavita|galinta|\bsauda\b)"),
    ("buitine", r"(chante clair|ringuva|\bregina\b|\bgrite\b|ooops|frosch)"),
    ("kosmetika", r"(la rive|parfum|skutuv)"),
    ("namai", r"(\bbic\b)"),
]

def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace(",", ",")

_R = [(cid, re.compile(rx)) for cid, rx in RULES]
IDS = [m[0] for m in META]

def classify(name):
    t = norm(name)
    for cid, rx in _R:
        if rx.search(t): return cid
    return "kita"


# Rimi e. parduotuvės skyriai -> mūsų kategorijos (kai pagal pavadinimą neatpažinta)
TOP = {"vaisiai, darzoves ir geles": "vaisiai", "augaliniai produktai": "bakaleja", "pieno produktai ir kiausiniai": "pienas",
       "duonos gaminiai": "duona", "mesa ir zuvis": "mesa", "saldytas maistas": "saldyta", "bakaleja": "bakaleja",
       "rimi konditerija ir kulinarija": "kulinarija", "vaiku ir kudikiu prekes": "vaikai", "saldumynai ir uzkandziai": "saldumynai",
       "gerimai": "gerimai", "alkoholiniai ir nealkoholiniai gerimai": "alkoholis", "kosmetika ir higiena": "kosmetika",
       "buitines chemijos ir valymo priemones": "buitine", "gyvunu prekes": "gyvunai", "namu ukio ir laisvalaikio prekes": "namai"}

# Rimi e. parduotuvės skyriai (1–2 lygis, kartais 3) -> mūsų kategorija. Patikimiau nei spėti iš pavadinimo
# („Micelinis vanduo“ – ne gėrimas, „Kalendorius KATĖS“ – ne gyvūnų prekė), todėl Rimi prekėms taikoma pirmiausia.
PATH = {
    "namu ukio ir laisvalaikio prekes": "namai",
    "namu ukio ir laisvalaikio prekes>knygos ir zurnalai>knygos vaikams": "vaikai",
    "namu ukio ir laisvalaikio prekes>knygos ir zurnalai>spalvinimo knygos": "vaikai",
    "vaiku ir kudikiu prekes": "vaikai",
    "kosmetika ir higiena": "kosmetika",
    "kosmetika ir higiena>pedkelnes, kojines ir apatinis trikotazas": "namai",
    "meso ir zuvis": "mesa", "mesa ir zuvis": "mesa",
    "mesa ir zuvis>apdorotos zuvies gaminiai": "zuvis",
    "mesa ir zuvis>sviezios zuvys ir juru gerybes": "zuvis",
    "buitines chemijos ir valymo priemones": "buitine",
    "saldumynai ir uzkandziai": "saldumynai",
    "saldumynai ir uzkandziai>dziovinti vaisiai ir riesutai": "uzkandziai",
    "saldumynai ir uzkandziai>uzkandziai": "uzkandziai",
    "gerimai": "gerimai",
    "bakaleja": "bakaleja",
    "bakaleja>konservuotas maistas": "konservai",
    "bakaleja>padazai, garstycios, krienai": "konservai",
    "bakaleja>kava ir kakava": "kava",
    "bakaleja>arbata": "kava",
    "pieno produktai ir kiausiniai": "pienas",
    "pieno produktai ir kiausiniai>majonezas": "konservai",
    "saldytas maistas": "saldyta",
    "gyvunu prekes": "gyvunai",
    "duonos gaminiai": "duona",
    "alkoholiniai ir nealkoholiniai gerimai": "alkoholis",
    "alkoholiniai ir nealkoholiniai gerimai>nealkoholiniai gerimai": "gerimai",
    "vaisiai, darzoves ir geles": "vaisiai",
    "vaisiai, darzoves ir geles>geles": "augalai",
    "rimi konditerija ir kulinarija": "kulinarija",
    "rimi konditerija ir kulinarija>konditerijos gaminiai": "konditerija",
    "augaliniai produktai": "pienas",
}


def classify_path(path):
    """Tiksliausias žinomas skyrius (3, 2 ar 1 lygio) -> kategorija; None – nežinomas."""
    ks = [norm(x).strip() for x in (path or [])[:3]]
    for n in (3, 2, 1):
        if len(ks) >= n:
            c = PATH.get(">".join(ks[:n]))
            if c: return c
    return None


def classify_hint(path):
    """path – Rimi skyrių pavadinimai nuo bendriausio iki tiksliausio."""
    for p in reversed(path[1:]):
        c = classify(p)
        if c != "kita": return c
    return TOP.get(norm(path[0]).strip(), "kita") if path else "kita"
