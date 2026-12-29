"""Programėlės testai naršyklėje: įkeliama su saugykloje esančiais duomenimis (be interneto), tikrinama, kad nėra JavaScript
klaidų ir veikia tai, kuo naudojamasi kasdien: paieška, prekės langas, „Atgal“, krepšelis, pirkinių sąrašas, meniu, LT/PL,
nustatymai, atsarginė kopija, darbas be ryšio, nauja versija ir pranešimai.
Reikia: pip install playwright && python -m playwright install chromium"""
import datetime, functools, http.server, json, pathlib, socketserver, sys, threading, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
import menu_check  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
READY = "typeof DB!='undefined'&&DB&&DB.rows&&DB.rows.length>0"


class Srv(http.server.SimpleHTTPRequestHandler):
    """Failai kaip GitHub Pages: programėlė – aplanke /kainos/, puslapis turi ETag (pagal jį sw.js atpažįsta naują versiją)."""
    extra = ""
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split("?")[0]
        if p in ("/kainos/", "/kainos/index.html"):
            b = (ROOT / "index.html").read_bytes() + Srv.extra.encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("ETag", f'"{hash(b)}"')
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        self.path = self.path.replace("/kainos/", "/", 1); super().do_GET()


@unittest.skipIf(sync_playwright is None, "nėra playwright")
class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Srv, directory=str(ROOT)))
        cls.srv.daemon_threads = True
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://localhost:{cls.srv.server_address[1]}/kainos/"
        cls.pw = sync_playwright().start()
        cls.br = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.br.close(); cls.pw.stop(); cls.srv.shutdown(); cls.srv.server_close()

    def ctx(self, seen=True, sw="block", ls=None, **kw):
        c = self.br.new_context(viewport={"width": 390, "height": 844}, service_workers=sw, locale="lt-LT", timezone_id="Europe/Vilnius", **kw)
        d = {"onb3": 1} if seen else {}
        d.update(ls or {})
        c.add_init_script("try{if(!localStorage.getItem('__i')){localStorage.setItem('__i','1');const d=" + json.dumps(d) + ";for(const k in d)localStorage.setItem(k,JSON.stringify(d[k]))}}catch(e){}")
        # be interneto: tik pačios programėlės failai (nuotraukos ir kt. – nepasiekiami, turi būti rodomos atsarginės ikonos)
        c.route(lambda u: not u.startswith("http://localhost"), lambda r: r.abort())
        self.addCleanup(c.close)
        return c

    def open(self, url="", ctx=None, **kw):
        pg = (ctx or self.ctx(**kw)).new_page(); self.errs = getattr(self, "errs", [])
        pg.on("pageerror", lambda e: self.errs.append(str(e)))
        pg.goto(self.url + url); pg.wait_for_function(READY, timeout=30000)
        return pg

    def tearDown(self):
        self.assertEqual(getattr(self, "errs", []), [], "JavaScript klaidos")

    def sheet(self, pg): return pg.evaluate("$('#sheet').classList.contains('show')")

    # ---------- paieška ir prekė ----------
    def test_pagrindinis_kelias(self):
        pg = self.open()
        self.assertGreater(pg.evaluate("DB.rows.length"), 100)
        self.assertGreater(pg.locator("#res .si").count() + pg.locator("#res .card").count(), 0, "pradžios ekranas tuščias")
        # paieška (lietuviškai, su linksniais) ir paryškinimas
        pg.fill("#q", "pienas"); pg.wait_for_timeout(700)
        self.assertGreater(pg.evaluate("cur.length"), 0, "paieška nieko nerado")
        self.assertGreater(pg.locator("#res mark").count(), 0, "paieškos žodis neparyškintas")
        # prekės langas ir kiekio mygtukai jame
        rid = pg.evaluate("cur.find(r=>!r.grp&&live(r)).id")
        pg.evaluate(f"detail({rid})"); pg.wait_for_timeout(400)
        self.assertTrue(self.sheet(pg))
        self.assertGreater(pg.locator("#sheetc .pz").count(), 0, "prekės lange nėra kainos")
        pg.click("#sheetc .sticky-b .btn:not(.wt)"); pg.wait_for_timeout(300)
        self.assertEqual(pg.evaluate("ls('cart3').length"), 1)
        pg.evaluate("closeSheet()"); pg.wait_for_timeout(400)
        self.assertFalse(self.sheet(pg))
        for t in (2, 4, 3, 1):
            pg.evaluate(f"tab({t})"); pg.wait_for_timeout(200)
        pg.evaluate("tab(3)"); self.assertIn("Kainų duomenys", pg.inner_text("#info"))

    def put(self, pg, N):
        """Duomenys pakeičiami savais: [(pavadinimas, kaina, kategorija)] vienoje parduotuvėje."""
        pg.evaluate("""N=>{const C=[...new Set(N.map(x=>x[2]))];sel=new Set(['A']);NOCARD=new Set();HID=new Set();DB={...DB,stores:['A'],cats:C.map(id=>({id,name:id,icon:''})),_voc:null,_nm:null,_df:null};DBV++;
          DB.rows=mkRows({stores:['A'],cats:DB.cats,items:N.map(x=>[0,x[0],x[1],'l','','',null,C.indexOf(x[2]),''])})}""", N)

    def top(self, pg, q): return pg.evaluate("q=>{$('#q').value=Q=q;drawList();return cur.map(r=>r.name.split(',')[0])}", q)

    def test_kaina_su_kortele_ir_be_jos(self):
        """„Kaufland“ prekė su kortele ir be jos – viena eilutė; kas kortelės neturi, mato įprastą kainą."""
        pg = self.open()
        rows = pg.evaluate("""()=>{CC="PL";const I=(n,p,o,d,t="")=>[0,n,p,"l",t,"",o,0,d];
          const R=mkRows({stores:["Kaufland"],cats:[{id:"kita"}],items:[I("Puodai",349,null,"su Kaufland Card"),I("Puodai",499,null,""),I("Sūris",5,9,"su Kaufland Card"),I("Sūris",8,null,""),
            I("Kava",20,null,"su Kaufland Card","2099-01-01"),I("Kava",25,null,"","2099-02-02"),I("Arbata",3,null,"")]});
          const see=()=>R.filter(r=>!needCard(r)).map(r=>[r.name,r.price,r.old,r.off]);
          NOCARD=new Set();const on=see();NOCARD=new Set(["kaufland"]);const off=see();NOCARD=new Set(["polo"]);return {on,off,other:see(),reg:R[0].reg}}""")
        on = [["Puodai", 349, 499, 30], ["Sūris", 5, 9, 44], ["Kava", 20, None, 0], ["Kava", 25, None, 0], ["Arbata", 3, None, 0]]
        self.assertEqual(rows["on"], on)
        self.assertEqual(rows["other"], on, "kitos kortelės nustatymas neturi keisti „Kaufland“ kainų")
        self.assertEqual([r[:2] for r in rows["off"]], [["Puodai", 499], ["Sūris", 8], ["Kava", 25], ["Arbata", 3]])
        self.assertEqual(rows["reg"], 499)

    def test_paieskos_tvarka(self):
        """Pirmiausia – tikrai ta prekė, pigiausia už kg (kaip pirkinių sąraše); kitos, kur žodis tik paminėtas, – po „Kiti atitikmenys“."""
        N = [("Malta kava JACOBS, 100 g", 2.4, "kava"), ("EKSTRA kiaulienos faršas, 1 kg", 3.99, "mesa"), ("Šviežia smulkinta jautiena, 400 g", 3.5, "mesa"),
             ("Cinamoninis cukrus DR. OETKER, 20 g", .23, "bakaleja"), ("Cukrus NS, 1 kg", .69, "bakaleja"), ("Vanilinis cukrus, 16 g", .22, "bakaleja"),
             ("Bulvės sveriamos, 1 kg", .99, "vaisiai"), ("Fasuotos bulvės, 2 kg", 2.19, "vaisiai"), ("Bulvių krakmolas, 500 g", .8, "bakaleja"),
             ("Šokoladas VELICHE, 10 kg", 12.94, "saldumynai")] + [(f"Šokoladas {b}, 100 g", 1 + i / 10, "saldumynai") for i, b in enumerate(("MILKA", "RITTER", "KARŪNA", "MIO", "MANGO"))]
        pg = self.open()
        self.put(pg, N); top = lambda q: self.top(pg, q)
        self.assertEqual(top("faršas"), ["EKSTRA kiaulienos faršas", "Šviežia smulkinta jautiena", "Malta kava JACOBS"])
        pg.wait_for_function("/Kiti atitikmenys/.test($('#res').innerText)&&/Pigiausia už kg/.test($('#res').innerText)", timeout=10000)   # content-visibility: eilutės nupiešiamos ne iškart
        self.assertEqual(top("cukrus"), ["Cukrus NS", "Cinamoninis cukrus DR. OETKER", "Vanilinis cukrus"])
        self.assertEqual(top("bulvės"), ["Bulvės sveriamos", "Fasuotos bulvės", "Bulvių krakmolas"])
        self.assertEqual(top("šokoladas")[-1], "Šokoladas VELICHE")   # „10 kg“ – klaidingas kiekis šaltinyje
        self.assertEqual(len(top("bul")), 3)                          # nebaigtas rašyti žodis
        # pagrindinis žodis: parduotuvės vardas ir patikslinimai po jo nesiskaito (taip pat ir menu_check.py)
        Q = {"pienas rimi": 0, "rimi pienas": 1, "sultys apelsinų lidl": 0, "duona juoda ruginė": 0, "vištienos krūtinė": 1, "kremas veidui": 0, "ėdalas katėms": 1, "raudonos saldžios paprikos": 2, "rimi": 0}
        self.assertEqual(pg.evaluate("Q=>Q.map(q=>mkQ(q).h)", list(Q)), list(Q.values())); self.assertEqual([menu_check.mkq(q)["h"] for q in Q], list(Q.values()))

    def test_sutrumpinimai_ir_ritiniai(self):
        """„Kačių ėd.“, „Pom. padažas“, „Tual. pop.“ randami pagal visą žodį; „40 rit.“ lyginama su „16 vnt“; drėgnas popierius – atskirai (ir menu_check.py)."""
        N = [("Kačių ėd. BRIT CARE, 75 g", .9, "gyvunai"), ("Pom. padažas KĖDAINIŲ, 500g", 1.2, "bakaleja"), ("Dantų šep. COLGATE, 1 vnt", 2, "kosmetika"), ("Lyd. sūris VILVI, 140 g", 1.4, "pienas"),
             ("Dušo želė NIVEA, 500 ml", 4, "kosmetika"), ("Dušo gelis OLD SPICE, 500 ml", 5, "kosmetika"), ("Energ. gėrimas CULT, 0,5 l", .9, "gerimai"), ("Energinis gėrimas MONSTER, 0,5 l", 1.5, "gerimai")]
        P = [("Tualetinis popierius RIMI, 40 rit., 3 sl.", 6, .15), ("Tualetinis popierius BLOSSOM, 1 rit. (24 vnt.)", 4.8, .2), ("Tual. pop. GRITE, 8rit.,3sl.", 2.4, .3), ("Tualetinis popierius ZEWA, 16 vnt", 5.6, .35), ("Drėgnas tualetinis popierius, 48 vnt.", 1, None)]
        pg = self.open(); self.put(pg, N + [(n, p, "buitine") for n, p, _ in P])
        for q, w in {"ėdalas katėms": 1, "pomidorų padažas": 1, "dantų šepetėlis": 1, "lydytas sūris": 1, "dušo želė": 2, "dušo gelis": 2, "energetinis gėrimas": 2}.items(): self.assertEqual(len(self.top(pg, q)), w, q)
        self.assertEqual(self.top(pg, "tualetinis popierius"), [n.split(",")[0] for n, _, _ in P])
        self.assertEqual(pg.evaluate("N=>N.map(n=>{const r=DB.rows.find(r=>r.name==n);return r.u?[r.u.l,Math.round(r.u.v*1000)/1000]:null})", [n for n, _, _ in P]), [["rit.", u] if u else None for _, _, u in P])
        self.assertEqual([u and (round(u[0], 3), u[1]) for u in (menu_check.unit2(n, p) for n, p, _ in P)], [(u, "rit.") if u else None for _, _, u in P])
        # kategorijų lapas ieškant: tik tos, kuriose yra radinių, o mygtuke – kiek jų bus
        pg.evaluate("q=>{$('#q').value=Q=q;drawList();catSheet()}", "gėrimas"); pg.wait_for_selector("#ap")
        self.assertEqual(pg.eval_on_selector_all("#sheetc [data-c]", "e=>e.map(x=>x.dataset.c)"), ["", "gerimai"]); self.assertEqual(pg.inner_text("#ap"), "Rodyti 2")

    def test_sveriamos_prekes_kaina_uz_kg(self):
        """„8,5kg luz“, „max. 2kg“, „~2,5 kg“ – dėžės ar gabalo svoris, kaina yra už 1 kg (ir menu_check.py)."""
        L = [("Cukierki Zozole Cola 8,5kg luz", 11.9, "saldumynai", "A", 11.9), ("Ser Królewski max. 5kg", 32.9, "pienas", "A", 32.9), ("Mocarelos sūris HOCHLAND, ~2,5 kg", 6.2, "pienas", "Promo", 6.2),
             ("Avienos kumpis, Apie 1,8-2,5 kg", 16.99, "mesa", "Lidl", 16.99), ("IŠKYLOS užkandžių rinkinys, ~1,2 kg", 12, "uzkandziai", "Grūstė", 10), ("Sultys GRANINI,75 l", 1.5, "gerimai", "A", 2),
             ("Jūrgaidžio filė, 100–150 g, 1 kg", 7.99, "saldyta", "Promo", 7.99), ("Rowerek max 25 kg", 199, "vaikai", "A", None), ("Miltai, 2 kg", 1.5, "bakaleja", "A", .75), ("Napój Pepsi Max 330ml", 3.3, "gerimai", "A", 10),
             ("Grikiai WELL DONE, 1 dėž. (8 pak. × 100 g)", 2.4, "bakaleja", "A", 3), ("Arbata LADY GREY, 25 vnt. x 2 g", 5, "kava", "A", 100), ("Cukrus, pakeliais, 50 vnt. po 5 g", 1.5, "bakaleja", "A", 6),
             ("Krevetės RIMI, ASC,31/40,400g", 6, "saldyta", "A", 15), ("Planšetė BO LCD 8021ML", 8.75, "vaikai", "A", None)]
        D = [("Sausainiai GAIDELIS, 2 pak. × 160 g", .48, "saldumynai", "A", 3, "2 vnt. už 0,96 €"), ("Sušių ryžiai, 1 dėž. (4 pak. × 100 g)", 1, "bakaleja", "A", 2.5, "2 vnt. už 2,00 €"),
             ("Spurgytė, 5 vnt. x 20 g", 1, "konditerija", "A", 10, "kaina už 5 vnt.")]
        L = [x + ("",) for x in L] + D
        pg = self.open()
        got = pg.evaluate("""L=>{const C=[...new Set(L.map(x=>x[2]))],S=[...new Set(L.map(x=>x[3]))];return mkRows({stores:S,cats:C.map(id=>({id})),items:L.map(x=>[S.indexOf(x[3]),x[0],x[1],'l','','',null,C.indexOf(x[2]),x[5]])}).map(r=>r.u&&Math.round(r.u.v*100)/100)}""", L)
        self.assertEqual(got, [x[4] for x in L])
        for n, p, c, st, v, d in L:
            if v is not None: self.assertAlmostEqual(menu_check.unit(n, p, st, c, d), v, 2, n)

    def test_rasybos_klaida(self):
        pg = self.open()
        pg.fill("#q", "jogrutas"); pg.wait_for_timeout(900)
        self.assertIn("jogurt", pg.inner_text("#res").lower(), "nepasiūlyta „jogurtas“")

    def test_atgal(self):
        """„Atgal“ uždaro langą, paiešką ir skiltį, o ne visą programėlę."""
        pg = self.open()
        pg.fill("#q", "pienas"); pg.wait_for_timeout(500)
        pg.evaluate("detail(cur[0].id)"); pg.wait_for_timeout(300)
        pg.go_back(); pg.wait_for_timeout(300)
        self.assertFalse(self.sheet(pg)); self.assertEqual(pg.evaluate("Q"), "pienas")
        pg.go_back(); pg.wait_for_timeout(300)
        self.assertEqual(pg.evaluate("Q"), ""); self.assertEqual(pg.evaluate("TAB"), 1)
        pg.evaluate("tab(2)"); pg.wait_for_timeout(200); pg.go_back(); pg.wait_for_timeout(300)
        self.assertEqual(pg.evaluate("TAB"), 1)
        self.assertTrue(pg.url.startswith(self.url), "programėlė užsidarė")

    def test_kiti_langai(self):
        pg = self.open()
        for f in ("storeSheet()", "catSheet()", "sortSheet()", "rfSheet()"):
            pg.evaluate(f); pg.wait_for_timeout(200); self.assertTrue(self.sheet(pg), f); pg.evaluate("closeSheet(true)"); pg.wait_for_timeout(150)
        # sugrupuotas rodymas plytelėmis ir rūšiavimai
        pg.click("#vw"); pg.wait_for_timeout(300); self.assertGreater(pg.locator("#res .tile").count(), 10)
        for s in ("price", "unit", "off", "prot", "az", "rec"):
            pg.evaluate(f"ls('sort3','{s}');drawList()"); self.assertGreater(pg.evaluate("cur.length"), 0)

    def test_kaina_uz_kieki(self):
        pg = self.open()
        u = lambda n, p: pg.evaluate("([n,p])=>{const u=unit(n,p);return u&&[u.l,+u.v.toFixed(2)]}", [n, p])
        self.assertEqual(u("Pienas 2,5 %, 900 ml", 0.9), ["l", 1.0]); self.assertEqual(u("Mandarinai, 1 kl., kg", 1.5), ["kg", 1.5])
        self.assertEqual(u("Kiaušiniai L, 10 vnt.", 2.5), ["vnt.", 0.25]); self.assertEqual(u("Mandarynki, nawagę", 6), ["kg", 6])
        ok = lambda n, c: pg.evaluate("([n,c])=>{const u=unit(n,1);return uOk(u,c,norm(n),1)}", [n, c])
        self.assertFalse(ok("Sąsiuvinis VARNA, linijomis, 12 l.", "kita")); self.assertFalse(ok("Puodas su dangčiu, 4 l", "namai")); self.assertTrue(ok("Indų ploviklis, 900 ml", "buitine"))

    # ---------- krepšelis ----------
    def test_krepselio_kainos(self):
        """Pasikeitusi kaina krepšelyje atnaujinama ir pažymima, pasibaigusi akcija – pranešama."""
        pg = self.open()
        pg.evaluate("""()=>{const a=DB.rows.filter(r=>!r.grp&&r.price>1&&live(r)&&r.until>today&&DB.rows.filter(x=>x.s==r.s&&x.name==r.name).length==1).slice(0,2);
          a.forEach(r=>addItem(r.id,null,true));window.A=a.map(r=>r.name);const it=DB.items.find(i=>i[1]==a[0].name);window.P=it[2];it[2]=+(it[2]/2).toFixed(2);
          DB.items=DB.items.filter(i=>i[1]!=a[1].name);cart[1].until='2020-01-01';init(DB,false);tab(2)}""")
        pg.wait_for_timeout(300)
        self.assertTrue(pg.evaluate("cart[0].price<P&&cart[0].pp==P"), "kaina krepšelyje neatnaujinta")
        self.assertIn("buvo", pg.inner_text("#cart")); self.assertIn("baigėsi", pg.inner_text("#cart"))
        pg.click("[data-cx]"); pg.wait_for_timeout(200); self.assertEqual(pg.evaluate("cart.length"), 1)
        pg.click("#toast .tact"); pg.wait_for_timeout(200); self.assertEqual(pg.evaluate("cart.length"), 2, "atšaukimas neveikia")
        # kiekis, varnelė, išvalymas su atšaukimu
        pg.click("[data-p]"); pg.click("[data-ck]"); pg.wait_for_timeout(200)
        self.assertEqual(pg.evaluate("cart.filter(c=>c.done).length"), 1); self.assertEqual(pg.evaluate("Math.max(...cart.map(c=>c.n))"), 2)
        pg.click("#clr"); pg.wait_for_timeout(200); self.assertEqual(pg.evaluate("cart.length"), 0)
        pg.click("#toast .tact"); pg.wait_for_timeout(200); self.assertEqual(pg.evaluate("cart.length"), 2)

    def test_kita_diena(self):
        """Programėlė palikta atidaryta per naktį: pasibaigę pasiūlymai dingsta patys."""
        c = self.ctx(); pg = c.new_page(); self.errs = []; pg.on("pageerror", lambda e: self.errs.append(str(e)))
        pg.clock.install(); pg.goto(self.url); pg.clock.run_for(3000); pg.wait_for_function(READY, timeout=30000)
        d0 = pg.evaluate("today")
        pg.evaluate("()=>{const i=DB.items.find(x=>x[4]>today&&x[2]);i[4]=today;window.N=i[1]+'|'+i[2];window.IT=i;init(DB,false)}")
        pg.clock.fast_forward("24:00:00"); pg.clock.run_for(65000)
        self.assertEqual(pg.evaluate("today"), (datetime.date.fromisoformat(d0) + datetime.timedelta(days=1)).isoformat())
        self.assertEqual(pg.evaluate("DB.rows.filter(r=>r.until&&r.until<today).length"), 0)

    # ---------- pirkinių sąrašas ----------
    def test_pirkiniu_sarasas(self):
        pg = self.open(ls={"cseg3": "list"})
        pg.evaluate("tab(2)"); pg.fill("#shq", "2 pienas, sviestas, duona"); pg.press("#shq", "Enter"); pg.wait_for_timeout(500)
        self.assertEqual(pg.evaluate("shop.map(x=>x.n+x.q)"), ["2pienas", "1sviestas", "1duona"])
        self.assertGreater(pg.locator(".pln").count(), 0, "nėra „Kur pirkti“"); self.assertGreater(pg.locator("[data-alt]").count(), 0)
        # parinktos tik galiojančios ir tau prieinamos kainos
        self.assertTrue(pg.evaluate("shop.every(x=>{const m=sMatch(x);return !m||Object.values(m.by).every(r=>live(r)&&!needCard(r)&&!r.grp)})"))
        for b in pg.locator(".pln").all(): b.click(); pg.wait_for_timeout(150)
        # kita prekė vietoj parinktos
        pg.locator("[data-alt]").first.click(); pg.wait_for_timeout(300); self.assertTrue(self.sheet(pg))
        pg.locator("[data-ap]").nth(1).click(); pg.wait_for_timeout(400)
        self.assertEqual(pg.evaluate("shop.filter(x=>x.pk).length"), 1)
        pg.click("[data-shall]"); pg.wait_for_timeout(300)
        self.assertGreaterEqual(pg.evaluate("cart.length"), 1); self.assertEqual(pg.evaluate("CSEG"), "items")

    def test_kas_parenkama_i_sarasa(self):
        """Pirkinių sąrašas turi parinkti pačią prekę, o ne kitą, kurioje žodis tik paminėtas („Arbata su citrina“)."""
        N = [("Žalioji arbata TWININGS su citrina, 20 vnt, 32 g", 1.99, "kava"), ("Citrinos MAYER, 1 kg", 1.29, "vaisiai"), ("Citrinų rūgštis RIMI, 30g", .63, "bakaleja"),
             ("Šunų ėdalas su vištiena NUTRIBALANCE, 1240 g", 1.79, "gyvunai"), ("Viščiukų broilerių blauzdelės, 500 g", 1.29, "mesa"),
             ("Malta kava LAVAZZA, 250 g", 4.89, "kava"), ("IKI kalakutienos faršas, 500 g", 2.79, "mesa"), ("Kavos pupelės PELLINI, 500 g", 10.99, "kava"), ("Juodosios pupelės RIMI, 400 g", .79, "konservai"),
             ("Kačių kraikas TOFU BELOCAT, 6 l", 3.39, "gyvunai"), ("Mocarelos sūris FORMAGIA 125g", .99, "pienas"), ("Pica FRYTASTIC su jaut., mocar., piev., 210 g", 1.59, "saldyta"),
             ("Glaistytas varškės sūrelis MAGIJA, 40 g", .43, "pienas"), ("Varškė ŽEMAITIJOS, 180 g", 1.09, "pienas"), ("Ant kraiko laikomų vištų kiaušiniai, 10 vnt.", 1.69, "pienas"),
             ("Apelsinų sultys CIDO, 1 l", 1.79, "gerimai"), ("Maitinamasis veido kremas MARGARITA, 75 ml", 3.79, "kosmetika"), ("Konservuotas ėdalas katėms BRIT, 100 g", .69, "gyvunai"),
             ("Gaz. gaiv. gėrim. RASA, drak. vais., sk. 2 l", 1.19, "gerimai"), ("Žemės riešutų kremas ALVO, 500 g", 2.58, "uzkandziai"), ("Gaivusis gėrimas COCA COLA, 1,5 l", 1.79, "gerimai")]
        R = [{"s": "A", "name": n, "price": p, "c": c, "n": menu_check.norm(n + " A"), "u": menu_check.unit(n, p, "A", c), "uf": (menu_check.unit2(n, p, "A", c) or (0, ""))[1]} for n, p, c in N]
        pg = self.open()
        pg.evaluate("""N=>{const C=[...new Set(N.map(x=>x[2]))];window.TR=mkRows({stores:['A'],cats:C.map(id=>({id})),items:N.map(x=>[0,x[0],x[1],'l','','',null,C.indexOf(x[2]),''])})}""", N)
        pick = lambda q: pg.evaluate("q=>{const m=shopMatch(q,TR,new Set(['A']));return !m?'':m.near?'panašu: '+m.near.name:m.by.A.name}", q)
        for q, r in {"citrina": "Citrinos", "citrinos": "Citrinos", "vištiena": "Viščiukų", "faršas": "IKI kalakutienos", "pupelės": "Juodosios", "tofu": "", "mocarela": "Mocarelos", "varškė": "Varškė",
                     "sūreliai": "Glaistytas", "kiaušiniai": "Ant kraiko", "drakono vaisius": "panašu: Gaz.", "žemės riešutų sviestas": "Žemės riešutų kremas", "kola": "Gaivusis", "kava": "Malta kava",
                     "sultys apelsinų": "Apelsinų sultys", "kava malta": "Malta kava", "kremas veidui": "Maitinamasis", "kačių maistas": "Konservuotas ėdalas"}.items():
            got = pick(q)
            self.assertTrue(got.startswith(r) and (r or not got), f"{q}: {got}")
            # menu_check.py turi parinkti tą patį
            m = menu_check.shop_match(q, R)
            self.assertEqual(m[0]["A"]["name"] if m else "", "" if got.startswith("panašu") else got, f"menu_check: {q}")

    def test_stebimos_prekes(self):
        """Stebima „sviestas“ – ne „Sausainiai su sviestu“; žvaigždute pažymėta prekė atpažįstama ir kitą kartą; įvardžiuotinės formos."""
        N = [("PILOS Sviestas, 82 %, 180 g", .55, "pienas"), ("Sausainiai su sviestu, 200 g", 1.2, "saldumynai"), ("Raudonasis sausas vynas SOLIERA, 0,75 l", 4.95, "alkoholis"),
             ("Gaz. gėrimas COCA-COLA ZERO, 1,5 l", 1.39, "gerimai"), ("Nealk.b.pus.saus.FREIXENET LEGERO, 0,75l", 6.99, "gerimai")]
        pg = self.open()
        got = pg.evaluate("""N=>{const C=[...new Set(N.map(x=>x[2]))],R=mkRows({stores:['A'],cats:C.map(id=>({id})),items:N.map(x=>[0,x[0],x[1],'l','','',null,C.indexOf(x[2]),''])});
          const w=(...L)=>{watch=L;wre=null;return R.filter(isWatched).map(r=>r.name.slice(0,12))};
          return[w('sviestas'),w('raudonas vynas'),w('coca cola'),R.every(r=>w(wPhrase(r)).includes(r.name.slice(0,12)))]}""", N)
        self.assertEqual(got, [["PILOS Sviest"], ["Raudonasis s"], ["Gaz. gėrimas"], True])

    # ---------- meniu ----------
    def test_receptai(self):
        """Receptų knyga: be draudžiamų produktų, perkami ingredientai turi kiekį ir svorį, receptų užtenka visai savaitei."""
        R = json.loads((ROOT / "recipes.json").read_text(encoding="utf-8")); app = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertEqual(len({r["id"] for r in R}), len(R))
        for t, n in {"p": 10, "t": 10, "v": 20, "u": 8}.items(): self.assertGreaterEqual(sum(t in r["t"] for r in R), n, t)
        for r in R:
            self.assertIsNone(menu_check.NO.search(" ".join([r["n"], r["x"], *r["i"], *r["h"]]).replace("kalakutienos kumpis", "")), r["id"])
            self.assertTrue(100 < r["kc"] < 800 and 0 < 4 * r["p"] < r["kc"] and r["m"] > 0 and r["s"] > 0 and r["h"], r["id"])
            self.assertIn(f'"{r["e"]}":"<', app, f"{r['id']}: nėra ikonos")
            for x in r["i"]:
                if x[0] != "~": self.assertRegex(x, r"^[^|]+\|[\d,]+ (g|ml|(vnt\.|sk\.|v\. š\.|skilt\.|riek\.)\|\d+)$", r["id"])

    def test_meniu(self):
        """Planas iš akcijų: 7 dienos po 4 valgymus, vakarienės likutis – kitos dienos pietūs, pirkinių sąrašas visada atitinka planą."""
        pg = self.open(); pg.evaluate("tab(4)"); pg.wait_for_function("RB&&MRDY==smKey()", timeout=60000); pg.click("[data-mnew]")
        D = pg.evaluate("Object.keys(MPL.d).sort().map(d=>mMeals(d).map((_,i)=>{const m=mealAt(d,i);return{r:m.r.id,kc:m.r.kc,left:!!m.left,s:m.s}}))")
        self.assertEqual([len(d) for d in D], [4] * 7); self.assertEqual(pg.locator(".wk button").count(), 7)
        for d in D: self.assertTrue(1500 < sum(m["kc"] for m in d) < 2500, d)
        for a, b in zip(D, D[1:]): self.assertEqual((a[2]["s"], b[1]["r"] == a[2]["r"]), (4, True) if b[1]["left"] else (2, False))
        same = lambda w: self.assertTrue(pg.evaluate("()=>{const f=L=>JSON.stringify(L.map(x=>[x.q,Math.round(x.g)]).sort());return shop.length>0&&f(shop)==f(menuBuy())}"), w)
        same("sudarius"); self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390, "meniu netelpa į plotį")
        # kitas receptas, „Nevalgysim“ ir atgal
        old = pg.evaluate("mealAt(mDay,2).r.id"); swap = lambda sel: (pg.locator("[data-msw]").nth(2).click(), pg.locator(sel).click(), pg.wait_for_timeout(350))
        swap(f"#sheetc [data-mp={'guliasas' if old != 'guliasas' else 'plovas'}]"); self.assertNotEqual(pg.evaluate("mealAt(mDay,2).r.id"), old); same("pakeitus")
        swap("#sheetc [data-mp=skip]"); self.assertIsNone(pg.evaluate("mealAt(mDay,2).r")); same("praleidus"); swap("#sheetc [data-mp=skip]"); same("grąžinus")
        # bėgant dienoms praėjusių dienų produktai iš sąrašo dingsta, tavo įrašyti lieka; pasibaigęs planas
        back = lambda n: (pg.evaluate("n=>{MPL.d=Object.fromEntries(Object.entries(MPL.d).map(([d,m])=>[dAdd(d,-n),m]));ls('mpl3',MPL)}", n), pg.reload(), pg.wait_for_function("typeof RB!='undefined'&&RB"))
        n = pg.evaluate("shop.length"); back(4); same("po 4 dienų"); self.assertLess(pg.evaluate("shop.length"), n)
        pg.evaluate("shopAdd([{q:'kava',n:1}]);saveShop()"); back(30); self.assertEqual(pg.evaluate("shop.map(x=>x.q)"), ["kava"])
        pg.evaluate("tab(4)"); self.assertIn("Planas pasibaigė", pg.inner_text("#menuv")); self.assertEqual(pg.locator("[data-mnew]").count(), 1)

    def test_receptas(self):
        """Recepto langas: porcijos perskaičiuoja kiekius, laikmatis skaičiuoja atgal ir praneša, produktai – į pirkinių sąrašą."""
        pg = self.open(); pg.wait_for_function("RB"); pg.evaluate("tab(4);MSEG='book';drawMenu()"); pg.fill("#rq", "vištienos fajitos"); pg.click("#rl [data-mr=fajitos]"); pg.wait_for_timeout(300)
        q = pg.locator("#sheetc .qa"); self.assertEqual(q.first.inner_text(), "600 g"); pg.click("[data-ps='1']"); self.assertEqual(q.first.inner_text(), "750 g"); pg.click("[data-ps='-1']")
        pg.locator("#sheetc .ckr").first.click(); self.assertEqual(pg.locator("#sheetc .ckr").first.get_attribute("aria-checked"), "true")
        t = pg.locator("#sheetc .tmb").first; self.assertEqual(t.inner_text(), "6 min."); t.click(); self.assertRegex(t.inner_text(), r"^(6:00|5:5\d)$")
        pg.evaluate("Object.values(TMR)[0].e=Date.now()"); pg.wait_for_function("/Laikas/.test($('#toast').textContent)&&!tmI", timeout=3000); self.assertEqual(t.inner_text(), "6 min.")
        pg.click("#rok"); self.assertEqual(pg.evaluate("shop.find(x=>x.q=='vištienos filė').g"), 600)

    def test_kiek_pirkti(self):
        """Pagal recepto kiekį: 1,2 kg filė – 1,2 kg sveriamos arba 3 pakuotės po 500 g; 6 kiaušiniai – viena dėžutė; surašyta ranka – kaip surašyta."""
        pg = self.open()
        self.assertEqual(pg.evaluate("""()=>{const R=mkRows({stores:['A'],cats:[{id:'mesa'},{id:'pienas'}],items:[['Broilerių filė, 1 kg',5,0],['Broilerių filė, 500 g',3,0],['Vištų kiaušiniai, 10 vnt.',2,1]].map(x=>[0,x[0],x[1],'l','','',null,x[2],''])}),m={packs:(r,n)=>n};
          return[pkN(m,R[0],{g:1200}),pkN(m,R[1],{g:1200}),pkN(m,R[2],{g:330,c:6}),pkN(m,R[2],{n:3})]}"""), [1.2, 3, 1, 3])

    # ---------- Lenkija, tema, nustatymai ----------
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
        pg.reload(); pg.wait_for_function(READY)
        self.assertEqual(pg.evaluate("document.documentElement.dataset.theme"), "dark")

    def test_pasisveikinimas_naujame_telefone(self):
        pg = self.open(seen=False)
        pg.wait_for_selector("#onbgo", timeout=5000)
        pg.click("#onbgo"); pg.wait_for_timeout(500)
        self.assertFalse(self.sheet(pg))

    def test_atsargine_kopija(self):
        pg = self.open(ls={"watch3": ["lavazza"], "ghtok": "github_pat_slaptas"})
        pg.evaluate("addItem(DB.rows.find(r=>!r.grp&&r.price).id,null,true);tab(3)")
        with pg.expect_download() as d: pg.click("[data-bk=save]")
        f = d.value.path(); t = pathlib.Path(f).read_text(encoding="utf-8")
        self.assertNotIn("slaptas", t, "GitHub raktas pateko į kopiją"); self.assertIn("lavazza", t)
        pg2 = self.open(); pg2.evaluate("tab(3)")
        with pg2.expect_file_chooser() as c: pg2.click("[data-bk=load]")
        c.value.set_files({"name": "k.json", "mimeType": "application/json", "buffer": t.encode()}); pg2.wait_for_selector("#bky")
        pg2.click("#bky"); pg2.wait_for_timeout(300); pg2.wait_for_function(READY, timeout=30000)
        self.assertEqual(pg2.evaluate("[watch,cart.length]"), [["lavazza"], 1])

    # ---------- service worker: darbas be ryšio, nauja versija, pranešimai ----------
    def sw_page(self):
        c = self.ctx(sw="allow", ls={"watch3": ["pienas"]}); pg = self.open(ctx=c)
        pg.wait_for_function("navigator.serviceWorker.controller", timeout=20000)
        pg.wait_for_function("caches.match('prices.json').then(m=>!!m)", timeout=20000); pg.wait_for_function("caches.match('recipes.json').then(m=>!!m)", timeout=20000)
        return c, pg

    def test_be_rysio_ir_nauja_versija(self):
        c, pg = self.sw_page(); n = pg.evaluate("DB.rows.length")
        c.set_offline(True); pg.reload(); pg.wait_for_function(READY, timeout=20000)
        self.assertEqual(pg.evaluate("[demo,DB.rows.length]"), [False, n], "be ryšio nerodomos paskutinės kainos"); c.set_offline(False)
        try:
            Srv.extra = "<!-- nauja versija -->"; pg.goto(self.url); pg.wait_for_function("NEWV", timeout=20000)
            pg.wait_for_function("$('#toast').classList.contains('act')&&/versija/.test($('#toast').textContent)", timeout=15000)
        finally: Srv.extra = ""

    def test_mazas_telefonas_telpa(self):
        """320 px pločio telefone niekas nelenda už ekrano krašto."""
        pg = self.open(); pg.set_viewport_size({"width": 320, "height": 640})
        for t in (1, 2, 4, 3):
            pg.evaluate("t=>tab(t)", t); pg.wait_for_timeout(200)
            self.assertLessEqual(pg.evaluate("Math.max(document.documentElement.scrollWidth,$('#rf').getBoundingClientRect().right,$('nav>div').getBoundingClientRect().right)"), 320, t)

    def test_pranesimu_kodas_savarankiskas(self):
        """sw.js taisyklę gauna tekstu (pnCode) – jame turi būti viskas, ko jai reikia (tikrinama tuščiame lange)."""
        pg = self.open()
        self.assertTrue(pg.evaluate("""()=>{const f=document.createElement('iframe');document.body.append(f);const g=new f.contentWindow.Function(pnCode()+';return misfit')(),Q=['bulvės','sviestas','vištienos filė','kava'].map(mkQ);
          return DB.rows.filter((r,i)=>i%7==0).every(r=>Q.every(q=>Math.abs(g({...r,_tk:0,_tn:0},q)-misfit(r,q))<1e-9))}"""))

    def test_pranesimai(self):
        c, pg = self.sw_page(); sw = c.service_workers[0]
        sw.evaluate("()=>{self.__n=[];self.registration.showNotification=(t,o)=>{self.__n.push([t,o.body]);return Promise.resolve()}}")
        if not pg.evaluate("pnCan"): self.skipTest("naršyklė nepalaiko periodinio fono tikrinimo")
        pg.evaluate("async()=>{ls('pn3',{on:1,cc:['LT']});ls('wseen3',[]);await pnSync()}")
        s = c.new_cdp_session(pg); regs = []; s.on("ServiceWorker.workerRegistrationUpdated", lambda e: regs.extend(e["registrations"])); s.send("ServiceWorker.enable"); pg.wait_for_timeout(500)
        fire = lambda: (s.send("ServiceWorker.dispatchPeriodicSyncEvent", {"origin": self.url.split("/kainos")[0], "registrationId": regs[-1]["registrationId"], "tag": "kainos"}), pg.wait_for_timeout(2500))
        fire(); self.assertEqual(len(sw.evaluate("self.__n")), 1, "nepranešta apie stebimą prekę")
        fire(); self.assertEqual(len(sw.evaluate("self.__n")), 1, "apie tą pačią prekę pranešta antrą kartą")
        pg.goto(self.url + "?qf=watch&cc=LT"); pg.wait_for_function(READY); pg.wait_for_timeout(300)
        self.assertEqual(pg.evaluate("[qf,TAB]"), ["watch", 1]); self.assertGreater(pg.evaluate("cur.length"), 0)


if __name__ == "__main__":
    unittest.main()
