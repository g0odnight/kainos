"""Bandymas: palyginti dabartinius vertimus (Argos + žodynas) su NLLB tiems patiems pavadinimams."""
import json, random, time, sys
sys.path.insert(0, "scraper")
import pl_lt, pl_cat, nllb
j = json.load(open("prices_pl.json")); S = j["stores"]
random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 11)
rows = random.sample(j["items"], 160)
names = [a[1] for a in j["items"]]
vocab = pl_cat.Vocab(names, pl_lt.WORDS)
prep = [pl_lt.prepare(a[1], vocab) for a in rows]
t0 = time.time(); T = nllb.translator(); print("modelis įkeltas per", round(time.time() - t0, 1), "s")
t0 = time.time(); out = T([p[0] for p in prep]); dt = time.time() - t0
print(f"išversta {len(out)} per {dt:.1f} s ({dt / len(out) * 1000:.0f} ms/pavadinimui)")
for a, p, o in zip(rows, prep, out):
    print(f"{S[a[0]][:5]:5} | {a[1][:60]:60} | dabar: {a[9][:55]:55} | NLLB: {o}")
