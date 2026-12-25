"""لقطةٌ من صفحات الموقع العام (قراءة فقط) للمقارنة قبل النشر وبعده. curl متوازٍ باتصالٍ واحدٍ متعدّد."""
import re,subprocess,sys
from pathlib import Path
B='https://mushafak.pages.dev/';out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
def curl(cfg,t):
    Path('/tmp/c.cfg').write_text(cfg)
    r=subprocess.run(['curl','-sSL','--fail','--retry','2','--connect-timeout','10','--max-time','20','--create-dirs','-Z','--parallel-max','20','-w','%{http_code}\n','-K','/tmp/c.cfg'],capture_output=True,text=True,timeout=t)
    c={}
    for l in r.stdout.split():c[l]=c.get(l,0)+1
    print(c,r.stderr[:600],flush=True)
curl(f'url="{B}sitemap.xml"\noutput="{out}/sitemap.xml"\n',60)
paths=[u[len(B):] for u in re.findall(r'<loc>([^<]+)</loc>',(out/'sitemap.xml').read_text())]
paths+=['privacy','privacy-en','accuracy','accuracy-en','data-deletion','app-ads.txt','robots.txt','assets/site.css','assets/mushaf.css','assets/mushaf-data.js','.well-known/assetlinks.json','q']
paths=list(dict.fromkeys(paths));print(len(paths),flush=True)
curl(''.join(f'url="{B}{p}"\noutput="{out}/live/{p.rstrip("/") or "index"}.bin"\n' for p in paths),240)
R='https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev/mapping/'
curl(''.join(f'url="{R}{r}.jz"\noutput="{out}/mapping/{r}.jz"\n' for r in('warsh','qalun')),60)
print('files',sum(1 for _ in out.rglob('*') if _.is_file()))
