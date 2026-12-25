"""لقطةٌ من صفحات الموقع العام (قراءة فقط) للمقارنة قبل النشر وبعده."""
import re,sys,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
B='https://mushafak.pages.dev/';out=Path(sys.argv[1])
def get(u):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'mushafak-site-check/1','Cache-Control':'no-cache'}),timeout=30) as r:return r.read()
        except Exception as e:
            err=e;time.sleep(2*(i+1))
    print('FAIL',u,err);return None
def save(rel,d):
    if d is None:return 0
    p=out/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(d);return 1
sm=get(B+'sitemap.xml');save('sitemap.xml',sm)
paths=[u[len(B):] for u in re.findall(r'<loc>([^<]+)</loc>',sm.decode())]
paths+=['privacy','privacy-en','accuracy','accuracy-en','data-deletion','app-ads.txt','robots.txt','assets/site.css','assets/mushaf.css','assets/mushaf-data.js','.well-known/assetlinks.json','q']
paths=list(dict.fromkeys(paths))
with ThreadPoolExecutor(6) as ex:n=sum(ex.map(lambda p:save('live/'+(p.rstrip('/') or 'index')+'.bin',get(B+p)),paths))
print('pages',n,'of',len(paths))
R='https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev/mapping/'
for r in('warsh','qalun'):save(f'mapping/{r}.jz',get(R+r+'.jz'))
