#!/usr/bin/env python3
"""
الدكالي قالون، طه 38–39: تشخيصٌ لفظي مستقل لا ترقية به.
مصدر الصوت ببصمة SHA-256 في الكود، مطابقٌ للفهرس الحي 450f1d53
وتقرير السماع 47460690108. تشغيل بلا نص موجّه؛ يُطبع التفريغ الآلي الخام
لتدقيقه، لا نسخةً للآيات. لا تكتب الأداة إلى الحي أو إلى الفهرس.
تشغيل: python3 docs/plans/2026-12-05-dokali-taha-38-39-local-witness.py small split
ثم medium split، مع Faster Whisper 1.1.1 والنماذج المثبتة أدناه.
بدايات التشخيص بالم.ث (small float32 / medium int8):
38 أول مرة: 275000 / 275100؛ إعادة 38: 285420 / 285500 (الحي 285460).
أول صيغة من مطلع 39 ظهرت جزئيًا قبل الوقفة، قرب 279920 / 280080.
في المسار اللاحق ظهر مطلع 39 قرب 290320 / 290440 (الحي 290870)
ثم تابعت النافذة الأوسع ألفاظها إلى «اليم» و«بالساحل»، خلافًا للمرساة
الرسمية 285471 التي تقع في بدء إعادة 38 لا في 39 وفق النموذجين.
النافذة المقطوعة عند 291600 جعلت medium يهلوس تكرارًا صفري المدة؛
استُبعد الذيل المهلوس، واستُخدمت النافذة الأوسع المستقلة لبدء 39.
الخريطة الرسمية: مرساة 38 الأولى 274524؛ الأداء المرصود الثاني يبدأ
280968 ويضم الحروف حتى 289794، فلا يلتقط بدء الإعادة قرب 285460.
للـ39 ظهور في الخريطة عند 289894 لكنه داخل مرساتها العريضة 285471–312830.
لا يُختار التوقيت الحي كحكم نهائي من هذه الأرقام؛ المسار المقترح فحص
فرضية «مرساةٌ على آيةٍ أخرى» للـ39 (الآية 38) بشاهدين رسميين ومراجعة
أزمنة العبارة قبل الوصول إلى حارس السورة. medium int8 محلي ليس حجة نشر.
"""

import json, os, hashlib, subprocess, sys
import numpy as np
import faster_whisper
from faster_whisper import WhisperModel
URL="https://server7.mp3quran.net/dokali/020.mp3"
SHA="733da7b617d410aa23a5006ba6109b2d56bf7a43d1075d3fd68819ce0dbcfd04"
WINDOWS={
    "split":[(272600,283700),(283800,291600),(288800,303000)],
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
q=subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-ss","270","-t","35","-ac","1","-ar","16000","-f","s16le","pipe:1"],input=b,check=True,capture_output=True).stdout
x=np.frombuffer(q,dtype="<i2").astype(np.float32)/32768.0
model=WhisperModel(str(snapshot),device="cpu",compute_type=ctype,cpu_threads=2,local_files_only=True)
for start,end in WIN:
  data=x[(start-270000)*16:(end-270000)*16]
  segments,_=model.transcribe(data,language="ar",beam_size=5,word_timestamps=True,condition_on_previous_text=False,vad_filter=False,temperature=0.0)
  words=[[w.word.strip(),round(start+w.start*1000),round(start+w.end*1000),round(float(w.probability),4)] for sg in segments for w in (sg.words or [])]
  print(json.dumps({"audio_sha256":SHA,"window":[start,end],"words":words},ensure_ascii=False),flush=True)
