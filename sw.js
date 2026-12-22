// „Kainos“ – programėlės darbas be interneto, greitas paleidimas ir pranešimai apie stebimas prekes.
const V = "kainos-v41", CFG = "kainos-cfg", BASE = self.registration.scope;
const SHELL = ["./", "fonts/is-latin.woff2", "fonts/is-latin-ext.woff2", "icon.svg", "icon-192.png", "manifest.webmanifest"];

self.addEventListener("install", e => e.waitUntil((async () => {
  try { const c = await caches.open(V); await c.addAll(SHELL.map(u => new Request(u, { cache: "reload" }))) } catch (x) { }
  await self.skipWaiting();
})()));

// senos versijos saugykla ištrinama, bet paskutinės kainos perkeliamos – kad po atnaujinimo programėlė atsidarytų iškart
self.addEventListener("activate", e => e.waitUntil((async () => {
  const n = await caches.open(V);
  for (const k of (await caches.keys()).filter(k => /^kainos-v/.test(k) && k !== V)) {
    try {
      const o = await caches.open(k);
      for (const r of await o.keys()) if (/\.json$/.test(new URL(r.url).pathname) && !(await n.match(r.url))) await n.put(r.url, await o.match(r));
    } catch (x) { }
    await caches.delete(k);
  }
  await self.clients.claim();
})()));

const same = (a, b) => { const x = a && a.headers.get("etag"), y = b.headers.get("etag"); return !!(x && y && x.replace("W/", "") === y.replace("W/", "")) };

// Kainos ir kiti duomenys: pirma tinklas (kad matytum šviežias), be ryšio – paskutiniai išsaugoti.
// Raktas be „?…“, kad saugykla neaugtų; ta pati versija iš naujo neįrašoma (failas ~4 MB).
async function data(e, key) {
  const c = await caches.open(V);
  try {
    const r = await fetch(e.request, { cache: "no-cache" });
    if (r.ok) { const cp = r.clone(); e.waitUntil((async () => { if (!same(await c.match(key), cp)) await c.put(key, cp) })().catch(() => { })) }
    return r;
  } catch (x) { const m = await c.match(key); if (m) return m; throw x }
}
// Pati programėlė: iškart iš telefono, naujesnė versija parsiunčiama fone; jei ji pasikeitė – pranešama puslapiui.
async function shell(tell) {
  const c = await caches.open(V), m = await c.match(BASE), r = await fetch(BASE, { cache: "no-cache" });
  if (!r.ok || same(m, r)) return r;
  const t = await r.clone().text();
  if (m && t === await m.text()) return r;
  await c.put(BASE, r.clone());
  if (m && tell) await tell();
  return r;
}
const tellAll = async () => { for (const w of await self.clients.matchAll({ type: "window" })) w.postMessage({ t: "new" }) };
async function page(e) {
  const c = await caches.open(V), m = await c.match(BASE);
  if (!m) return shell();
  e.waitUntil(shell(async () => {
    // ką tik atidaromas langas atsiranda ne iškart
    for (let i = 0; i < 20; i++) { const w = e.resultingClientId && await self.clients.get(e.resultingClientId); if (w) return w.postMessage({ t: "new" }); await new Promise(f => setTimeout(f, 250)) }
    return tellAll();
  }).catch(() => { }));
  return m;
}
// šriftai, ikonos: iš telefono, atnaujinami fone
async function asset(e, key) {
  const c = await caches.open(V), m = await c.match(key);
  const up = fetch(e.request, { cache: "no-cache" }).then(async r => { if (r.ok && !same(m, r)) await c.put(key, r.clone()); return r });
  if (!m) return up;
  e.waitUntil(up.catch(() => { }));
  return m;
}
self.addEventListener("fetch", e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== "GET" || !r.url.startsWith(BASE)) return;
  const key = u.origin + u.pathname, p = key.slice(BASE.length);
  if (r.mode === "navigate") { if (p === "" || p === "index.html") e.respondWith(page(e)); return }
  e.respondWith(/\.json$/.test(p) ? data(e, key) : asset(e, key));
});

// ---------- pranešimai apie stebimas prekes (Android pažadina pats, kai programėlė įdiegta) ----------
// cfg įrašo programėlė: stebimos frazės ir parinkimo taisyklės (code – tos pačios funkcijos kaip programėlėje), parduotuvės,
// kortelės ir jau matytos prekės.
const norm = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/['’`´]/g, "").replace(/,/g, ".");
const plu = (n, a, b, c) => { const d = n % 10, h = n % 100; return d == 1 && h != 11 ? a : d == 0 || h > 10 && h < 20 ? c : b };
async function getJson(f) {
  const key = BASE + f, c = await caches.open(V), r = await fetch(key, { cache: "no-cache" });
  if (!r.ok) throw r.status;
  if (!same(await c.match(key), r)) await c.put(key, r.clone());
  return r.json();
}
async function check(test) {
  const c = await caches.open(CFG), m = await c.match("cfg"); if (!m) return;
  const f = await m.json(); if (!f.on) return;
  let fit = () => 0; try { fit = new Function(f.code + ";return misfit")() } catch (x) { }
  const rx = ([a, b]) => { const x = new RegExp(a), y = b ? new RegExp(b) : null; return { src: [a, b], test: n => x.test(n) || !!y && y.test(n) } };
  const T = (f.w || []).map(q => Array.isArray(q) ? { t: q.map(rx) } : { ...q, t: q.t.map(rx) }).filter(q => q.t.length);
  const d = new Date(), today = new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); let shown = 0;
  for (const cc of f.cc || []) {
    let j; try { j = await getJson(cc == "PL" ? "prices_pl.json" : "prices.json") } catch (x) { continue }
    const ids = (j.cats || []).map(x => x.id);
    const off = new Set((f.off || {})[cc] || []), nc = ((f.nc || {})[cc] || []).map(([a, s]) => [new RegExp(a, "i"), s]), seen = new Set((f.seen || {})[cc] || []);
    const mon = v => v.toFixed(2).replace(".", ",") + (cc == "PL" ? " zł" : " €"), hit = [];
    for (const a of j.items || []) {
      if (a[2] == null || (a[3] || "l") != "l" || a[4] && a[4] < today || a[5] && a[5] > today) continue;
      const s = j.stores[a[0]], dl = a[8] || "";
      if (off.has(s) || dl && nc.some(([r, q]) => (!q || q == s) && r.test(dl))) continue;
      const n = norm(a[1] + " " + (a[9] || "") + " " + (a[10] || "") + " " + s);
      const r = { name: a[1], tr: a[9] || "", c: ids[a[7]] || "" };
      if (T.some(q => q.t.every(x => x.test(n)) && (!q.W || fit(r, q) < 20))) hit.push({ k: s + "|" + a[1] + "|" + a[2], s, n: a[9] ? a[9].split(" · ")[0] : a[1], p: a[2], o: a[6] > a[2] ? a[6] : 0 });
    }
    const nw = hit.filter(h => !seen.has(h.k)); if (!nw.length) continue;
    nw.sort((a, b) => (b.o ? 1 - b.p / b.o : 0) - (a.o ? 1 - a.p / a.o : 0));
    const one = nw.length == 1, sh = t => t.length > 44 ? t.slice(0, 42).trim() + "…" : t;
    await self.registration.showNotification(one ? `${sh(nw[0].n)} – ${mon(nw[0].p)}` : `Akcijoje ${nw.length} ${plu(nw.length, "stebima prekė", "stebimos prekės", "stebimų prekių")}${cc == "PL" ? " (Lenkija)" : ""}`,
      { body: one ? `${nw[0].s}${nw[0].o ? `, be nuolaidos ${mon(nw[0].o)}` : ""}` : nw.slice(0, 4).map(h => `${sh(h.n)} – ${mon(h.p)} (${h.s})`).join("\n") + (nw.length > 4 ? `\nir dar ${nw.length - 4}` : ""), tag: "kainos-" + cc, renotify: true, icon: "icon-192.png", badge: "badge-96.png", lang: "lt", data: { cc } });
    f.seen = f.seen || {}; f.seen[cc] = [...new Set([...hit.map(h => h.k), ...seen])].slice(0, 800); shown++;
  }
  if (shown) await c.put("cfg", new Response(JSON.stringify(f)));
  else if (test) await self.registration.showNotification("Pranešimai veikia", { body: "Kai stebima prekė atsiras akcijoje ar atpigs, pamatysi ją čia.", tag: "kainos-test", icon: "icon-192.png", badge: "badge-96.png", lang: "lt", data: { cc: (f.cc || ["LT"])[0] } });
}
self.addEventListener("periodicsync", e => { if (e.tag === "kainos") e.waitUntil(check()) });
// puslapio žinutės: „test“ – bandomasis pranešimas, „chk“ – ar yra nauja versija, „warm“ – pirmą kartą atidarius išsaugoti duomenis darbui be ryšio
self.addEventListener("message", e => {
  const d = e.data || {};
  if (d.t == "test") e.waitUntil(check(true));
  else if (d.t == "chk") e.waitUntil(shell(tellAll).catch(() => { }));
  else if (d.t == "warm") e.waitUntil(Promise.all((d.f || []).filter(f => /^[a-z_]+\.json$/.test(f)).map(f => getJson(f).catch(() => { }))));
});
self.addEventListener("notificationclick", e => {
  e.notification.close(); const cc = (e.notification.data || {}).cc || "LT";
  e.waitUntil((async () => {
    const w = (await self.clients.matchAll({ type: "window", includeUncontrolled: true })).find(x => x.url.startsWith(BASE));
    if (w) { await w.focus(); w.postMessage({ t: "go", cc }) } else await self.clients.openWindow("./?qf=watch&cc=" + cc);
  })());
});
