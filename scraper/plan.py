"""Lygiagretaus rinkimo planas GitHub Actions darbams: kurios parduotuvės kuriame darbe.
STORE (neprivaloma): „Rimi“, „IKI,Promo“, „LT“, „PL“, „Biedronka“… – tuščia = visos.
Išveda lt=[…] ir pl=[…] (JSON) į GITHUB_OUTPUT."""
import json, os

# ilgiausiai trunkančios parduotuvės – atskiruose darbuose; Biedronkos OCR padalintas į 3 dalis
LT = [{"id": "rimi", "stores": "Rimi"}, {"id": "lidl", "stores": "Lidl"}, {"id": "maxima", "stores": "Maxima"},
      {"id": "kitos", "stores": "IKI,Norfa,Promo,Šilas,Vynoteka"},
      {"id": "maistas", "stores": "Aibė,Express Market,Čia,Kubas,Grūstė,Gulbelė,Bikuva,Koops,Tau,Jupoja"}]
SHARDS = 3
PL = [{"id": f"bied{i}", "stores": "Biedronka", "shard": f"{i}/{SHARDS}"} for i in range(SHARDS)] + \
     [{"id": "rossmann", "stores": "Rossmann"}, {"id": "kitos", "stores": "Kaufland,Lidl PL,Dino,POLOmarket,Aldi,Action"}]


def pick(groups, want, country):
    if want is None or country in want: return [dict(g, shard=g.get("shard", "")) for g in groups]
    out = []
    for g in groups:
        st = [s for s in g["stores"].split(",") if s.lower() in want]
        if st: out.append(dict(g, stores=",".join(st), shard=g.get("shard", "")))
    return out


def main():
    raw = os.environ.get("STORE", "").strip()
    want = {x.strip().lower() for x in raw.split(",") if x.strip()} or None
    lt, pl = pick(LT, want, "lt"), pick(PL, want, "pl")
    print("LT:", lt); print("PL:", pl)
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"lt={json.dumps(lt, ensure_ascii=False)}\npl={json.dumps(pl, ensure_ascii=False)}\n")


if __name__ == "__main__":
    main()
