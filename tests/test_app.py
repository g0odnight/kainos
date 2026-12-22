"""Programėlės dūmų testas naršyklėje: įkeliama su saugykloje esančiais duomenimis (be interneto), tikrinama, kad nėra
JavaScript klaidų ir veikia pagrindiniai dalykai: paieška, prekės langas, krepšelis, skiltys, LT/PL, tema, pasisveikinimas.
Reikia: pip install playwright && python -m playwright install chromium"""
import functools, http.server, pathlib, socketserver, threading, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


@unittest.skipIf(sync_playwright is None, "nėra playwright")
class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
        cls.srv.daemon_threads = True
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/index.html"
        cls.pw = sync_playwright().start()
        cls.br = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.br.close(); cls.pw.stop(); cls.srv.shutdown(); cls.srv.server_close()

    def open(self, seen=True, **kw):
        ctx = self.br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", **kw)
        if seen: ctx.add_init_script("try{localStorage.setItem('onb3','1')}catch(e){}")
        pg = ctx.new_page(); self.errs = []
        pg.on("pageerror", lambda e: self.errs.append(str(e)))
        # be interneto: tik pačios programėlės failai (nuotraukos ir kt. – nepasiekiami, turi būti rodomos atsarginės ikonos)
        pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith("http://127.0.0.1") else r.abort())
        pg.goto(self.url)
        pg.wait_for_function("typeof DB!='undefined'&&DB&&DB.rows&&DB.rows.length>0", timeout=30000)
        self.addCleanup(ctx.close)
        return pg

    def tearDown(self):
        self.assertEqual(getattr(self, "errs", []), [], "JavaScript klaidos")

    def test_pagrindinis_kelias(self):
        pg = self.open()
        self.assertGreater(pg.evaluate("DB.rows.length"), 100)
        self.assertGreater(pg.locator("#res .si").count() + pg.locator("#res .card").count(), 0, "pradžios ekranas tuščias")
        # paieška (lietuviškai, su linksniais) ir paryškinimas
        pg.fill("#q", "pienas"); pg.wait_for_timeout(700)
        self.assertGreater(pg.evaluate("cur.length"), 0, "paieška nieko nerado")
        self.assertGreater(pg.locator("#res mark").count(), 0, "paieškos žodis neparyškintas")
        # prekės langas
        rid = pg.evaluate("cur.find(r=>!r.grp).id")
        pg.evaluate(f"detail({rid})"); pg.wait_for_timeout(500)
        self.assertTrue(pg.evaluate("$('#sheet').classList.contains('show')"))
        self.assertGreater(pg.locator("#sheetc .pz").count(), 0, "prekės lange nėra kainos")
        pg.click("#cl3"); pg.wait_for_timeout(500)
        self.assertFalse(pg.evaluate("$('#sheet').classList.contains('show')"))
        # į krepšelį
        pg.evaluate(f"addItem({rid})"); pg.wait_for_timeout(300)
        self.assertEqual(pg.evaluate("ls('cart3').length"), 1)
        for t in (2, 4, 3, 1):
            pg.evaluate(f"tab({t})"); pg.wait_for_timeout(300)
        pg.evaluate("tab(3)"); pg.wait_for_timeout(300)
        self.assertIn("Duomenys", pg.inner_text("#info"))

    def test_lenkija(self):
        pg = self.open()
        pg.click("#ccs [data-cc=PL]")
        pg.wait_for_function("DB&&DB.currency=='PLN'&&DB.rows.length>0", timeout=30000)
        pg.fill("#q", "sūris"); pg.wait_for_timeout(700)
        self.assertGreater(pg.evaluate("cur.length"), 0, "PL prekių lietuviškai nerasta")

    def test_tema(self):
        pg = self.open()
        pg.evaluate("setTheme('dark')"); pg.wait_for_timeout(400)
        self.assertEqual(pg.evaluate("document.documentElement.dataset.theme"), "dark")
        pg.reload(); pg.wait_for_function("typeof DB!='undefined'&&DB&&DB.rows&&DB.rows.length>0")
        self.assertEqual(pg.evaluate("document.documentElement.dataset.theme"), "dark")

    def test_pasisveikinimas_naujame_telefone(self):
        pg = self.open(seen=False)
        pg.wait_for_selector("#onbgo", timeout=5000)
        pg.click("#onbgo"); pg.wait_for_timeout(500)
        self.assertFalse(pg.evaluate("$('#sheet').classList.contains('show')"))


if __name__ == "__main__":
    unittest.main()
