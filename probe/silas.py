import subprocess, shutil, os, sys
os.makedirs("probe/out", exist_ok=True)
r = subprocess.run([sys.executable, "scraper/scrape_pl.py"], capture_output=True, text=True, env=dict(os.environ, DEBUG="1"))
open("probe/out/log.txt", "w").write(r.stdout[-60000:] + "\n\nERR\n" + r.stderr[-20000:])
for f in ("prices_pl.json", "scraper/pl_lt_cache.json"):
    if os.path.exists(f): shutil.copy(f, "probe/out/")
if os.path.isdir("scraper/debug"):
    for f in os.listdir("scraper/debug"):
        if f.startswith("pl_"): shutil.copy("scraper/debug/" + f, "probe/out/")
