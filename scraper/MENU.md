# Savaitės meniu (menu.json)

Meniu kas savaitę sudaro suplanuota Claude užduotis (šeštadienį po kainų rinkimo). Programėlė jį rodo skiltyje
„🍽️ Meniu“, o `shop` prekes pati įdeda į pirkinių sąrašą (krepšelio skiltyje), kai atsiranda naujas meniu.

## Eiga
1. `python3 scraper/menu_ctx.py` – savaitės datos, šventės ir šiuo metu akcijose esantys maisto produktai.
2. Sudaryk `menu.json` (formatas žemiau) pagal taisykles.
3. `python3 scraper/menu_check.py` – patikrina formatą, dienos kalorijas/baltymus ir ar kiekviena `shop` prekė
   randama akcijose (tas pats atrinkimas kaip programėlėje). Taisyk, kol nebelieka klaidų.
4. Įrašyk į repo (`git pull --rebase`, commit „Savaitės meniu MM.DD–MM.DD“, push).

## Taisyklės
- **Nededama: kiauliena (ir jos gaminiai – kumpis, šoninė, dešros), žuvis ir jūros gėrybės, grikiai.**
  menu_check.py tai tikrina (sąrašas `NO`), menu_ctx.py tokių prekių nerodo. Baltymai – vištiena, kalakutiena,
  jautiena, kiaušiniai, varškė, jogurtas, sūris, ankštiniai.
- 7 dienos nuo `week` (šeštadienis) iki penktadienio. Dviem žmonėms.
- Tikslas – svorio metimas: vienam žmogui per dieną apie 1900–2100 kcal ir ne mažiau 130 g baltymų.
  `kcal` ir `p` (baltymai, g) – VIENOS porcijos (vieno žmogaus) vertės; `ing` kiekiai – DVIEM.
- Valgymai: Pusryčiai, Pietūs, Vakarienė ir (jei reikia baltymų/kalorijų) Užkandis.
  Taupant laiką: vakarienė gaminama 4 porcijoms, o likutis – kitos dienos pietūs (tada `how`: „Likutis nuo vakar“).
- Pagrindą sudaro produktai, kurie šią savaitę akcijose (iš menu_ctx): paukštiena, jautiena, kiaušiniai, varškė, jogurtas,
  daržovės, ryžiai, makaronai, bulvės. Paprasti lietuviški patiekalai, iki ~40 min. Įvairovė – ta pati vakarienė ne daugiau 2 kartų.
- Šventės (Kūčios, Kalėdos, Naujieji ir pan.): tą dieną planuok tik lengvus pusryčius/pietus, o vakarienė –
  „Šventinis stalas“ (kcal/p apytiksliai arba 0), pastaba `note`.
- `shop`: tik prekės, kurios randamos akcijose. `q` – trumpi žodžiai, kaip prasideda prekės pavadinimas
  („kiaušiniai“, „vištienos krūtinėlės filė“, „grūdėta varškė“, „brokoliai“), lietuviškai, vardininku.
  `n` – kiek pakuočių/vienetų (kg prekėms – kiek kg, apvalinant aukštyn). `for` – kam (trumpai).
- `extra`: ko dar reikės, bet akcijose nėra (svogūnai, prieskoniai, aliejus…). Tik tai, ko tikrai gali neturėti.
- Viskas lietuviškai, be angliškų žodžių.

## Formatas
```json
{
  "v": 1,
  "week": "2026-12-19", "to": "2026-12-25",
  "created": "2026-12-19T09:50:00+02:00",
  "title": "Savaitės meniu 12.19–12.25",
  "note": "1–2 sakiniai: kas šią savaitę pigu ir kaip sudarytas meniu",
  "target": {"kcal": 2000, "p": 130},
  "days": [
    {"date": "2026-12-19", "name": "Šeštadienis", "note": "",
     "meals": [
       {"t": "Pusryčiai", "name": "Omletas su špinatais ir sūriu", "kcal": 480, "p": 34,
        "ing": "6 kiaušiniai, 100 g špinatų, 60 g sūrio", "how": "Trumpai, 1–3 sakiniai."}
     ]}
  ],
  "shop": [{"q": "kiaušiniai", "n": 2, "for": "omletai, salotos"}],
  "extra": ["svogūnai", "česnakai"],
  "prep": "Sekmadienio paruošimas: išvirti ryžių 3 dienoms, supjaustyti daržoves."
}
```
