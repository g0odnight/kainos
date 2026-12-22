"""Rinkimo pagalbinių funkcijų testai: PL žodynas ir vertimo pasirinkimas, Biedronkos OCR taisymai, dublikatai,
rinkimo sveikata ir duomenų failo patikra.   python -m unittest discover -s tests -v"""
import copy, datetime, json, os, pathlib, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper")); sys.path.insert(0, str(ROOT / "tests"))
os.environ["DRY"] = "true"      # health.py nesiunčia pranešimų
import pl_dict, pl_lt, health, validate_data

try:
    import scrape_pl          # reikia playwright paketo (importuojamas modulio pradžioje)
except ImportError:
    scrape_pl = None


class PlDict(unittest.TestCase):
    def test_santrumpos(self):
        self.assertEqual(pl_dict.expand_abbr("wędz. Półtł."), "wędzony półtłusty")

    def test_vienetai(self):
        self.assertEqual(pl_dict.units("10 szt."), "10 vnt.")
        self.assertEqual(pl_dict.units("2 opak."), "2 pak.")

    def test_zodynas(self):
        self.assertEqual(pl_dict.word("masło"), "sviestas")
        self.assertEqual(pl_dict.word("ser"), "sūris")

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
class Dublikatai(unittest.TestCase):
    def test_lieka_viena_su_data(self):
        r = {"Dino": [{"name": "Masło Extra 200 g", "price": 5.99, "from": "2026-12-21", "until": "", "deal": ""},
                      {"name": "MASŁO extra, 200 g", "price": 5.99, "from": "2026-12-21", "until": "2026-12-23", "deal": "2+1"},
                      {"name": "Masło Extra 200 g", "price": 6.49, "from": "2026-12-21", "until": "2026-12-23", "deal": ""}]}
        scrape_pl.drop_dups(r)
        self.assertEqual(len(r["Dino"]), 2)
        a = [x for x in r["Dino"] if x["price"] == 5.99][0]
        self.assertEqual((a["until"], a["deal"]), ("2026-12-23", "2+1"))

    def test_skirtingi_laikotarpiai_nesujungiami(self):
        r = {"Aldi": [{"name": "Jogurt", "price": 1.99, "from": "2026-12-21", "until": "2026-12-23"},
                      {"name": "Jogurt", "price": 1.99, "from": "2026-12-21", "until": "2026-12-28"}]}
        scrape_pl.drop_dups(r)
        self.assertEqual(len(r["Aldi"]), 2)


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


if __name__ == "__main__":
    unittest.main()
