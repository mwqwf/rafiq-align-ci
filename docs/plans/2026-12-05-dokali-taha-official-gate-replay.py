#!/usr/bin/env python3
"""
إعادة قراءة حكم السماع الرسمي لطه، الدكالي قالون (لا تغيير ولا ترقية).
مرّر ملف tools/index_qa/heard_gate.py من الإيداع e4f671af0e632a0eb21c5927e7b8b3343a83f0fc.
يتحقق الفحص من بصمات ملف الحارس والفهرس وتقرير السماع والصوت كما في
تشغيل 47460690108، ثم ينفّذ دوال الحارس المقيّدة محليًا بلا استيراد أي بوابة نشر.
للآية 27: البدء الحي 226180، والمرساة الأولى 216745؛ سجلت الخريطة
أداءً لاحقًا 226232–229874 بتشابه 0.938 فقبل الحارس تصنيف repeat.
للآية 28: البدء الحي 230273؛ مرساة الخريطة 220308 تخص الأداء الأول.
لم تسجل الخريطة البدء اللاحق قرب 230.2ث الذي ظهر في التفريغ المحلي
(تقرير 2026-12-05-dokali-taha-27-28-local-witness.py)، فصنفت 28 dev.
التثبيت التلقائي يجمع 27 من الأداء الثاني مع 28 من الأول ويُرفض بنيويًا.
لا يسري مسار ownText على مرساة أسبق من بدء الحي؛ لا تُضاف واقعة مكررة
مبنية على تفريغ محلي إلى الخريطة المعتمدة. يلزم قياس رسمي يلتقط الأداءين
وفحص الآيات الأخرى 35،38،39،63،103،106 قبل أي مرشح سورة جديد.
"""
import ast,gzip,hashlib,json,subprocess,sys
base="https://cdn.menbar.app"
def get(p):return subprocess.run(["curl","-LfSs","--max-time","25",f"{base}/{p}"],check=True,capture_output=True).stdout
def sha(b):return hashlib.sha256(b).hexdigest()
index=get("timings/qalun/dokali.jz")
heard=get("state-heard/timings_qalun_dokali.jz.json")
assert sha(index)=="450f1d5319d96058c6bae3ec94a4b442010e5bab2a5a2ef0264f3e5c67b6281f"
assert sha(heard)=="902c10acb466cd4f214bd1771af645aa7448d7487d216a8ad354cc8728f3385a"
i=json.loads(gzip.decompress(index)); h=json.loads(heard); m=h["maps"]["20"]
assert h["sha256"]==sha(index) and h["run"]=="47460690108"
assert m["sha256"]==i["audioSha256"][19]
rows={int(e["ayahId"].split(":")[1]):e for e in i["entries"] if e["ayahId"].startswith("20:")}
assert len(rows)==135 and {v["fileRef"] for v in rows.values()}=={m["fileRef"]}
src=open(sys.argv[1]).read()
assert hashlib.sha1(b"blob "+str(len(src.encode())).encode()+b"\0"+src.encode()).hexdigest()=="f7ebf022072a4cdecf188f6ca8b7702aabeebdaa"
part=ast.parse(src)
vars={"MIN_Q","TOL_MS","REPEAT_SIM","REPEAT_NEAR_MS","TAIL_UNMEASURED"}
fns={"surah_rows","surah_verdict","genuine_repeat"}
nodes=[x for x in part.body if (isinstance(x,ast.FunctionDef) and x.name in fns) or
       (isinstance(x,ast.Assign) and any(isinstance(y,ast.Name) and y.id in vars for y in x.targets))]
namespace={}
exec(compile(ast.Module(body=nodes,type_ignores=[]),sys.argv[1],"exec"),namespace)
rr=namespace["surah_rows"]({k:v["startMs"] for k,v in rows.items()},m)
dev=[r for r in rr if r["status"]=="dev"]
print(json.dumps({"sha":sha(index),"heardSha":sha(heard),"run":h["run"],"audioSha":m["sha256"],
 "pair":[r for r in rr if r["ayah"] in (27,28)],"dev":dev,"verdict":namespace["surah_verdict"](rr)},ensure_ascii=False,indent=2))

# stdout replay, exit 0:
# {
#   "sha": "450f1d5319d96058c6bae3ec94a4b442010e5bab2a5a2ef0264f3e5c67b6281f",
#   "heardSha": "902c10acb466cd4f214bd1771af645aa7448d7487d216a8ad354cc8728f3385a",
#   "run": "47460690108",
#   "audioSha": "733da7b617d410aa23a5006ba6109b2d56bf7a43d1075d3fd68819ce0dbcfd04",
#   "pair": [
#     {
#       "ayah": 27,
#       "startMs": 226180,
#       "anchorMs": 216745,
#       "q": 0.875,
#       "devMs": 9435,
#       "status": "repeat"
#     },
#     {
#       "ayah": 28,
#       "startMs": 230273,
#       "anchorMs": 220308,
#       "q": 0.8,
#       "devMs": 9965,
#       "status": "dev"
#     }
#   ],
#   "dev": [
#     {
#       "ayah": 28,
#       "startMs": 230273,
#       "anchorMs": 220308,
#       "q": 0.8,
#       "devMs": 9965,
#       "status": "dev"
#     },
#     {
#       "ayah": 35,
#       "startMs": 258886,
#       "anchorMs": 255271,
#       "q": 0.929,
#       "devMs": 3615,
#       "status": "dev"
#     },
#     {
#       "ayah": 38,
#       "startMs": 285460,
#       "anchorMs": 274524,
#       "q": 0.9,
#       "devMs": 10936,
#       "status": "dev"
#     },
#     {
#       "ayah": 39,
#       "startMs": 290870,
#       "anchorMs": 285471,
#       "q": 0.892,
#       "devMs": 5399,
#       "status": "dev"
#     },
#     {
#       "ayah": 63,
#       "startMs": 594810,
#       "anchorMs": 593098,
#       "q": 0.806,
#       "devMs": 1712,
#       "status": "dev"
#     },
#     {
#       "ayah": 103,
#       "startMs": 1178020,
#       "anchorMs": 1174909,
#       "q": 1.0,
#       "devMs": 3111,
#       "status": "dev"
#     },
#     {
#       "ayah": 106,
#       "startMs": 1208030,
#       "anchorMs": 1203409,
#       "q": 0.933,
#       "devMs": 4621,
#       "status": "dev"
#     }
#   ],
#   "verdict": "7 آيةً تنحرف عن موضعها المسموع > 1.5ث (أقصاها الآية 38: +10.9ث) · الآيات 28,35,38,39,63,103,106"
# }
