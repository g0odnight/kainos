"""Rinkimo pagalbinių funkcijų testai: PL žodynas ir vertimo pasirinkimas, Biedronkos OCR taisymai, dublikatai,
rinkimo sveikata ir duomenų failo patikra.   python -m unittest discover -s tests -v"""
import contextlib, copy, datetime, io, json, os, pathlib, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper")); sys.path.insert(0, str(ROOT / "tests"))
import biedronka, categories, history, leaflets, pl_cat, pl_dict, pl_lt, health, validate_data

try:
    import scrape, scrape_pl  # reikia playwright paketo (importuojamas modulio pradžioje)
except ImportError:
    scrape = scrape_pl = None


class Kategorijos(unittest.TestCase):
    """Dažniausiai painiotos LT prekės (2026-12-23 peržiūra)."""
    def test_lietuviski_pavadinimai(self):
        for cat, names in {
            "mesa": ["Kiaulienos liežuviai, 1 kg", "Amerikietiški BBQ šonkauliai, šonkauliai mėlynių marinate, 900 g", "Atrinktiems SAMSONO gaminiams", "Virtas KARKOS vyniotinis, 400 g", "Virta KREKENAVOS ARBATINĖ dešra, 700 g"],
            "zuvis": ["Amerikinių polakų filė, 1 kg", "Ryklinio šamo filė VIKING, 800 g", "Tunui CALVO, saulėgrąžų aliejuje, 6 x 65 g", "Paprastojo sterko filė, atšildyta, su oda, 500–800 g", "Lašišų filė VIČI NORWEGIAN, 160 g"],
            "pienas": ["Saldintas sutirštintas ROKIŠKIO pienas, 397 g", "Keptas LUKŠIŲ sūris su prieskoniais, 1 kg", "Šviežios plėšomos sūrio dešrelės PIK-NIK, 140 g", "Jogurto gėrimas ACTIMEL, 4x100 g"],
            "duona": ["Juoda duona su saulėgrąžomis JORĖ, 280 g", "Mini raguoliai 7 DAYS su kakavos skonio įdaru, 185 g"],
            "konservai": ["Pomidorai savo sultyse, 400 g", "Pomidorų kečupas HEINZ, 570 g", "Sojų padažas KIKKOMAN, 150 ml", "Raugintiems kopūstams, 1 kg"],
            "vaisiai": ["Pomidorai cherry, 250 g", "Baltagūžiams kopūstams, 1 kg", "Ličiai, 1 kg"],
            "uzkandziai": ["Džiovintos slyvos be kauliukų, 200 g", "Kukurūzų rutuliukai TAFFEL sūrio skonio, 260 g", "Bulvių lazdelės POMSTICKS, 85 g"],
            "saldumynai": ["ARBATINIAI sausainiai, 600 g", "Saldainiai FLAKSI, kakavos skonio, 1 kg", "Šokoladiniai saldainiai PAUKŠČIŲ PIENAS, 420 g"],
            "konditerija": ["Eklerai mini su varškės įdaru, 200 g", "Pyragas su varške ir razinomis, 400 g", "Šakočiams, įv. rūšių", "Sviestinis MOČIUTĖS šakotis, 1 kg", "Meduolių rinkinys glaistytas pieniniu šokoladu, 500 g"],
            "kulinarija": ["Didžkukuliai su mėsos NATALI, 400 g", "BALTOJI mišrainė, 350 g"],
            "gerimai": ["Nealkoholinis alus, 0,5 l", "Gazuotas gėrimas PEPSI, 2 l", "Arbatos gėrimas KOMBUCHA, 0,5 l", "Gaz. juodoji arbata NESTEA, mangų sk. 0,33 l"],
            "alkoholis": ["Degtinė NEMIROFF ORIGINAL, dėž. su 3 stiklinėmis, 0,7 l"],
            "buitine": ["Popieriniai rankšluosčiai GRITE FAMILY XL, 1 vnt"],
            "kosmetika": ["Kvapusis parfumuotas vanduo BELLAVITA LUXURY, 3 x 20 ml", "Vienkartiniai skutuvai BIC FLEX 4, 3 vnt"],
            "vaikai": ["Sauskelnės PANDA, 14 vnt", "Spalv. kn. PRINCESĖ. SPALVINK", "Ekologiška tyrelė PONN, 100 g"],
            "namai": ["Sąsiuvinis VARNA, linijomis, 12 l.", "Lėkštė ORCHIDĖJA, 19cm", "Elementai GP, 6 vnt", "MAKU kokteilinių taurių rinkinys: 450 ml"],
            "gyvunai": ["Skanėstas katėms PRIMACAT, pagalvėlės, 60 g", "Kreminiai skanėstai su lašiša SHEBA, 4*12 g"],
        }.items():
            for n in names: self.assertEqual(categories.classify(n), cat, n)

    def test_lenkiski_pavadinimai(self):
        v = pl_cat.Vocab(["Mandarynki", "Koparka"])
        self.assertEqual(pl_cat.classify("Koparka na gąsienicach zdalnie sterowa.", v, categories.classify("Nuotolinio valdymo ekskavatorius")), "vaikai")
        self.assertEqual(pl_cat.classify("Kalendarz adwentowy Littlest Pet", v), "vaikai")
        self.assertEqual(pl_cat.classify("Zestaw 2 naczyń do gotowania Tefal", v), "namai")
        for n, c in [("Kret żel do udrożniania rur 700 g", "buitine"), ("Solidarność Śliwka Nałęczowska, 490 g", "saldumynai"), ("Galaretki Wawel Fresh&Fruity 7kg luz", "saldumynai"), ("Rolada z kaczką, max.1,5kg", "mesa")]:
            self.assertEqual(pl_cat.classify(n, v), c, n)


@unittest.skipIf(scrape_pl is None, "nėra playwright")
class Patikros(unittest.TestCase):
    """Lenkijos kainų ir nuolaidų patikros prieš įrašant."""
    def run_sane(self, *rs):
        res = {"Biedronka": [dict({"old": None, "deal": ""}, **r) for r in rs]}
        with contextlib.redirect_stdout(io.StringIO()): scrape_pl.sane(res)
        return res["Biedronka"]

    def test_neimanoma_kaina_ismetama(self):
        self.assertEqual(self.run_sane({"name": "Ciasto makowe świąteczne, 550", "price": 211.0}), [])
        self.assertEqual(len(self.run_sane({"name": "Ciasto makowe świąteczne, 550 g", "price": 21.1})), 1)
        self.assertEqual(len(self.run_sane({"name": "Robot kuchenny, 1 szt", "price": 499.0})), 1)

    def test_nuolaida_ir_sena_kaina(self):
        a, b, c = self.run_sane({"name": "Schab, 100 g", "price": 12.99, "old": 16.99, "deal": "−46 %"}, {"name": "Makowiec", "price": 16.99, "old": 31.65, "deal": "−10 %"}, {"name": "Ser", "price": 5.0, "old": 10.0, "deal": "−50 %"})
        self.assertEqual((a["old"], a["deal"]), (16.99, "antra prekė −46 %")); self.assertEqual((b["old"], b["deal"]), (None, "−10 %")); self.assertEqual(c["old"], 10.0)

    def test_kaufland_kaina_uz_kg(self):
        self.assertEqual(scrape_pl.p_kaufland("Zarzeccy Sp. z o.o.\nSer koryciński\n100 g\n(= 64,90 / kg)\n64,90")["name"], "Zarzeccy Sp. z o.o. Ser koryciński, 1 kg")
        self.assertEqual(scrape_pl.p_kaufland("Sokołów\nSzynka jak u dziadka\n100 g\n(= 37,90 / kg)\n-20%\n3,79")["name"], "Sokołów Szynka jak u dziadka, 100 g")

    def test_sveriama_preke(self):
        v = pl_cat.Vocab([])
        self.assertEqual(pl_lt.prepare("Banan na wagę", v)[:2], ("banan", ["1 kg"])); self.assertEqual(pl_lt.prepare("Mandarynki, nawagę", v)[1], ["1 kg"])


class PlDict(unittest.TestCase):
    def test_santrumpos(self):
        self.assertEqual(pl_dict.expand_abbr("wędz. Półtł."), "wędzony półtłusty")

    def test_vienetai(self):
        self.assertEqual(pl_dict.units("10 szt."), "10 vnt.")
        for x in ("6 elem.", "6 el.", "6 elementów", "6 elementy"): self.assertEqual(pl_dict.units(pl_cat.SIZE.search("Zestaw " + x).group(0)), "6 dal.", x)
        self.assertEqual(pl_dict.units("2 opak."), "2 pak.")

    def test_zodynas(self):
        self.assertEqual(pl_dict.word("masło"), "sviestas")
        self.assertEqual(pl_dict.word("ser"), "sūris")

    def test_klaidingas_automatinis_vertimas_pakeiciamas(self):
        """Tikri nesusipratimai: automatinis vertimas apie ką kita – imamas žodynas."""
        for pl, mt, lt in [("krówka mleczna luz", "šviežių vištų medus", "pieno karvutės (saldainiai) sveriamos"), ("praliny orzechowe", "ferero prinines", "riešutų šokoladiniai saldainiai"),
                           ("filety śledziowe w śmietanie", "menkių filė grietinėlės", "silkių filė grietinėje")]:
            self.assertEqual(pl_dict.choose(pl, mt), lt, pl)
        self.assertTrue(pl_lt._invented("Bochen w stylu rustykalnym", "weather forecast"))
        self.assertEqual(pl_lt.prepare("Napój gazowany Coca Cola, Fanta lub Sprite", pl_cat.Vocab(["napój gazowany lub"], pl_lt.WORDS))[0], "napój gazowany")

    def test_rodomas_vertimas(self):
        for a, lt in [(("sviestas", ["200 g"], ["Lurpak"]), "Sviestas, 200 g · Lurpak"), (("", ["2 l"], ["Coca-Cola"]), ""), (("911", [], ["LaFerrari"]), ""), (("menkės filė iš", ["100 g"], ["Marinero"]), "Menkės filė, 100 g · Marinero"),
                      (("su saldumynais", [], ["Lupilu", "Sklep"]), "Lupilu Sklep su saldumynais"), (("želė želė", ["6x11g"], ["Vidal"]), "Želė, 6x11g · Vidal")]:
            self.assertEqual(pl_lt.compose(*a), lt)
        self.assertNotEqual(pl_cat.classify("Kurkuma 100g", None, "kita"), "kita")

    def test_sveriamos_prekes_svoris(self):
        """Dėžės ar gabalo svoris lietuviškame pavadinime nerodomas – kaina yra už 1 kg."""
        V = pl_cat.Vocab([])
        for n, t in [("Cukierki Zozole Cola 8,5kg luz", "cukierki"), ("Ser salami max. 2kg", "ser salami"), ("Śledź solony 4kg luz", "śledź solony luz"), ("Ser tł max4kg", "ser")]:
            text, sizes, _ = pl_lt.prepare(n, V)
            self.assertEqual(sizes, ["1 kg"], n); self.assertTrue(text.startswith(t.split()[0]) and not any(c.isdigit() for c in text) and "max" not in text, text)
        self.assertEqual(pl_lt.prepare("Napój Pepsi Max 330ml", V)[1], ["330ml"])

    def test_derinimas_ir_linksniai(self):
        """Žodis po žodžio verčiamas pavadinimas turi būti taisyklingas: giminė, skaičius, linksnis ir pažyminio vieta."""
        for pl, lt in {"winogrono jasne bezpestkowe": "vynuogės šviesios be sėklų", "filet z kurczaka": "vištienos filė", "kiełbasa wieprzowa wędzona": "kiaulienos dešra rūkyta",
                       "jogurt o smaku truskawkowym": "braškių skonio jogurtas", "telewizor z obrotowym ekranem": "televizorius su besisukančiu ekranu", "pizza z salami": "pica su saliamiu",
                       "kiełbasa z szynki": "dešra iš kumpio", "sok pomarańczowy": "apelsinų sultys", "ciastka bez cukru": "sausainiai be cukraus"}.items():
            self.assertEqual(pl_dict.gloss(pl)[0], lt, pl)
        self.assertEqual([pl_dict.inflect("saldus", g) for g in ("f", "mp", "fp")], ["saldi", "saldūs", "saldžios"])
        self.assertEqual([pl_dict.decline("ekranas", "m", c) for c in "ig"], ["ekranu", "ekrano"])

    def test_planas_atitinka_parduotuviu_sarasa(self):
        """Kiekviena stores.json parduotuvė renkama lygiai viename darbe (ir nelieka pašalintų)."""
        import plan
        cfg = json.loads((pathlib.Path(plan.__file__).parent / "stores.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(s for g in plan.LT for s in g["stores"].split(",")), sorted(k for k in cfg if not k.startswith("_")))

    def test_sauktukas_nevirsta_o_dieve(self):
        """„! pomadka“ automatinis vertimas versdavo „O, Dieve!“, „nr 160“ – „No 160“."""
        names = ["! pomadka do ust, nr 100"]
        t = pl_lt.prepare(names[0], pl_cat.Vocab(names, pl_lt.WORDS))[0]
        self.assertRegex(t, r"^\w")
        for bad in ("O, Dieve!", "face base, 20, No 160 vanilė"): self.assertFalse(pl_lt._ok(bad), bad)
        self.assertTrue(pl_lt._ok("lūpdažis, nr. 100"))

    def test_perziuretos_frazes_pirmiau_automatinio(self):
        for pl, mt, lt in (("odmrażacz do szyb", "atšildymo į stiklą", "stiklų atitirpiklis"), ("szponder wołowy", "jautienos kemperis", "jautienos krūtininė"),
                           ("migdały chrupiące prażone", "braškės ir žemuogės", "migdolai traškūs skrudinti"), ("poduszka pikowana", "", "pagalvė dygsniuota")):
            self.assertEqual(pl_dict.choose(pl, mt), lt, pl)

    def test_geras_automatinis_vertimas_paliekamas(self):
        self.assertEqual(pl_dict.choose("masło extra", "Sviestas ekstra"), "Sviestas ekstra")

    def test_praleidziantis_vertimas_keiciamas_zodynu(self):
        t = pl_dict.choose("ser żółty gouda plastry", "Gouda sūris")
        self.assertIn("sūris", t); self.assertIn("griežinėliai", t)

    def test_savaitines_perziuros_papildymai(self):
        self.assertTrue(set(pl_dict.EXT) >= {"words", "phrases", "brands", "head", "strong"})
        for k, v in pl_dict.EXT["words"].items(): self.assertEqual(pl_dict.WORDS[k], v)

    def test_matmenu_santrumpos(self):
        self.assertEqual(pl_dict.expand_abbr("Salaterka, śr. 14 cm"), "Salaterka, średnica 14 cm")

    def test_pagrindinis_zodis_ne_kiekis(self):
        self.assertEqual(pl_dict.head_lt("wszystkie pierniki"), pl_dict.word("pierniki"))

    def test_prisigalvotas_vertimas_atmetamas(self):
        self.assertTrue(pl_lt._invented("Kalendarz adwentowy Littlest Pet", "AK Advento kalendorius"))
        self.assertTrue(pl_lt._invented("WSZYSTKIE CZEKOLADY E.WEDEL", "Visos šokoladinės daržovės"))
        self.assertTrue(pl_lt._invented("Figa sztuka", "Fig art"))
        self.assertFalse(pl_lt._invented("Mieszanka warzywna Ogórki", "Agurkų daržovių mišinys"))
        self.assertFalse(pl_lt._invented("Masło extra", "Sviestas ekstra"))


@unittest.skipIf(scrape_pl is None, "nėra playwright")
class Ocr(unittest.TestCase):
    def setUp(self):
        self.res = {
            "Biedronka": [{"name": n} for n in (
                "Kawa mielona Jacobs Krónung, 500 g", "Piwo rózne rodzaje", "Ser plastry ai Światowid, Morski",
                "Woda perfumowana Sweet Tooth by Sabrina Carpenter, 30 ml", "Zabawki Pokemon pluszak", "Pluszak KĘ panda",
                "Szynka ok. 1 kg Krakus", "XQZRT BLARGH WMMPF")],
            "Kaufland": [{"name": n} for n in (
                "Kawa Jacobs Krönung 500 g", "Jacobs Krönung ziarnista", "Szampon różne rodzaje", "Płyn różne rodzaje",
                "Ser Światowid plastry", "Pluszak Pokémon", "Pokémon figurka", "Woda perfumowana", "Szynka Krakus", "Perfumy Sweet Tooth Sabrina Carpenter")]}

    def names(self):
        r = copy.deepcopy(self.res); scrape_pl.clean_ocr(r); return [x["name"] for x in r["Biedronka"]]

    def test_diakritiku_klaidos_taisomos(self):
        n = self.names()
        self.assertIn("Kawa mielona Jacobs Krönung, 500 g", n)
        self.assertIn("Piwo różne rodzaje", n)

    def test_be_diakritiko_paliekama_kaip_leidinyje(self):
        self.assertIn("Zabawki Pokemon pluszak", self.names())

    def test_ocr_likuciai_ismetami(self):
        n = self.names()
        self.assertIn("Ser plastry Światowid, Morski", n)
        self.assertIn("Pluszak panda", n)

    def test_prielinksniai_ir_sutrumpinimai_lieka(self):
        n = self.names()
        self.assertIn("Woda perfumowana Sweet Tooth by Sabrina Carpenter, 30 ml", n)
        self.assertIn("Szynka ok. 1 kg Krakus", n)

    def test_neatpazinti_zodziai_ismetami(self):
        self.assertFalse(any("BLARGH" in x for x in self.names()))

    def test_lev1(self):
        self.assertTrue(scrape_pl._lev1("napóć", "napój"))
        self.assertTrue(scrape_pl._lev1("wędin", "wędlin"))
        self.assertFalse(scrape_pl._lev1("masło", "mleko"))

    def test_galunes_nelaikomos_ocr_klaida(self):
        self.assertFalse(scrape_pl._diacritic_diff("złotą", "złote"))
        self.assertFalse(scrape_pl._diacritic_diff("głowy", "głowa"))
        self.assertTrue(scrape_pl._diacritic_diff("rózne", "różne"))


@unittest.skipIf(scrape_pl is None, "nėra playwright")
class Siuksles(unittest.TestCase):
    def test_vardai_be_prekes_ismetami(self):
        for n in ("RÓŻNE RODZAJE", "Do wyboru w cenie", "Kraina Mięs", "PŁYN DO", "PRODUKT POLSKI"): self.assertTrue(pl_cat.JUNK.search(n), n)
        for n in ("Płyn do naczyń Ludwik", "Kraina Mięs Filet z kurczaka", "Do wyboru Lalka Barbie", "Wszystkie sery żółte", "7 Days Croissant", "Fast Food frytki"): self.assertFalse(pl_cat.JUNK.search(n), n)


class Kiekiai(unittest.TestCase):
    """Biedronka: pakuotės dydis iš kainos už kg / l, kuri leidinyje visada parašyta po pavadinimu."""
    def test_dydis_is_kainos_uz_kg(self):
        for price, line, size in [(3.79, "37,90 zł/kg", "100 g"), (5.99, "29,95 zł/kg", "200 g"), (12.99, "1,30 zł/100 g", "1 kg"), (2.49, "7,55 zł/l", "330 ml"),
                                  (6.99, "3,50 zł/l", "2 l"), (22.99, "44,21 zł/kg", "520 g")]:
            self.assertEqual(biedronka._size(price, ["Pavadinimas", line]), size, line)

    def test_desimtainis_kablelis_lieka(self):
        self.assertEqual(biedronka._name_from(["Pomarańcze,opak. 1,5 kg", "3,99 zł/kg"]), "Pomarańcze, opak. 1,5 kg")
        self.assertEqual(biedronka._fin(["Napój gazowany", "1,75"]), "Napój gazowany 1,75")
        self.assertEqual(biedronka._fin(["Ser plastry", "Morski, 5"]), "Ser plastry Morski")

    def test_nepatikimas_dydis_nerasomas(self):
        self.assertEqual(biedronka._size(9.99, ["18,33 zł/l"]), "")                                  # 545 ml – blogai perskaityta kaina
        self.assertEqual(biedronka._size(12.99, ["Cena za 1 kg przed obniżką: 64,90 zł/kg"]), "")    # sena kaina

    def test_istorija_pereina_prie_pavadinimo_su_dydziu(self):
        with tempfile.TemporaryDirectory() as d:
            here, history.HERE = history.HERE, pathlib.Path(d) / "scraper"; history.HERE.mkdir()
            try:
                out = lambda n: {"stores": ["B"], "items": [[0, n, 5.99, "l", "", "", None, 0, ""]]}
                history.apply(out("Masło Ekstra"), "xx", datetime.date(2026, 12, 1))
                self.assertEqual(history.apply(out("Masło Ekstra, 200 g"), "xx", datetime.date(2026, 12, 2))["fs"], [1])
            finally: history.HERE = here


@unittest.skipIf(scrape is None, "nėra playwright")
class Rinkiniai(unittest.TestCase):
    def test_rinkinio_dalys_nerodomos(self):
        """„Rinkinys Nr. 5“ (27,99 €) – gretimame puslapyje šaltinis kaip atskiras prekes įrašo jo dalis su ta pačia kaina."""
        D = [{"title": "Alyvuogės ILIDA, 150 g", "promoPrice": 27.99, "pageNumber": 10}, {"title": "Rinkinys Nr. 5", "promoPrice": 27.99, "pageNumber": 11, "details": "vynas, alyvuogės"},
             {"title": "Alus Rinkinys Nr. 1", "promoPrice": 15.99, "pageNumber": 2, "details": "ilgas aprašymas"}, {"title": "Rinkinys Nr. 1", "promoPrice": 15.99, "pageNumber": 3, "details": "su alumi"},
             {"title": "Džinas, 0,7 l", "promoPrice": 27.99, "pageNumber": 20}, {"title": "Vynas, 0,75 l", "promoPrice": 9.99, "pageNumber": 10}, {"title": "−20 % sūriams", "promoPrice": None, "pageNumber": 10}]
        self.assertEqual([x["title"] for x in scrape.drop_set_parts(D)], ["Rinkinys Nr. 5", "Alus Rinkinys Nr. 1", "Džinas, 0,7 l", "Vynas, 0,75 l", "−20 % sūriams"])
        self.assertEqual(scrape.drop_set_parts(D[4:]), D[4:])


@unittest.skipIf(scrape is None, "nėra playwright")
class Pavadinimai(unittest.TestCase):
    def test_sutvarkomi(self):
        T = lambda st, n, p=1.0, u=("", "", None, ""): (lambda r: r and (r[0], r[2][3]))(scrape.tidy(st, n, p, u))
        for st, n, p, w in [("Rimi", "31% Sausainiai ar pyragaičiai MILKA, 132-175 g", 3.99, ("Sausainiai ar pyragaičiai MILKA, 132-175 g", "−31 %")), ("Kubas", "Prieskoniai SALDVA, (Nuolaida taikoma kasoje)", None, ("Prieskoniai SALDVA", "")),
                            ("Norfa", "Saldainių rinkinys EMOTI CHRISTMAS SELECTION: g, 54,83 Eur/kg", 3.29, ("Saldainių rinkinys EMOTI CHRISTMAS SELECTION: 60 g", "")),
                            ("Šilas", "Saldumynų rinkinys MAŠINA: 125 g, 1 kg – 34,32 €", 4.29, ("Saldumynų rinkinys MAŠINA: 125 g", "")), ("Promo", "Sūrių rinkinys NOBE: • su gaubtu • 600 g • 34,82 Eur/kg", 20.89, ("Sūrių rinkinys NOBE: su gaubtu, 600 g", "")),
                            ("Norfa", "Lauštuvų rinkinys PROHELFER: 4 vnt./rink.", 1.79, ("Lauštuvų rinkinys PROHELFER: 4 vnt.", "")), ("Maxima", "Pienas ROKIŠKIO, 2,5 % rieb., 1 l", 1.09, ("Pienas ROKIŠKIO, 2,5 % rieb., 1 l", "")),
                            ("Lidl", "OCEAN SEA Su Lidl Plus Jūrinių lydekų filė, 500 g", 2.89, ("OCEAN SEA Jūrinių lydekų filė, 500 g", "su Lidl Plus")), ("Lidl", "COCA-COLA Gazuotas gėrimas, 4020, 2961, 2 l Su Lidl Plus 4021", 1.49, ("COCA-COLA Gazuotas gėrimas, 2 l", "su Lidl Plus")), ("Lidl", "JACOBS Malta kava, 500 g 2046", 5.49, ("JACOBS Malta kava, 500 g", "")),
                            ("Lidl", "3 € kuponas perkant už 30 Eur ar daugiau", 3, None), ("Lidl", "Nuoketvirtadienio,,iki", 8.06, None), ("Lidl", "Nuolaida apsipirkimui", 3, None)]:
            self.assertEqual(T(st, n, p), w, n)

    def test_iprasta_kaina_salia_akcijos(self):
        I = lambda n, p, old=None, d="", a="2026-12-21", b="2026-12-27": [0, n, p, "l", b, a, old, 0, d]
        with contextlib.redirect_stdout(io.StringIO()):
            r = scrape.drop_same([I("LAMBERTZ Meduoliai, 800 g", 3.69, 5.99), I("LAMBERTZ Meduoliai, 800 g", 5.99, a="2026-11-09"), I("Cukrus OETKER, 20 g", .23, .33, "su AČIŪ kortele"), I("Cukrus OETKER, 20 g", .33), I("Kava NESCAFE, 200 g", 5, 8), I("Kava NESCAFE, 200 g", 8, a="2026-12-28", b="2027-01-04")])
        self.assertEqual([x[2] for x in r], [3.69, .23, .33, 5, 8])

    def test_nukirsti_vienetai(self):
        for a, b in [("Gaz.apels.sk.gaiv. gėrimas, FANTA ORANGE, 1,5", "1,5 l"), ("Gaz.natūr. mineralinis vanduo, VYTAUTAS, 500m", "500 ml"), ("Juod. pipirai, citrinos SELECTION BY RIMI, 35", "35 g"), ("Plaukų dažai GARNIER COLOR NATURALS, Nr. 6.34", "6.34"), ("Pienas, 2", "2")]:
            self.assertTrue(scrape.fix_cut(a).endswith(b), scrape.fix_cut(a))

    def test_ta_pati_preke_is_dvieju_saltiniu(self):
        I = lambda n, p, old=None, im=None, d="": [0, n, p, "l", "", "", old, 0, d] + ([None, None, im, ""] if im else [])
        with contextlib.redirect_stdout(io.StringIO()):
            r = scrape.drop_same([I("Mandarinai CLEMENULES, 1 kg", 2.09, 2.99, "x"), I("Mandarinai Clemenules, 1klasė,1 kg", 2.09), I("DELUXE Makaronai", 2.69), I("DELUXE Makaronai, 500 g", 2.69, None, "y"), I("Kremas 70+ AGE, 50 ml", 9), I("Kremas 45+ AGE, 50 ml", 9),
                                  I("Sultys VITAMINAS C, 60ml", 1.59), I("Sultys VITAMINAS D, 60ml", 1.59), I("Pirštinės VIGO, L, 100 vnt", 4.89), I("Pirštinės VIGO, M, 100 vnt", 4.89), I("Sūris DŽIUGAS, 200 g", 3), I("Sūris DŽIUGAS, 180 g", 3), I("Ananasas saldus, 1 vnt.", 2.49), I("Ananasas saldus, 1 vnt", 2.49)])
        self.assertEqual([x[1] for x in r], ["Mandarinai CLEMENULES, 1 kg", "DELUXE Makaronai, 500 g", "Kremas 70+ AGE, 50 ml", "Kremas 45+ AGE, 50 ml", "Sultys VITAMINAS C, 60ml", "Sultys VITAMINAS D, 60ml", "Pirštinės VIGO, L, 100 vnt", "Pirštinės VIGO, M, 100 vnt",
                                            "Sūris DŽIUGAS, 200 g", "Sūris DŽIUGAS, 180 g", "Ananasas saldus, 1 vnt."])

    def test_leidinio_tekstas_tik_patvirtintos_poros(self):
        """iPaper tekste kainos ir pavadinimai susimaišo: imamos tik poros, kurias patvirtina vieneto kaina."""
        t = ("Pasiūlymai galioja 2026 12 15–12 28 -44% 4,99 8,99 Marinuotas ančiukas KITCHEN ME, 1 kg -56% 1,19 2,69 ROKIŠKIO NAMINIS sviestas, 82 % rieb., 180 g (6,61 € / kg) TIK 14,99 Lašišų filė, 1 kg "
             "-50% 0,79 1,59 Mažieji slyviniai pomidorai, 250 g (3,16 € / kg) -30% 1,39 1,99 -40% 1,19 1,99 Fasuoti sunokę avokadai Mandarinai HASS, 2 vnt. (0,70 € / vnt.) CLEMENTINES, 1 kg "
             "2,99 Virtas jautienos liežuvis, 1 kg 18,99 Drebučiai, 250 g (11,56 € / kg) -20% 1,00 Kefyras, 0,9 kg (3,33 € / kg)")
        self.assertEqual([(x[0], x[1], x[4]) for x in leaflets.parse_ipaper(t, 2026)], [("ROKIŠKIO NAMINIS sviestas, 82 % rieb., 180 g", 1.19, 2.69), ("Mažieji slyviniai pomidorai, 250 g", 0.79, 1.59)])

    def test_nesutampancios_kainos(self):
        A = {("Sausainiai GAIDELIS MINI 380 g", 1.39): ("2026-12-29", "", None, ""), ("Pienas ROKIŠKIO, 1 l", 1.09): ("2026-12-29", "", None, ""), ("Arbata ETNO, 40 g", 2.79): ("2026-12-29", "", None, "")}
        B = {("NAUJA! Sausainiai GAIDELIS MINI, 380 g", 4.49): ("2026-12-29", "", 4.99, ""), ("Pienas ROKIŠKIO, 1 l", 1.09): ("2026-12-29", "", None, ""), ("Arbata ETNO, 40 g", 2.99): ("2026-12-22", "", None, "")}
        with contextlib.redirect_stdout(io.StringIO()): scrape.drop_conflicts("Maxima", A, B)
        self.assertEqual([n for n, _ in A], ["Pienas ROKIŠKIO, 1 l", "Arbata ETNO, 40 g"])      # kitas laikotarpis – ne klaida

    def test_lidl_pdf_ir_paveikslelis(self):
        U = lambda old=None, d="": ("2026-12-27", "2026-12-21", old, d)
        A = {("BIRUTĖ Gazuotas mineralinis vanduo, 1.5 l", .49): U(), ("Mango", .39): U(), ("Šviežias viščiukas broileris, 1 kg", 2.89): U(), ("Paštetas katėms, 400 g", 1.19): U(), ("Karpačas, 120 g", 4.99): U(), ("Žaliasis avokadas", .39): U()}
        B = {("BIRUTĖ Gazuotas mineralinis vanduo, 1,5 l", 2.94): U(None, "su Lidl Plus"), ("Mango", 2.38): U(3.98, "su Lidl Plus"), ("Šviežias viščiukas broileris, 1 kg", 1.99): U(2.89), ("Paštetas katėms, 4 x 85 g", 1.79): U(1.99),
             ("Karpačas, 120 g", 3.99): U(4.99, "su Lidl Plus"), ("Žaliasis avokadas", 1.78): U(2.78, "su Lidl Plus"), ("Žaliasis avokadas", .39): U()}
        with contextlib.redirect_stdout(io.StringIO()): scrape.lidl_agree(A, B)
        self.assertEqual([n for n, _ in A], ["BIRUTĖ Gazuotas mineralinis vanduo, 1.5 l", "Paštetas katėms, 400 g", "Karpačas, 120 g", "Žaliasis avokadas"])
        self.assertEqual(A[("BIRUTĖ Gazuotas mineralinis vanduo, 1.5 l", .49)][3], "su Lidl Plus, 6 vnt. už 2,94 €"); self.assertEqual(len(B), 6)

    def test_lidl_keli_vienetai(self):
        """„−80 % antram“: stambi kaina leidinyje – tik antrojo vieneto, tikroji – iš „2 vnt. = 1,78 €“."""
        import lidl
        b = lambda x, y, h, t: {"x0": x, "y0": y, "x1": x + 60, "y1": y + h, "h": h, "t": t, "lines": t.split("\n")}
        self.assertEqual(lidl.parse_page([b(10, 100, 12, "Žaliasis avokadas"), b(10, 114, 9, "1 vnt. = 0,99 € 2 vnt. = 1,78 €"), b(60, 130, 40, "0,39"),
                                          b(300, 100, 12, "Pyragas 3,99 Tinginys"), b(300, 114, 9, "300 g 1 kg = 6,97 €"), b(350, 130, 40, "2,09")]),
                         [("Pyragas Tinginys, 300 g", 2.09, None), ("Žaliasis avokadas", 0.89, None, "2 vnt. už 1,78 €")])

    def test_papildymas_is_kito_saltinio(self):
        """PDF nemato „su Lidl Plus“ ir dalies senų kainų – paimama iš akcijuseklys.lt; kategorijos (5-as laukas) lieka."""
        A = {("PILOS Sviestas, 82 %, 180 g", .55): ("2026-12-27", "2026-12-21", .94), ("Geltonieji svogūnai, 1 kg", .28): ("2026-12-27", "2026-12-21", None), ("peleku, 1 kg", 9.99): ("2026-12-27", "", None), ("Pienas ROKIŠKIO, 1 l", 1.09): ("", "", None, "", ["x"])}
        B = {("Sviestas, 82 %, 180 g", .55): ("2026-12-27", "2026-12-21", .94, "su Lidl Plus"), ("Geltonieji svogūnai, 1 kg", .28): ("2026-12-27", "2026-12-21", .59, ""), ("Skrostas otas su peleku, 1 kg", 9.99): ("2026-12-27", "", 12.99, ""),
             ("Pienas ROKIŠKIO, 1 l", 1.09): ("2026-12-28", "2026-12-15", 1.49, "su Mano Rimi kortele"), ("Ličiai, 1 kg", 5.49): ("2026-12-27", "", 7.99, "")}
        self.assertEqual(scrape.merge_extra(A, B), 1)
        self.assertEqual({n: u[2:4] for (n, _), u in A.items()}, {"PILOS Sviestas, 82 %, 180 g": (.94, "su Lidl Plus"), "Geltonieji svogūnai, 1 kg": (.59, ""), "Skrostas otas su peleku, 1 kg": (12.99, ""), "Pienas ROKIŠKIO, 1 l": (1.49, "su Mano Rimi kortele"), "Ličiai, 1 kg": (7.99, "")})
        self.assertEqual(A[("Pienas ROKIŠKIO, 1 l", 1.09)][4], ["x"])

    def test_vieneto_kaina_ne_prekes_kaina(self):
        I = lambda n, p, im=None: [0, n, p, "l", "", "", None, 0, ""] + ([None, None, im, ""] if im else [])
        with contextlib.redirect_stdout(io.StringIO()):
            r = scrape.drop_unit_dups([I("Tarkuotas mocarelos sūris, 250 g", 1.49), I("MILBONA Tarkuotas mocarelossūris", 5.96), I("Kojinės MYWEAR, 2 vnt.", 2.38, "x"), I("Kojinės MYWEAR rožinės", 1.19, "y"), I("Mango", 0.39)])
        self.assertEqual([x[1] for x in r], ["Tarkuotas mocarelos sūris, 250 g", "Kojinės MYWEAR, 2 vnt.", "Kojinės MYWEAR rožinės", "Mango"])


class Dublikatai(unittest.TestCase):
    def test_persidengiantys_leidiniai(self):
        R = lambda f, u, d="", p=1.79, n="Karp 100 g": {"name": n, "price": p, "from": f, "until": u, "deal": d}
        J = lambda *rs: [(x["from"][8:], x["until"][8:], x["deal"]) for x in scrape_pl.join_periods(list(rs))]
        self.assertEqual(J(R("2026-12-22", "2026-12-23", "−44 %"), R("2026-12-20", "2026-12-23", "antra prekė −44 %")), [("20", "23", "antra prekė −44 %")])
        self.assertEqual(J(R("2026-12-20", "2026-12-21", "−72 %"), R("2026-12-22", "", "−72 %")), [("20", "", "−72 %")])      # iš eilės; naujesnio pabaiga nežinoma
        self.assertEqual(J(R("2026-12-20", ""), R("2026-12-22", "2026-12-23")), [("20", "23", "")])
        self.assertEqual(J(R("2026-12-20", "2026-12-20"), R("2026-12-22", "2026-12-23")), [("20", "20", ""), ("22", "23", "")])      # tarp jų – tarpas
        self.assertEqual(len(J(R("2026-12-20", "2026-12-23", "2+1 gratis"), R("2026-12-22", "2026-12-23", "−50 %"))), 2)
        self.assertEqual(len(J(R("2026-12-20", "2026-12-23"), R("2026-12-20", "2026-12-23", p=1.99))), 2)

    def test_lieka_viena_su_data(self):
        r = {"Dino": [{"name": "Masło Extra 200 g", "price": 5.99, "from": "2026-12-21", "until": "", "deal": ""},
                      {"name": "MASŁO extra, 200 g", "price": 5.99, "from": "2026-12-21", "until": "2026-12-23", "deal": "2+1"},
                      {"name": "Masło Extra 200 g", "price": 6.49, "from": "2026-12-21", "until": "2026-12-23", "deal": ""}]}
        scrape_pl.drop_dups(r)
        self.assertEqual(len(r["Dino"]), 2)
        a = [x for x in r["Dino"] if x["price"] == 5.99][0]
        self.assertEqual((a["until"], a["deal"]), ("2026-12-23", "2+1"))

    def test_ta_pati_kaina_ilgiau(self):
        r = {"Aldi": [{"name": "Jogurt", "price": 1.99, "from": "2026-12-21", "until": "2026-12-23"},
                      {"name": "Jogurt", "price": 1.99, "from": "2026-12-21", "until": "2026-12-28"}]}
        scrape_pl.drop_dups(r)
        self.assertEqual([(x["from"], x["until"]) for x in r["Aldi"]], [("2026-12-21", "2026-12-28")])


def prices(stores, counts, t=None):
    return {"stores": stores, "status": {s: ({"t": t[s]} if t and s in t else {}) for s in stores},
            "items": [[i, f"prekė {k}", 1.0, "l", "", "", None, 0, ""] for i, s in enumerate(stores) for k in range(counts[s])],
            "run": {"url": "https://example.invalid/run"}}


class Sveikata(unittest.TestCase):
    def run_check(self, j, hist=None, tr=None, cc="LT"):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "p.json").write_text(json.dumps(j), encoding="utf-8")
            if hist: (d / "h.json").write_text(json.dumps({"hist": hist, "keys": []}), encoding="utf-8")
            if tr is not None: (d / "tr.json").write_text(json.dumps(tr), encoding="utf-8")
            return health.check(cc, d / "p.json", hp=d / "h.json", trp=d / "tr.json")

    def test_viskas_gerai(self):
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        out = self.run_check(prices(["A", "B"], {"A": 50, "B": 40}, {"A": now, "B": now}))
        self.assertEqual(out["problems"], [])
        self.assertEqual(out["stores"]["A"]["state"], "ok")

    def test_nera_prekiu_sumazejo_pasene(self):
        old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=30)).isoformat()
        hist = {"B": [["2026-12-01", 100], ["2026-12-02", 110], ["2026-12-03", 105]]}
        out = self.run_check(prices(["A", "B", "C"], {"A": 50, "B": 10, "C": 0}, {"A": old}), hist=hist)
        st = out["stores"]
        self.assertEqual((st["A"]["state"], st["B"]["state"], st["C"]["state"]), ("warn", "warn", "bad"))
        self.assertEqual(sorted(out["keys"]), ["A:stale", "B:drop", "C:zero"])

    def test_plonesnis_leidinys_be_juostos(self):
        out = self.run_check(prices(["B"], {"B": 45}), hist={"B": [["2026-12-01", 100], ["2026-12-02", 110], ["2026-12-03", 105]]})
        self.assertEqual((out["stores"]["B"]["state"], out["keys"]), ("warn", []))

    def test_vertimas_neveikia(self):
        out = self.run_check(prices(["A"], {"A": 5}), tr={"new": 0, "failed": 30, "errors": 5, "err": "RuntimeError"}, cc="PL")
        self.assertIn("PL:tr", out["keys"])


class Duomenys(unittest.TestCase):
    def test_saugykloje_esantys_failai_tinkami(self):
        for f in ("prices.json", "prices_pl.json"):
            p = ROOT / f
            if not p.exists(): continue
            errs, bad, _ = validate_data.check(json.loads(p.read_text(encoding="utf-8")))
            self.assertEqual(errs, [], f); self.assertEqual(bad, [], f)

    def test_sugadintas_failas_atpazistamas(self):
        j = {"stores": ["A"], "cats": [{"id": "x"}], "updated": "", "items": [[5, "", "x", "l", "vakar", "", None, 9, 1]] * 10}
        errs, bad, _ = validate_data.check(j)
        self.assertTrue(errs); self.assertEqual(len(bad), 10)

    def test_pavienes_netinkamos_ismetamos(self):
        good = [0, "Pienas", 1.29, "l", "2026-12-27", "2026-12-21", 1.59, 0, ""]
        j = {"stores": ["A"], "cats": [{"id": "x"}], "updated": "", "items": [good] * 200 + [[0, None, 1, "l", "", "", None, 0, ""]], "fs": [None] * 201}
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "p.json"; p.write_text(json.dumps(j), encoding="utf-8")
            self.assertEqual(validate_data.main(["--fix", str(p)]), 0)
            k = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual((len(k["items"]), len(k["fs"])), (200, 200))


class AldiDatos(unittest.TestCase):
    def test_per_menesio_riba(self):
        import scrape_pl
        old, scrape_pl.TODAY = scrape_pl.TODAY, datetime.date(2026, 12, 28)
        self.addCleanup(setattr, scrape_pl, "TODAY", old)
        r = scrape_pl.p_aldi("Pomidory\n5,99\nkg\nPomidory", "pon--sob--28-12-2-01")
        self.assertEqual((r["from"], r["until"]), ("2026-12-28", "2027-01-02"))


class Metai(unittest.TestCase):
    def test_data_be_metu_per_naujuosius(self):
        from common import near_date
        D = datetime.date
        self.assertEqual(near_date(1, 2, D(2026, 12, 28)), D(2027, 1, 2)); self.assertEqual(near_date(12, 28, D(2027, 1, 2)), D(2026, 12, 28))
        self.assertEqual(near_date(6, 15, D(2026, 6, 1)), D(2026, 6, 15)); self.assertRaises(ValueError, near_date, 13, 1)

    def test_biedronka_pabaiga_ne_ankstesne_uz_pradzia(self):
        frm, until = biedronka._date("OD 28.12 DO 2.01", datetime.date.today().year)
        self.assertLess(frm, until); self.assertEqual((frm[5:], until[5:]), ("12-28", "01-02"))


class MaximaKorteles(unittest.TestCase):
    def card(self, **k): return scrape.parse_maxima_card({"name": "Gėrimas COCA COLA", "int": "1", "frac": "99", "all": "", **k}, 2026)

    def test_keli_vienetai_sena_kaina_uz_viena(self):
        r = self.card(all="3 vnt. už", old="3,27 €")                       # abi kainos – už 3 vnt.
        self.assertEqual((r[1], r[4]), (0.663, 1.09))
        r = self.card(all="3 vnt. už", old="1,09 €")                       # sena kaina jau už vieną
        self.assertEqual((r[1], r[4]), (0.663, 1.09))

    def test_sena_kaina_is_kito_saltinio(self):
        """Maximos svetainėje senos kainos nėra, o kitame šaltinyje ji už visus 3 vnt.: 0,66 € ir 3,27 € duotų −80 % vietoj −39 %."""
        k = ("Gėrimas COCA COLA, 3 skard.", 0.663); u = ("2027-01-04", "", None, "3 vnt. už 1,99 €")
        for old, want in ((3.27, 1.09), (1.09, 1.09), (None, None)):
            base = {k: u}; scrape.enrich(base, k, ("2027-01-04", "", old, "")); self.assertEqual(base[k][2], want, old)
        base = {("Sūris", 1.99): ("", "", None, "")}; scrape.enrich(base, ("Sūris", 1.99), ("", "", 2.99, "")); self.assertEqual(base[("Sūris", 1.99)][2], 2.99)

    def test_vienas_vienetas(self):
        self.assertEqual(self.card(old="3,27 €")[4], 3.27)


class RinkimoIsvalymas(unittest.TestCase):
    def test_vien_savybe_ir_isnasos(self):
        T = lambda n, p=5.39, st="Lidl": scrape.tidy(st, n, p, ("", "", None, ""))
        for n in ("Aksominis", "Apie 50 x 70 cm, 140 x 200 cm", "Griežinėliais, 250 g"): self.assertIsNone(T(n), n)
        self.assertEqual(T("Šoninė")[0], "Šoninė"); self.assertEqual(T("Kuprinė")[0], "Kuprinė")
        r = T("Platinum Power All in 1 6,99 40 vnt. Remiantis „SeeNext“ tyrimu LIDL 1 vnt. = 0,14 €")
        self.assertEqual((r[0], r[2][2]), ("Platinum Power All in 1, 40 vnt.", 6.99))
        self.assertEqual(T("Pienas ROKIŠKIO, 2,5 % rieb., 1 l")[0], "Pienas ROKIŠKIO, 2,5 % rieb., 1 l")

    def test_lyginama_tik_su_galiojanciomis(self):
        """Pasibaigus dideliam leidiniui nauji 5 pasiūlymai neatmetami dėl 100 jau nebegaliojančių."""
        day = lambda d: (datetime.date.today() + datetime.timedelta(days=d)).isoformat()
        fn, scrape.crawl_leaflets = scrape.crawl_leaflets, lambda *a: {(f"N{i}", 1.0): (day(5), "", None, "") for i in range(5)}
        self.addCleanup(setattr, scrape, "crawl_leaflets", fn); cfg = {"A": {"leaflets": {"enabled": True}}}
        old = lambda d: {("A", "l"): {(f"S{i}", 1.0): (day(d), "", None, "") for i in range(100)}}
        new, st = scrape.scrape_stores(None, None, cfg, None, old(-1)); self.assertEqual(len(new[("A", "l")]), 5); self.assertNotIn("warn", st["A"])
        new, st = scrape.scrape_stores(None, None, cfg, None, old(3)); self.assertEqual(len(new[("A", "l")]), 100); self.assertIn("warn", st["A"])


class SarasoParinkimas(unittest.TestCase):
    def test_ne_ta_preke(self):
        import menu_check as mc
        cat = lambda n: categories.classify(n)
        fit = lambda q, n: mc.misfit({"name": n, "tr": "", "c": cat(n), "s": "X", "price": 1, "grp": False}, mc.mkq(q))
        for q, bad, ok in (("bananai", "Šaldyti bananai pieniškame šokolade, 130 g", "Bananai, 1 kg"), ("vanduo", "Tualetinis vanduo, 100 ml", "Gazuotas vanduo, 1,5 l"), ("medus", "Dirbtinis BAJORIŠKIŲ medus, 650 g", "LIETUVOS BITININKO medus, 700 g"),
                           ("aliejus", "Ricinos aliejus, 100 ml", "Rapsų aliejus, 1 l"), ("krevetės", "Surimio krevetės sūryme", "Virtos krevetės, 300 g"), ("baterijos", "Fejerverkų baterijos", "Šarminės baterijos, 4 vnt.")):
            self.assertGreaterEqual(fit(q, bad), 20, bad); self.assertLess(fit(q, ok), 20, ok)
        self.assertLess(fit("tualetinis vanduo", "Tualetinis vanduo, 100 ml"), 20)


class HomeAssistant(unittest.TestCase):
    def test_stebimi_zodziai_patikrinami(self):
        import ha
        w = ha.clean_cfg(json.dumps({"w": ["kava", "x" * 200, 5, "<b>"] + ["z%d" % i for i in range(100)]}))["w"]
        self.assertIn("kava", w); self.assertLessEqual(len(w), 60); self.assertTrue(all(isinstance(x, str) and len(x) <= 60 for x in w))


if __name__ == "__main__":
    unittest.main()
