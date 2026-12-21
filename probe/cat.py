import json, sys, collections, re, random
sys.path.insert(0, "scraper")
import categories as C
d = json.load(open("art/parts/lt-rimi.json", encoding="utf-8"))
FOOD = {"vaisiai","mesa","zuvis","pienas","duona","saldyta","bakaleja","konservai","kulinarija","konditerija","saldumynai","uzkandziai","kava","gerimai","alkoholis"}
pairs = collections.Counter(); ex = collections.defaultdict(list); tops = collections.Counter(); n = 0; nh = 0
for s, k, name, p, u in d["new"]:
    if s != "Rimi": continue
    n += 1
    path = u[4] if len(u) > 4 and u[4] else None
    if not path: continue
    nh += 1; tops[" > ".join(path[:2])] += 1
    c1 = C.classify(name); c2 = C.classify_hint(path)
    if c1 != c2:
        key = f"{c1} -> {c2}" + (" (grupė)" if (c1 in FOOD) != (c2 in FOOD) else "")
        pairs[key] += 1
        if len(ex[key]) < 8: ex[key].append([name, " > ".join(path)])
out = {"rimi": n, "su_kelias": nh, "skiriasi": sum(pairs.values()), "poros": pairs.most_common(80), "pavyzdziai": ex, "skyriai": tops.most_common(120)}
import os; os.makedirs("probe/out", exist_ok=True)
json.dump(out, open("probe/out/cat.json", "w"), ensure_ascii=False, indent=1)
print(n, nh, sum(pairs.values()))
