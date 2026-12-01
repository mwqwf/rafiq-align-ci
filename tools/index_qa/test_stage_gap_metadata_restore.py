"""تكامل الفرع الصريح: dry-run حقيقي ببديل قراءة فقط،والبوابات لا تُسقط."""
import contextlib,gzip,hashlib,io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stage_transform as st
import promote
from test_gap_metadata_restore import fixtures,packed
class Stage(unittest.TestCase):
 def setup_case(self,tmp):
  src,p,c,sha,plan,blobs=fixtures();P=Path(tmp)
  for name,blob in blobs.items():(P/name).write_bytes(blob)
  (P/'plan.json').write_text(json.dumps(plan));(P/'input.jz').write_bytes(packed(c))
  parent_raw=packed(p);self.assertEqual(hashlib.sha256(parent_raw).hexdigest(),sha)
  class RO:
   def get_object(self,**kw):
    if kw['Key']!='timings/hafs/x.jz':raise AssertionError(kw)
    return {'Body':io.BytesIO(parent_raw)}
   def put_object(self,**kw):raise AssertionError('WRITE FORBIDDEN')
  args=['stage_transform','--file',str(P/'input.jz'),'--parent','timings/hafs/x.jz','--parent-sha',sha,'--op','restore_gap_declarations','--reason','إصلاح دليل الغياب','--metadata-only','دليل الحجب','--manual-qa-only','--restore-gap-evidence',str(P/'plan.json')]
  return p,c,sha,args,RO()
 def run_case(self,p,c,sha,args,client):
  output=[];compress=gzip.compress
  def capture(data,*a,**kw):
   b=compress(data,*a,**kw);output.append(b);return b
  with patch.object(st.promote,'s3',return_value=(client,'offline')),patch.object(sys,'argv',args),patch.object(st.promote,'index_gate',return_value=None) as ig,patch.object(st.promote,'catalog_gate',return_value=None) as cg,patch.object(st.promote,'catalog',return_value={}),patch.object(st.gzip,'compress',side_effect=capture),contextlib.redirect_stdout(io.StringIO()) as buf:
   st.main()
   self.assertTrue(ig.called and cg.called)
  self.assertEqual(len(output),1);return json.loads(gzip.decompress(output[0])),buf.getvalue()
 def test_explicit_restore_keeps_entries_origin_and_manual_policy(self):
  with tempfile.TemporaryDirectory() as tmp:
   p,c,sha,args,client=self.setup_case(tmp);out,log=self.run_case(p,c,sha,args,client)
   self.assertEqual(out['entries'],p['entries']);tr=out['transform'];self.assertEqual(tr['fromKey'],'timings/hafs/x.jz');self.assertEqual(tr['fromSha256'],sha);self.assertEqual(tr['provenance']['publishedParentTransform'],p['transform']);self.assertEqual(tr['qaDispatch']['mode'],'manual-free-only');self.assertTrue(promote.declared_truncated_gaps(out,79)[0]);self.assertIn('عرضٌ فقط',log)
 def test_legacy_transform_only_still_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   p,c,sha,args,client=self.setup_case(tmp);args=args[:-2]
   with self.assertRaisesRegex(SystemExit,'لا مداخلَ تغيّرت ولا ترويسة'):self.run_case(p,c,sha,args,client)
 def test_missing_required_flags_wrong_op_and_short_hash_refused(self):
  for flag in ('--metadata-only','--manual-qa-only','--op','--parent-sha'):
   with tempfile.TemporaryDirectory() as tmp:
    p,c,sha,args,client=self.setup_case(tmp);i=args.index(flag)
    if flag=='--metadata-only':del args[i:i+2]
    elif flag=='--manual-qa-only':del args[i]
    elif flag=='--op':args[i+1]='arbitrary'
    elif flag=='--parent-sha':args[i+1]=sha[:8]
    with self.subTest(flag=flag),self.assertRaises(SystemExit):self.run_case(p,c,sha,args,client)
 def test_invalid_evidence_stops_before_gates(self):
  with tempfile.TemporaryDirectory() as tmp:
   p,c,sha,args,client=self.setup_case(tmp);(Path(tmp)/'a.jz').write_bytes(b'wrong')
   with self.assertRaisesRegex(SystemExit,'بايتات الأب'):self.run_case(p,c,sha,args,client)
if __name__=='__main__':unittest.main()


class StageMarkLive(Stage):
 """markLive: سجلٌّ حيٌّ بلا علامة declare_gap يُعلَّم عبر stage_transform ولا يردّه حارسُ توريث الأصل."""
 def test_mark_live_through_stage(self):
  from test_gap_metadata_restore import MarkLive
  p,c,psha,plan,_=MarkLive()._case()
  with tempfile.TemporaryDirectory() as tmp:
   P=Path(tmp);(P/'plan.json').write_text(json.dumps(plan));(P/'input.jz').write_bytes(packed(c))
   parent_raw=packed(p);self.assertEqual(hashlib.sha256(parent_raw).hexdigest(),psha)
   class RO:
    def get_object(self,**kw):
     if kw['Key']!='timings/hafs/x.jz':raise AssertionError(kw)
     return {'Body':io.BytesIO(parent_raw)}
    def put_object(self,**kw):raise AssertionError('WRITE FORBIDDEN')
   args=['stage_transform','--file',str(P/'input.jz'),'--parent','timings/hafs/x.jz','--parent-sha',psha,'--op','restore_gap_declarations','--reason','علامة','--metadata-only','دليل الحجب','--manual-qa-only','--restore-gap-evidence',str(P/'plan.json')]
   out,log=self.run_case(p,c,psha,args,RO())
  self.assertEqual(out['entries'],p['entries']);self.assertTrue(promote.declared_truncated_gaps(out,79)[0]);self.assertIn('declare_gap:79',out['transform']['op'])


class StageRestoreKeepsDropSurah(Stage):
 """تدقيق 2026-11-30 · harraz_warsh b253e545: استعادةُ الإعلان فوق حيٍّ op=drop_surah:… كانت تعيد بناء op مسبوقاً بـ
 restore_gap_declarations بلا dropSurah، فيردّ index_gate السورَ المحجوبة المعلنة «غائبةً كلّياً». الإسقاطُ الموروث يُحمل
 بـdropSurah ليحكم عليه promote.inherited_drops بشروطه كلّها (‏لا يُرخى شيء)."""
 def _case(self):
  import copy
  from test_gap_metadata_restore import fixtures
  from declarations import prior_declarations
  src,p,_c,_sha,plan,blobs=fixtures()
  p['entries']=[e for e in p['entries'] if not e['ayahId'].startswith('114:')]
  gone=[f'114:{a}' for a in range(1,7)]
  p['missing']['ids']=sorted(set(p['missing'].get('ids',[]))|set(gone));p['missing']['count']=len(p['missing']['ids'])
  p['transform'].update(op='drop_surah:114',reasonCode='OTHER',reasonUser='حجب معلن',
                        declarations={'114':{'op':'drop_surah','reasonCode':'OTHER','reasonUser':'حجب معلن','reason':'دليل'}})
  psha=hashlib.sha256(packed(p)).hexdigest();plan['parentSha256']=psha
  c=copy.deepcopy(p)
  c['transform'].update(declarations={**prior_declarations(p),**{'79':prior_declarations(src)['79']}},
                        truncatedGaps=copy.deepcopy(src['transform']['truncatedGaps']),op='drop_surah:114|declare_gap:79')
  return p,c,psha,plan,blobs
 def test_restore_carries_inherited_drop_surah(self):
  p,c,psha,plan,blobs=self._case()
  import gap_metadata_restore as g
  g.verify(p,c,psha,plan,blobs.__getitem__)
  with tempfile.TemporaryDirectory() as tmp:
   P=Path(tmp)
   for name,blob in blobs.items():(P/name).write_bytes(blob)
   (P/'plan.json').write_text(json.dumps(plan));(P/'input.jz').write_bytes(packed(c))
   parent_raw=packed(p)
   class RO:
    def get_object(self,**kw):
     if kw['Key']!='timings/hafs/x.jz':raise AssertionError(kw)
     return {'Body':io.BytesIO(parent_raw)}
    def put_object(self,**kw):raise AssertionError('WRITE FORBIDDEN')
   args=['stage_transform','--file',str(P/'input.jz'),'--parent','timings/hafs/x.jz','--parent-sha',psha,'--op','restore_gap_declarations','--reason','إصلاح دليل الغياب','--metadata-only','دليل الحجب','--manual-qa-only','--restore-gap-evidence',str(P/'plan.json')]
   import os;cwd=os.getcwd();os.chdir(tmp)
   try:out,_log=self.run_case(p,c,psha,args,RO())
   finally:os.chdir(cwd)
  self.assertEqual(out['entries'],p['entries'])
  self.assertEqual(out['transform'].get('dropSurah'),[114])
  claimed,why=promote.inherited_drops(out,p,psha,owner_approved=frozenset({'114'}))
  self.assertIsNone(why);self.assertEqual(claimed,{'114'})
  # بلا صفّ موافقةٍ للمرشّح يبقى الحجبُ الموروثُ مردوداً كما كان
  self.assertIsNotNone(promote.inherited_drops(out,p,psha,owner_approved=frozenset())[1])
