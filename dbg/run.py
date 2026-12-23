import json,sys,pathlib,os
sys.path.insert(0,'scraper'); os.environ['DEBUG']='1'
import scrape
from playwright.sync_api import sync_playwright
cfg=json.load(open('scraper/stores.json'))
out=pathlib.Path('dbgout'); out.mkdir(exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(locale='lt-LT',user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'); page=ctx.new_page()
    for st in ("Rimi","Lidl"):
        scrape.CUR['store']=st
        c=dict(cfg[st]['leaflets']); c.pop('rimi_offers',None)
        try: it=scrape.crawl_official(ctx,page,st,c)
        except Exception as e: print(st,'KLAIDA',e); it={}
        (out/f'{st}_official.json').write_text(json.dumps([[n,pr,list(u)] for (n,pr),u in it.items()],ensure_ascii=False,indent=0))
        ak=scrape.crawl_akcijuseklys(ctx,c.get('akcijuseklys','rimi' if st=='Rimi' else 'lidl'),st)
        (out/f'{st}_ak.json').write_text(json.dumps([[n,pr,list(u)] for (n,pr),u in ak.items()],ensure_ascii=False,indent=0))
        print(st,len(it),len(ak))
    b.close()
