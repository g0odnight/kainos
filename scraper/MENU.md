# Savaitės meniu (menu.json, formatas v2)

Meniu kas savaitę sudaro suplanuota Claude užduotis (šeštadienį po kainų rinkimo). Programėlė jį rodo skiltyje
„🍽️ Meniu“. Kiekvienas patiekalas turi savo pirkinius (`buy`), todėl programėlė pati sudeda savaitės pirkinių
sąrašą ir įdeda jį į krepšelio skiltį „Pirkinių sąrašas“. Nepatinkantį patiekalą galima pakeisti (🔄) vienu iš
`alt` receptų arba pažymėti „Nevalgysim“ – sąrašas persiskaičiuoja.

## Eiga
1. `python3 scraper/menu_ctx.py` – savaitės datos, šventės ir šiuo metu akcijose esantys maisto produktai.
2. Sudaryk `menu.json` (formatas žemiau) pagal taisykles – su alternatyvų rinkiniu `alt`.
3. `python3 scraper/menu_check.py` – patikrina formatą, dienos kalorijas/baltymus, alternatyvas, draudžiamus produktus
   ir ar kiekvienas `buy` žodis randamas akcijose (tas pats atrinkimas kaip programėlėje). Taisyk, kol nelieka KLAIDŲ.
4. Įrašyk į repo (`git pull --rebase`, commit „Savaitės meniu MM.DD–MM.DD“, push).

## Taisyklės
- **Nededama: kiauliena (ir jos gaminiai – kumpis, šoninė, dešros), žuvis ir jūros gėrybės, grikiai.**
  menu_check.py tai tikrina (sąrašas `NO`), menu_ctx.py tokių prekių nerodo. Baltymai – vištiena, kalakutiena,
  jautiena, kiaušiniai, varškė, jogurtas, sūris, ankštiniai.
- 7 dienos nuo `week` (šeštadienis) iki penktadienio. Dviem žmonėms.
- Tikslas – svorio metimas: vienam žmogui per dieną apie 1900–2100 kcal ir ne mažiau 130 g baltymų.
  `kcal` ir `p` (baltymai, g) – VIENOS porcijos (vieno žmogaus) vertės; `ing` kiekiai – DVIEM.
- Valgymai (`t`): Pusryčiai, Pietūs, Vakarienė, Užkandis.
- Vakarienė dažniausiai gaminama 4 porcijoms (`"batch": true`, pavadinime „(4 porcijos)“ NErašyk) – tada kitos
  dienos pietūs yra likutis: `{"t": "Pietūs", "left": true}` (programėlė pati parodo, kas tai, net jei vakarienė pakeista).
  Pietūs, kurie nėra likutis (pvz. šeštadienį ar po vakarienės be likučio), – įprastas receptas dviem.
- Pagrindą sudaro produktai, kurie šią savaitę akcijose (iš menu_ctx): paukštiena, jautiena, kiaušiniai, varškė, jogurtas,
  daržovės, ryžiai, makaronai, bulvės. Paprasti lietuviški patiekalai, iki ~40 min. (troškiniai – ilgiau, bet paprasti).
  Įvairovė – tas pats patiekalas ne daugiau 2–3 kartų per savaitę.
- Šventės (Kūčios, Kalėdos, Naujieji ir pan.): tą dieną planuok tik lengvus pusryčius/pietus, o šventinis valgymas –
  `{"t": "Vakarienė", "fixed": true, "name": "Kūčių vakarienė – šventinis stalas", "kcal": 0, "p": 0, "ing": "", "how": "…"}`
  (`fixed` – nekeičiamas, be pirkinių), pastaba dienos `note`.
- `buy` – to patiekalo pirkiniai, tik akcijose randamos prekės: `{"q": "...", "n": ...}`.
  `q` – trumpi žodžiai, kaip vadinama prekė („vištų kiaušiniai“, „broilerių filė“, „grūdėta varškė“, „brokoliai“), lietuviškai,
  vardininku (ne „lietiniai su varškės“, o „lietiniai“). Tinka tik pati prekė: „citrinos“ neranda „Arbatos su citrina“.
  Tą pačią prekę visur rašyk tais pačiais žodžiais (programėlė sudeda pagal `q`).
  `n` – kiek pakuočių (tokių, kokią menu_check rodo kaip pigiausią), trupmenos leidžiamos: 6 kiaušiniai = 0.6,
  250 g iš 500 g pakuotės = 0.5, 300 g iš 1 kg = 0.3. Programėlė savaitės kiekius sudeda ir apvalina aukštyn.
  Ko akcijose nėra – į `extra`.
- `how` – visi gaminimo žingsniai, kiekvienas atskiru sakiniu (programėlė juos sunumeruoja). Niekada nerašyk „Kaip sekmadienį“,
  „Žr. vakar“ ir pan.: patiekalą galima pakeisti kitu, todėl kartojamam patiekalui žingsnius pakartok.
- `ing` – ingredientai per kablelį, kiekis pradžioje („250 g slyvinių pomidorų, 1 mocarela (125 g)“) – programėlė juos rodo sąrašu.
- `s` – trumpas patiekalo pavadinimas (1–3 žodžiai), rodomas pirkinių sąraše („omletas“, „čili“).
- `alt` – alternatyvūs receptai keitimui (tos pačios taisyklės, iš tos pačios savaitės akcijų, kitokie nei dienose):
  bent 4 pusryčiai, 3 pietūs, 5 vakarienės (dauguma su `"batch": true`, galima 1 lengva be jo) ir 3 užkandžiai.
  Kiekvienas su `t`, `name`, `s`, `kcal`, `p`, `ing`, `how`, `buy`.
- `extra`: ko dar reikės, bet akcijose nėra (dribsniai, prieskoniai, aliejus…). Tik tai, ko tikrai gali neturėti.
- Viskas lietuviškai, be angliškų žodžių.

## Formatas
```json
{
  "v": 2,
  "week": "2026-12-19", "to": "2026-12-25",
  "created": "2026-12-19T09:50:00+02:00",
  "title": "Savaitės meniu 12.19–12.25",
  "note": "1–2 sakiniai: kas šią savaitę pigu ir kaip sudarytas meniu",
  "target": {"kcal": 2000, "p": 130},
  "days": [
    {"date": "2026-12-19", "name": "Šeštadienis", "note": "",
     "meals": [
       {"t": "Pusryčiai", "name": "Omletas su pomidorais ir mocarela", "s": "omletas", "kcal": 460, "p": 32,
        "ing": "6 kiaušiniai, 1 mocarela (125 g), 250 g slyvinių pomidorų", "how": "Trumpai, 1–3 sakiniai.",
        "buy": [{"q": "vištų kiaušiniai", "n": 0.6}, {"q": "mozzarella", "n": 1}, {"q": "slyviniai pomidorai", "n": 0.5}]},
       {"t": "Pietūs", "name": "…", "s": "…", "kcal": 0, "p": 0, "ing": "…", "how": "…", "buy": []},
       {"t": "Vakarienė", "batch": true, "name": "Kalakutienos ir pupelių čili su ryžiais", "s": "čili", "kcal": 715, "p": 57,
        "ing": "…", "how": "… Pusę palik rytojaus pietums.", "buy": [{"q": "smulkinta kalakutiena", "n": 2}]},
       {"t": "Užkandis", "name": "Kefyras ir mandarinai", "s": "užkandis", "kcal": 205, "p": 8, "ing": "…", "how": "", "buy": []}
     ]},
    {"date": "2026-12-20", "name": "Sekmadienis", "note": "",
     "meals": [
       {"t": "Pusryčiai", "...": "..."},
       {"t": "Pietūs", "left": true},
       {"t": "Vakarienė", "batch": true, "...": "..."}
     ]}
  ],
  "alt": [
    {"t": "Vakarienė", "batch": true, "name": "…", "s": "…", "kcal": 600, "p": 55, "ing": "…", "how": "…", "buy": [{"q": "…", "n": 1}]}
  ],
  "extra": ["avižiniai dribsniai", "česnakai"],
  "prep": "Patarimai: ką užšaldyti, kada pirkti (pagal akcijų pabaigą), ką paruošti iš anksto."
}
```
