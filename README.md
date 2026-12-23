# Kainos

Programėlė: https://g0odnight.github.io/kainos/

Parduotuvių **akcijos ir leidinių pasiūlymai** vienoje vietoje: paieška, parduotuvių ir kategorijų filtrai, rūšiavimas, krepšelis.
Serverio nėra: GitHub Actions kasdien ~09:00 (Vilniaus laiku) surenka pasiūlymus į `prices.json`, o programėlė telefone tik skaito tą failą.

## Šaltiniai

| Parduotuvė | Iš kur renkama |
|---|---|
| Maxima | maxima.lt/pasiulymai + teminiai leidiniai (Kalėdų mėnuo ir pan.) + savaitės leidinys iš akcijuseklys.lt |
| Rimi | rimi.lt e. parduotuvės akcijos, savaitinis leidinys + katalogai iš akcijuseklys.lt |
| Lidl | lidl.lt leidinių PDF + ne maisto ir kiti leidiniai iš akcijuseklys.lt |
| Norfa | norfa.lt leidinių PDF + kalėdinis katalogas iš akcijuseklys.lt |
| IKI, Promo, Šilas, Vynoteka | akcijuseklys.lt (atsarginis variantas IKI, Promo, Šilui – leidinio paveikslėlių OCR) |
| Aibė, Express Market, Čia, Kubas, Grūstė, Gulbelė, Koops, Tau | akcijuseklys.lt (atskiras rinkimo darbas „maistas“) |

Ta pati prekė iš kelių šaltinių rodoma vieną kartą (ta pati kaina ir panašus pavadinimas).
Grupinės nuolaidos be konkrečios kainos („-30 % visiems šampūnams“) rodomos kaip „−30 % grupei“.

## Programėlės funkcijos

- Paieška lietuviškai: žodis randa savo linksnius („pienas“ → pieno, pienu), bet ne vedinius („pieninis“, „sūrelis“),
  įvardžiuotines formas („raudonas vynas“ → „Raudonasis vynas“), leidinių sutrumpinimus („višt.“, „kiaul.“, „sausk.“, „Kačių ėd.“, „Pom. padažas“, „Tual. pop.“) ir sinonimus (vištiena ↔ viščiukų broilerių, malta mėsa ↔ faršas / smulkinta).
  Ieškant numatytas rūšiavimas „Tinkamiausi“: pirma – tikrai ta prekė (ta pati taisyklė kaip pirkinių sąraše: „faršas“ – ne
  „Malta kava“, „paprika“ – ne „Malta paprika, 25 g“), pigiausia už kg / l / vnt., po to „Kiti atitikmenys“, kur žodis tik paminėtas.
  Tinka ir atvirkščiai parašytos frazės: „sultys apelsinų“, „kava malta“, „kremas veidui“. Parduotuvės vardas frazėje („pienas rimi“) – tik parduotuvės filtras.
- Tualetinis popierius ir popieriniai rankšluosčiai lyginami už ritinį („16 vnt“ = „16 rit.“); drėgnas popierius – atskirai.
- Kaina už kg: „8,5kg luz“, „max. 2kg“, „~2,5 kg“, „Apie 1,8–2,5 kg“ pavadinime – dėžės ar gabalo svoris, o kaina yra už 1 kg (`byKg`).
- Parduotuvių ir kategorijų filtrai, ieškant – greiti kategorijų mygtukai iš rezultatų.
- Greitas paleidimas: rodomi telefone išsaugoti duomenys, naujesni parsiunčiami fone („Kainos atnaujintos“). Programėlė veikia ir
  be interneto (`sw.js`): puslapis atidaromas iš telefono iškart, nauja versija parsiunčiama fone ir pasiūloma „Atnaujinti“.
  Telefone atidaryta kelias dienas, ji pati pereina į naują dieną: pasibaigusios akcijos dingsta, „Šiandien“ persiskaičiuoja.
- Telefono „Atgal“ uždaro atidarytą langą (prekę, filtrus, nuotrauką), o ne programėlę.
- „Šiandien verta“ (be paieškos ir filtrų): juostos 🔥 Retai būna taip pigu, ⭐ stebimos, ⏳ baigiasi, 💸 didžiausios maisto
  nuolaidos, 🆕 nauja šiandien; „Visos ›“ įjungia atitinkamą filtrą.
- Sąrašas arba tinklelis (▦ / ☰ šalia rūšiavimo): tinklelyje – didelės nuotraukos kaip leidinyje.
- Slenkant žemyn parduotuvių ir filtrų juostos pasislepia (lieka paieška), slenkant aukštyn – grįžta.
- 📈 Kainų istorijos grafikas prekės lange: kada prekė buvo akcijoje, kokia kaina, žemiausia ir įprasta kaina
  (`ph_lt.json` / `ph_pl.json` – kuria `scraper/history.py`, raktas – FNV-1a nuo „parduotuvė|pavadinimas“).
- Dizainas: Instrument Sans (siauresni lenteliniai skaitmenys kainoms), kaina – kaip lentynos etiketė (dideli eurai,
  pakelti centai, valiuta po jais; ekrano skaitytuvui – „2,49 €“), sąrašas – vienas paviršius su plonais skirtukais,
  prekių nuotraukos vienodame fone (be nuotraukos – kategorijos ikona), mini kainos grafikas (iš `ph_*.json`),
  šviesi ir tamsi tema. Ikonos – [Lucide](https://lucide.dev) (ISC, `fonts/LICENSE-lucide.txt`); sąsajoje emoji nerodomi.
- Navigacija: stiklinė apatinė juosta su 4 skiltimis ir slenkančiu žymekliu; rūšiavimas – apatinis lapas;
  paieškos pasiūlymai (paskutinės paieškos, stebimi žodžiai, kategorijos); pridėta prekė „nuskrenda“ į krepšelį,
  pranešimas apačioje su „Atšaukti“; krepšelyje – „Krepšelis / Pirkinių sąrašas“ skirtukai, suma „prasisuka“;
  kainų grafiką galima braukti pirštu (rodoma tos dienos kaina); nustatymai – grupės su jungikliais.
- Tema (Nustatymai → Išvaizda): Auto – pagal telefoną, Šviesi arba Tamsi – visada; įsimenama ir įjungiama prieš pirmą vaizdą.
- Gestai: perbrauk prekę dešinėn – į krepšelį, kairėn – paslėpti (su „Atšaukti“; paslėptas grąžina Nustatymai);
  traukti žemyn sąrašo viršuje – patikrinti naujas kainas; prekės langą uždaro nutempimas žemyn; nuotrauka „įskrenda“ į
  prekės langą (View Transitions); paieška balsu (lietuviškai); vibracija pridedant.
- Prekės lange – patarimas „Pirk dabar / Gali palaukti / Kaina kartojasi“ ir, kai istorijos pakanka, kas kiek dienų prekė
  būna akcijoje bei kada tikėtina kita.
- 💪 Pigiausi baltymai: gramai baltymų už 1 € (liesi šaltiniai, be kiaulienos ir žuvies) – juosta, filtras ir rūšiavimas.
- 💰 Sutaupymai: pažymėjus ✓ „nupirkta“ krepšelyje – kiek sutaupyta šį mėnesį ir per 6 mėn. (saugoma telefone).
- 💳 Mano lojalumo kortelės (Nustatymai): kainos su kortele, kurios neturi, nerodomos.
- 👫 Bendras sąrašas dviem telefonams: krepšelis ir pirkinių sąrašas sinchronizuojami per ntfy.sh temą (suspausta,
  ≤ 4 KB, ntfy laiko 12 val.; kol programėlė atidaryta – iškart). Kviečiama nuoroda `?pair=…`.
- 🚗 „Ar apsimoka važiuoti į Lenkiją?“ (Krepšelis, kai yra pirkinių sąrašas): pigiausiai kiekviena prekė LT ir PL + kuras.
- 🏠 Home Assistant: `ha_lt.json` / `ha_pl.json` (kuria `scraper/notify.py --ha` po rinkimo) – REST jutiklis su stebimais
  žodžiais akcijose, 5 geriausiomis maisto akcijomis ir sakiniu balso pranešimui; YAML – Nustatymuose.
- Programėlės ikona: ilgai paspaudus – Paieška / Krepšelis / Meniu; „Dalintis → Kainos“ įdeda receptą ar sąrašą į pirkinių sąrašą.
- 🔔 Pranešimai apie stebimas prekes be jokios kitos programėlės (Nustatymai → Pranešimai): įdiegta programėlė fone patikrina kainas
  (Periodic Background Sync, `sw.js`) ir praneša, kai stebima prekė atsiranda akcijoje ar atpinga. Kada tikrinti, sprendžia Android
  (ne dažniau kaip kas 12 val., priklauso nuo to, kaip dažnai programėlė naudojama); reikia Chrome ir įdiegtos programėlės.
- 🔔 Pranešimai per ntfy (ateina iškart po rinkimo): po kasdienio rinkimo `scraper/notify.py` siunčia į ntfy.sh temą
  naujai atsiradusias ar atpigusias stebimas prekes (tik pačias prekes, ne tas, kuriose žodis paminėtas). Tema ir stebimi žodžiai –
  `notify.json`, jį įrašo darbas `notify-cfg` (programėlė jį paleidžia tuo pačiu raktu, kaip ir atnaujinimą).
  Nuoroda iš pranešimo `?q=žodis&cc=LT` atidaro paiešką.
- Greitieji filtrai: 🆕 Nauji (atsirado paskutinio rinkimo metu), ⏳ Baigiasi (šiandien ar rytoj), 🔥 Retai pigiau, ⭐ Stebimos (paieškoje ☆).
- Kaina už kg / l, o kai svorio nėra – už vienetą (kiaušinį, ritinį, skalbimą, tabletę); rikiavimas ir palyginimai pagal ją.
- „Ar verta skubėti“ (iš kainų istorijos): 🔥 Retai pigiau – bent 3 % pigiau nei bet kada per istoriją;
  🔁 Dažna kaina / Jau buvo – tokia ar mažesnė kaina per 60 d. jau buvo ankstesnėse akcijose (laukti galima).
- Prekės lange: leidinio iškarpa / nuotrauka, kiek dienų pasiūlymas galioja ir ar per 60 d. buvo pigiau (`scraper/history.py`, istorija šakoje `hist`).
- Krepšelis: 📝 pirkinių sąrašas („pienas 2,5, kiaušiniai“) – trys planai: vienoje parduotuvėje, dviejose arba kiekviena prekė ten, kur
  pigiausia; visų parduotuvių palyginimas, bet kurią parinktą prekę galima pakeisti kita, visas planas vienu mygtuku – į krepšelį.
  Parenkama tik pati prekė (`shopMatch`): „citrinos“ randa „Citrinos MAYER“, bet ne „Arbatą su citrina“ ar „Citrinų rūgštį“ – sprendžiama
  pagal pavadinimo sandarą (pagrindinis daiktavardis, „su …“, kilmininkas, skonis) ir skyrių. Jei akcijoje yra tik panaši prekė, ji
  parodoma („Panašu: …“), bet į planą neįskaičiuojama. Ta pati taisyklė (`misfit`) – stebimoms prekėms („sviestas“ – ne „Sausainiai
  su sviestu“) ir pranešimams: `sw.js` gauna tą patį kodą per `kainos-cfg`, o Python atitikmuo – `scraper/menu_check.py` (testas
  tikrina, kad sutaptų).
- Krepšelyje kainos seka akcijas: jei prekė atpigo, pabrango ar jos akcija baigėsi, tai parodoma prie prekės ir sumoje.
  Kiekis skaičiuojamas pakuotėmis pagal reikiamą kiekį (4 × 125 g mocarelos = viena 500 g ar 1 kg pakuotė kitur).
  Savaitės meniu pridėjus savaitės viduryje, perkama tik likusioms dienoms („Pirkiniai nuo … d.“).
  Kiekvienoje parduotuvėje prekės išdėstytos skyrių eile (kaip krepšelyje).
- 💾 Atsarginė kopija (Nustatymai → Tavo duomenys): krepšelis, sąrašai, stebimos prekės ir nustatymai – į failą ir atgal (GitHub raktas
  į kopiją nededamas).
- 👩‍🍳 „Gaminti“ (Meniu): receptas dideliu šriftu su ingredientų varnelėmis ir sunumeruotais žingsniais, ekranas tuo metu neužgęsta.
- Prekės lange: panašios prekės kitose parduotuvėse (bendri pavadinimo žodžiai, ta pati kategorija, palyginimas pagal €/kg).
- Nuotraukos: Rimi ir Maxima – iš jų e. parduotuvių / pasiūlymų, kitos LT parduotuvės (ir Lidl) – leidinio iškarpos iš akcijuseklys.lt.
- 🍽️ Savaitės meniu dviem (`menu.json`): kas šeštadienį jį sudaro suplanuota Claude užduotis iš tuo metu akcijose esančių produktų
  (svorio metimui: ~2000 kcal ir ≥130 g baltymų per dieną vienam). Prekės pačios įdedamos į pirkinių sąrašą, patiekalą galima
  pakeisti 🔄 kitu receptu arba pažymėti „Nevalgysim“. Eiga ir taisyklės – `scraper/MENU.md`.
- Kasdien 08:23 rinkimą paleidžia suplanuota Claude užduotis (GitHub suplanuoti paleidimai dažnai vėluoja kelias valandas).
- Prekės stebėjimas: ☆ prekės lango apačioje įdeda prekę (pavadinimo pradžią be dydžio, pvz. „pilos sviestas“) į stebimus
  žodžius – ji rodoma juostoje „Stebimos“, o įjungus pranešimus apie ją pranešama, kai vėl bus akcijoje.
- Paieškoje surasti žodžiai paryškinami pavadinimuose (ir lietuviškame PL prekių vertime).
- Pirmą kartą atidarius naujame telefone – trumpas pasisveikinimas (kas čia ir kaip naudotis gestais); nuoroda su `?q=` ar
  pakvietimu jo nerodo.
- Rinkimo sveikata: po kiekvieno rinkimo `scraper/health.py` patikrina kiekvieną parduotuvę – ar šįkart atnaujinta, ar prekių
  nesumažėjo daugiau nei perpus (palyginti su paskutinių dienų mediana), ar veikia PL vertimas – ir įrašo `health_lt.json` /
  `health_pl.json`. Programėlė problemas rodo nustatymuose (parduotuvės būsena „Įspėjimas“ / „Nėra duomenų“ su priežastimi) ir
  geltona juostele pasiūlymų viršuje (galima paslėpti, kol neatsiras nauja problema). Įjungus pranešimus telefone, apie naują
  problemą ar visai nepavykusį rinkimą (darbas `alert`) pranešama per tą pačią ntfy temą.
- Duomenų tikslumas (`scrape.py`, po kiekvieno rinkimo): Rimi savaitinio leidinio tekste kaina ir pavadinimas poruojami tik tada, kai
  sutampa su šalia parašyta vieneto kaina (`parse_ipaper`); Lidl PDF kainos sutikrinamos su leidinio paveikslėlio duomenimis
  (`lidl_agree`: „2 vnt. už …“, svetima ar įprasta kaina), o sąlygos „su Lidl Plus“ ir senos kainos perimamos iš antrojo šaltinio
  (`enrich`); ta pati prekė iš dviejų šaltinių rodoma viena (`drop_same`); dovanų rinkinio dalys su viso rinkinio kaina (`drop_set_parts`),
  kuponai ir vieneto kainos vietoj prekės kainos (`drop_unit_dups`) išmetami; pavadinimai sutvarkomi (`tidy`, `fix_cut`).
- Duomenų kokybė nustatymuose: kiek prekių su nuotrauka, su galiojimo data, su kaina (PL – kiek išversta).
- Kaina už 1 kg / l / vnt. (kortelėse ir prekės lange po kaina; rūšiavimas „€ už kg / l / vnt.“): iš kiekio pavadinime, sveriamoms
  prekėms („…, kg“, „na wagę“) – pati kaina, jei pavadinime parašyta „65,07 Eur/kg“ – ta; lenkiškos „szt.“, „rolek“, „prań“, „pary“.
  Kur kiekis nieko nereiškia (puodo ar kuprinės litrai, sąsiuvinio lapai, lūpų dažai), kaina už kg / l nerodoma.
- Prekės lange – kada tos parduotuvės kainos patikrintos paskutinį kartą („Kaina patikrinta šiandien 09:12“); jei senesnės nei
  para (tą dieną parduotuvės surinkti nepavyko) – pažymima geltonai, kad kaina galėjo pasikeisti.

## Lenkija (jungiklis LT | PL)

Renkama tik iš oficialių parduotuvių svetainių į `prices_pl.json` (kainos zlotais, programėlė rodo ir ≈ eurais pagal ECB kursą):
Biedronka (leidinio paveikslėlių OCR), Kaufland (sklep.kaufland.pl), Lidl PL (leidinių PDF), Dino, POLOmarket, Aldi, Rossmann, Action.
Lenkiški pavadinimai išverčiami į lietuvių kalbą (`scraper/pl_lt.py`): prekės ženklai neverčiami, automatinis vertimas (Argos Translate,
saugomas `pl_lt_cache.json`) tikrinamas pagal lenkų–lietuvių prekių žodyną (`scraper/pl_dict.py`) – jei jame nėra pagrindinio žodžio,
naudojamas vertimas žodis po žodžio; jei automatinis vertimas praleidžia daugiau nei pusę žodyne žinomų žodžių – irgi.
Žodis po žodžio verčiama pagal lietuvių kalbos taisykles: būdvardis derinamas su daiktavardžiu („kiełbasa wędzona“ → „dešra rūkyta“),
po „su“ – įnagininkas („z orzechami“ → „su riešutais“), kilmininkas – prieš daiktavardį („filet z kurczaka“ → „vištienos filė“).
Leidinių santrumpos išskleidžiamos prieš verčiant (śmiet. → śmietana, wędz. → wędzony, półtł. → półtłusty), vienetai – lietuviškai
(szt. → vnt., opak. → pak.). Todėl ieškoti galima lietuviškai. Kategorijos – `scraper/pl_cat.py` (pagal pagrindinį pavadinimo žodį;
žodyno daiktavardžiai nelaikomi prekės ženklais). Biedronkos OCR klaidos taisomos pagal kitų parduotuvių žodžius, kai skiriasi tik
raidė su diakritiku („Nestlć“ → „Nestlé“, „Napóć“ → „Napój“), atsitiktiniai dviejų raidžių likučiai išmetami. Ta pati prekė su ta
pačia kaina persidengiančiuose ar iš eilės einančiuose leidiniuose rodoma viena, su visu galiojimo laikotarpiu (`join_periods`).
Žodynui papildyti: `scraper/tr_review.py list` parodo naujas prekes ir galimas klaidas
(lenkiškos raidės ar neišversti žodžiai vertime, kategorija „Kita“), pataisymai įrašomi į `scraper/pl_extra.json` (žodžiai, frazės,
prekių ženklai, kategorijų taisyklės), `tr_review.py check` parodo, kaip pasikeis vertimai ir kategorijos, `done` – pažymi peržiūrėtas.
Biedronkos pakuotės dydis nustatomas iš kainos už kg / l, kuri leidinyje visada parašyta po pavadinimu („5,99“ ir „29,95 zł/kg“ → „200 g“),
todėl matyti ir kaina už kg, ir kad mėsos kaina yra už 100 g. Įrašai be prekės pavadinimo („RÓŻNE RODZAJE“) išmetami.
Neįmanomos Biedronkos kainos (OCR perskaitė „2,11“ kaip „211“) ir prieštaringos nuolaidos išmetamos (`scrape_pl.py`, `sane`).
Biedronkos prekių leidinio iškarpos saugomos šakoje `img` (leidinio paveikslėliai – 1146 × 1800, didesnių Biedronka neskelbia). Netinkamos: Netto, Stokrotka (tik paveikslėliai), Carrefour, Hebe (blokuoja automatinį rinkimą).

## Paleidimas

- Automatiškai: kasdien 08:23 (suplanuota Claude užduotis; atsarginiai GitHub paleidimai vėliau).
- Rinkimas lygiagretus (`.github/workflows/scrape.yml`): `plan.py` padalija parduotuves į darbus, kurie vyksta vienu metu
  (`scrape.py --part`, `scrape_pl.py --part`, Biedronkos OCR – 3 dalimis `--shard`), o sujungimo darbai (`--merge`) sudaro
  `prices.json` (~10–15 min.) ir `prices_pl.json` (~25 min.), pritaiko istoriją ir įrašo. Šaka `hist` atnaujinama `hist_push.sh`.
- Bandomasis paleidimas: Run workflow su `dry = true` – rezultatai į šakas `partest-lt`, `partest-pl`, `hist-test`, `img-test`.
- Prieš įrašant `tests/validate_data.py --fix` patikrina failo struktūrą (parduotuvė, pavadinimas, kaina, datos, kategorija):
  pavienės netinkamos prekės išmetamos, o iš esmės sugadintas failas neįrašomas – programėlė toliau rodo ankstesnius duomenis
  (ir, jei įjungti pranešimai, apie tai pranešama).
- Testai (`.github/workflows/test.yml`, paleidžiami pasikeitus programėlei, rinkimo kodui ar testams):
  `tests/test_scraper.py` – PL žodynas ir vertimo pasirinkimas, Biedronkos OCR taisymai, dublikatai, rinkimo sveikata, duomenų patikra;
  `tests/test_app.py` – programėlė naršyklėje be interneto su saugyklos duomenimis (paieška, prekės langas, „Atgal“, krepšelio kainos,
  kita diena, bendras sąrašas, pirkinių sąrašo parinkimas, meniu, LT/PL, tema, pasisveikinimas, atsarginė kopija, darbas be ryšio ir
  nauja versija, pranešimai, jokių JavaScript klaidų). Vietoje: `python -m unittest discover -s tests -v` (reikia `pip install playwright`).
- Programėlėje: mygtukas ↻ (reikia GitHub rakto su teise „Actions: Read and write“ tik šiam repo; raktas saugomas tik telefone).
- Ranka: **Actions → scrape → Run workflow** (galima nurodyti tik kai kurias parduotuves, pvz. `Šilas`).

## Failai

- `index.html`, `manifest.webmanifest`, `icon.svg` – programėlė (PWA, galima „Įdiegti“ į telefono ekraną); `sw.js` – darbas be ryšio,
  naujos versijos ir pranešimai fone; `badge-96.png` – pranešimo ženkliukas.
- `prices.json` – duomenys (generuojami automatiškai, ranka neredaguoti).
- `health_lt.json`, `health_pl.json` – rinkimo sveikata (kuria `scraper/health.py`; `hist` – prekių kiekis pagal dienas palyginimui).
- `tests/` – testai ir duomenų failo patikra (`validate_data.py`).
- `scraper/scrape.py` – rinkimas; `categories.py` – kategorijos; `stores.json` – parduotuvių nustatymai;
  `leaflets.py`, `lidl.py`, `norfa.py` – PDF skaitymas; `iki.py`, `promo.py`, `silas.py` – OCR (atsarginis); `fixnames.py` – OCR pavadinimų taisymas;
  `recat.py` – kategorijų perskaičiavimas be naujo rinkimo.
- Diagnostika po kiekvieno paleidimo įrašoma į šaką `debug-out` (kiekvieno darbo – atskirame aplanke).
