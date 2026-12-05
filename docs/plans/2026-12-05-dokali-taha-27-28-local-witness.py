#!/usr/bin/env python3
"""
الدكالي قالون، طه 27–28: تشخيص لفظي لإعادتهما، خارج بوابة النشر.
المدخل الحي 450f1d53، وصوت المصدر الكامل ببصمة SHA-256 المثبّتة أدناه.
النموذجان محليان، بلا نص سابق أو تلميح للألفاظ أو حذف صمت. لا نشر ولا كتابة.
مع Faster Whisper 1.1.1 وذاكرة HF تحوي نسختي الأوزان المحددتين:
    python3 docs/plans/2026-12-05-dokali-taha-27-28-local-witness.py small broad
    python3 docs/plans/2026-12-05-dokali-taha-27-28-local-witness.py small split
    python3 docs/plans/2026-12-05-dokali-taha-27-28-local-witness.py medium broad
    python3 docs/plans/2026-12-05-dokali-taha-27-28-local-witness.py medium split
بدء التقاط العبارة، م.ث، وليس توقيتًا للنشر:
                    بداية 27 الأولى   بداية 28 الأولى   بداية 27 اللاحقة   بداية 28 اللاحقة
    small float32       216260          220160–220280        226180              230120
    medium int8         216900          220380–220400        226240              230260
في العزل المبكر 217600–224000 كانت بداية 28 عند 219820 (small) و220380
(medium)، وانتهى آخر لفظ من 28 عند 222360 و222740 على الترتيب.
العزل المتأخر 225000–234300 يظهر تسلسل 27 ثم 28 ثم بدء 29، لا ذيل 28
فحسب. النافذتان الواسعتان دمجتا الكلمة الأخيرة من الأداءين في زمن واحد
يقارب 11ث، ولذلك لا نأخذ النهاية منهما؛ التفريغ الآلي يخطئ في الرسم.
التفسير المدعوم: الحد المردود 226180→220308 يصل بدء 27 اللاحق بحدّ
قريب جدًا من بدء 28 الأول. البدءان الحيّان 226180/230273 يقابلان الأداء
اللاحق وفق النماذج؛ هذا لا يجيز بقية السورة. محليًا فشل medium float32
برمز 137 قبل إنتاج كلمات، وmedium int8 غير معتمد للنشر. لا تُضاف
استثناءات؛ يلزم أن يثبت مسار السماع الرسمي الأداء الثاني لكلتا الآيتين
ويختبر بقية انحرافات السورة على مرشح واحد قبل أي ترقية.
"""
import json, os, hashlib, subprocess, sys
import numpy as np
import faster_whisper
from faster_whisper import WhisperModel
URL="https://server7.mp3quran.net/dokali/020.mp3"
SHA="733da7b617d410aa23a5006ba6109b2d56bf7a43d1075d3fd68819ce0dbcfd04"
WINDOWS={
    "broad":[(209000,233800),(215000,232400)],
    "split":[(217600,224000),(225000,234300)],
    "late_clip":[(225950,232350)],
}
OPTIONS={
    "small": ("536b0662742c02347bc0e980a01041f333bce120","float32"),
    "medium": ("08e178d48790749d25932bbc082711ddcfdfbc4f","int8"),
}
model_name,group=sys.argv[1:3]
WIN=WINDOWS[group]
rev,ctype=OPTIONS[model_name]
from pathlib import Path
cache=Path(os.getenv("HF_HOME","husary-qalun-s39-local/hf"))
snapshot=cache/"hub"/f"models--Systran--faster-whisper-{model_name}"/"snapshots"/rev
weights=snapshot/"model.bin"
with weights.open("rb") as f: wt=hashlib.file_digest(f,"sha256").hexdigest()
print(json.dumps({"source":URL,"model":model_name,"compute":ctype,"revision":rev,"model_bin_sha256":wt,"faster_whisper":faster_whisper.__version__}),flush=True)
b=subprocess.run(["curl","-fLsS","--max-time","40",URL],check=True,capture_output=True).stdout
assert hashlib.sha256(b).hexdigest()==SHA
q=subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-ss","208","-t","27","-ac","1","-ar","16000","-f","s16le","pipe:1"],input=b,check=True,capture_output=True).stdout
x=np.frombuffer(q,dtype="<i2").astype(np.float32)/32768.0
model=WhisperModel(str(snapshot),device="cpu",compute_type=ctype,cpu_threads=2,local_files_only=True)
for start,end in WIN:
  data=x[(start-208000)*16:(end-208000)*16]
  segments,_=model.transcribe(data,language="ar",beam_size=5,word_timestamps=True,condition_on_previous_text=False,vad_filter=False,temperature=0.0)
  words=[[w.word.strip(),round(start+w.start*1000),round(start+w.end*1000),round(float(w.probability),4)] for sg in segments for w in (sg.words or [])]
  print(json.dumps({"audio_sha256":SHA,"window":[start,end],"words":words},ensure_ascii=False),flush=True)
