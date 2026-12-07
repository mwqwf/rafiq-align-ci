"""Read-only local CLI replay for isolated Hafs rows; no engine loop, credentials or cloud writes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
import os
from subprocess import run as curl_run
from unittest.mock import patch
import gzip, hashlib, json, sys

root = Path.cwd()
sys.path[:0] = [str(root/'tools/index_qa'), str(root/'tools/ci_fleet')]
import heard_engine, heard_gate, pin_heard, promote, run, heard_pub_rows

state = json.loads(Path(os.environ.get('CODEX_HAFS_SELECTION', root/'ops/out/codex_hafs_pair_selection.json')).read_text())
selected = sorted(k for k,v in state['items'].items() if k.startswith('timings/hafs/') and
                  v['stage']=='queued' and v['totalDev']==2)
assert len(selected)==11

def sha(b): return hashlib.sha256(b).hexdigest()
def fetch(k):
    r=curl_run(['curl','-fsS','--fail','--connect-timeout','8','--max-time','22','--max-filesize',str(24*1024*1024),'https://cdn.menbar.app/'+k],capture_output=True)
    if r.returncode: raise ValueError(r.stderr.decode('utf-8','replace').strip())
    b=r.stdout
    if len(b)>24*1024*1024: raise ValueError("oversized input")
    return b

def retrieve(k):
    rk=heard_gate.state_key(k)
    try: return k,rk,{k:fetch(k),rk:fetch(rk)},None
    except Exception as ex: return k,rk,{},f'{type(ex).__name__}: {ex}'

class ReadOnly:
    def __init__(self, values): self.values=values
    def get_object(self, *, Bucket, Key): return {'Body':BytesIO(self.values[Key])}
    def put_object(self, **kwargs): raise RuntimeError("External writes prohibited")
    def head_object(self, **kwargs): raise RuntimeError("Unsanctioned external access")

def assess(rec):
    k,rk,blobs,error=rec
    row={'key':k,'expectedStateSha8':state['items'][k]['liveSha8']}
    if error: return {**row,'status':'download_failed','error':error}
    live=sha(blobs[k]); row['liveSha256']=live
    row['mapObjectSha256']=sha(blobs[rk])
    idx=json.loads(gzip.decompress(blobs[k])); rep=json.loads(blobs[rk])
    row.update(reportIndexSha256=rep.get('sha256'), reportRun=rep.get('run'))
    if not live.startswith(row['expectedStateSha8']) or rep.get('src')!=k or rep.get('sha256')!=live:
        return {**row,'status':'input_pin_mismatch'}
    plan=heard_engine.plan_index(k,idx,rep,live)
    if not plan or plan['totalDev']!=2 or sorted(map(int,plan['surahs']))!=sorted(state['items'][k]['surahs']):
        return {**row,'status':'plan_moved','plan':plan}
    row['plan']=plan
    real_compress=gzip.compress
    read_key=k; read_sha=live
    changes=[]
    for s,p in sorted(plan['surahs'].items(),key=lambda pair:int(pair[0])):
        argv=['pin_heard.py','--key',read_key,'--sha',read_sha,'--surah',s,'--map-state',k,
              '--pin',','.join(f'{a}:{ms}' for a,ms in p['pins'].items()),
              '--reason','معاينة محلية لتثبيت انحرافين وفق خريطة السماع المثبتة، دون رفع']
        if p.get('lastEnd'): argv+=['--last-end',str(p['lastEnd'])]
        capture=[]
        def compress(data,*args,**kwargs):
            result=real_compress(data,*args,**kwargs); capture.append((data,result)); return result
        buf=StringIO()
        try:
            with patch.object(promote,'s3',return_value=(ReadOnly(blobs),'local-readonly')), patch.object(sys,'argv',argv), patch.object(gzip,'compress',compress), redirect_stdout(buf):
                pin_heard.main()
        except SystemExit as ex:
            return {**row,'status':'pin_rejected','surah':int(s),'reason':str(ex)}
        if len(capture)!=1 or 'عرضٌ فقط' not in buf.getvalue():
            return {**row,'status':'preview_output_invalid'}
        body,blob=capture[0]; candidate=json.loads(body)
        read_sha=sha(blob)
        read_key=f"timings-staging/{idx['riwaya']}/{idx['reciterId']}.{read_sha[:8]}.jz"
        blobs[read_key]=blob
        changes.append({'surah':int(s),'changedAyahs':candidate['transform']['changedAyahs']})
    new_key=read_key
    fatal,warn,info=run.structural(candidate,new_key)
    archive=os.environ.get('CODEX_HAFS_ARTIFACT_DIR')
    if archive and not fatal:
        out=Path(archive)
        out.mkdir(parents=True,exist_ok=True)
        name=new_key.rsplit('/',1)[1]
        (out/name).write_bytes(blob)
        row['candidateFile']=name
    return {**row,'status':'struct_pass' if not fatal else 'struct_fail','surahs':list(map(int,plan['surahs'])),
            'candidateLocalSha256':sha(blob),'candidateRawSha256':sha(body),
            'changedAyahs':changes,
            'diagnosticBefore':heard_pub_rows.sweep_line(k,idx,live,rep),
            'diagnosticAfterSameMap':heard_pub_rows.sweep_line(new_key,candidate,sha(blob),rep),
            'structuralFatal':fatal,'structuralWarnings':warn,
            'noPublication':True}

with ThreadPoolExecutor(6) as pool: ready=list(pool.map(retrieve,selected))
rows=[]
for rec in ready:
    try: rows.append(assess(rec))
    except Exception as ex: rows.append({'key':rec[0],'status':'assessment_error','error':f'{type(ex).__name__}: {ex}'})
print(json.dumps(rows,ensure_ascii=False,indent=2))
