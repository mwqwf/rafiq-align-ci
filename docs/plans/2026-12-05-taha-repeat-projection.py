#!/usr/bin/env python3
"""
طه، الحصري قالون: اختبار إسقاط المراسي على نسخة التكرار اللاحقة.
إعادة الفحص: python3 docs/plans/2026-12-05-taha-repeat-projection.py  (NumPy + SciPy + ffmpeg + curl).
المصدر العلني في الكود؛ تطابق بصمته شرط قبل القراءة. لا يكتب هذا الفحص شيئًا.
يشغّل 3 نوافذ تداخل (وليست شواهد سماع مستقلة) لكل آية؛ لا يفرض أي إزاحة.
تتفق الآيات 1،8،9،10،12 في العينة نفسها لكل نافذة بإزاحة 226496.875م.ث.
فروق التوقيت الحي عن الإسقاط (م.ث): -62.875، -169.875، -1079.875،
-784.875، -824.875. جميعها دون عتبة 1500م.ث في heard_gate.TOL_MS، لكن
هذا قياس محلي غير معتمد ولا يغيّر هوية الكلمات أو نتيجة بوابة السماع.
الآية 14 ضابط سلبي: أعلى ارتباط ~0.103 عند البحث حول الحي؛ لا إسقاط لها.
الخطوة التالية: تحقّق نصّي معتمد للآية 14 والمواضع اللاحقة؛ لا خفض للحارس،
لا تعديل للفهرس، ولا تغيير للتوقيت الحالي أو اعتماد لقائمة الاستثناءات.
الإخراج التشخيصي الكامل مثبت في التعليق في آخر الملف.
"""
import hashlib
import json
import subprocess
import numpy as np
from scipy.signal import correlate

URL = "https://server13.mp3quran.net/husr/Rewayat-Qalon-A-n-Nafi/020.mp3"
SHA = "fb039705a16970138fe630e0ca01fddbe10d3637e41fa8afa7f6af6a93443a26"
FS = 8000
# ayah, start in the live index (ms), original CTC anchor (ms)
ROWS = [(1,235540,9106),(8,306780,80453),(9,321040,95623),
        (10,327720,102008),(12,373890,148218),(14,398530,279466)]
raw=subprocess.run(["curl","-fLsS","--max-time","45",URL],check=True,capture_output=True).stdout
assert hashlib.sha256(raw).hexdigest()==SHA
pcm=subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-t","420","-ac","1","-af","highpass=f=150,lowpass=f=3400","-ar",str(FS),"-f","f32le","pipe:1"],input=raw,check=True,capture_output=True).stdout
x=np.frombuffer(pcm,dtype="<f4").astype(np.float64)
def ix(ms):
    return int(round(ms*FS/1000))
def best(template_ms, search_from, search_to):
    n=3*FS
    a=ix(template_ms)
    h=x[a:a+n];h=h-h.mean()
    low, high=ix(search_from),ix(search_to)
    z=x[low:high+n]
    sums=np.r_[0,np.cumsum(z)]; sq=np.r_[0,np.cumsum(z*z)]
    means=sums[n:]-sums[:-n]
    y=correlate(z,h,mode="valid",method="fft")/np.maximum(np.sqrt((sq[n:]-sq[:-n]-means*means/n)*(h@h)),1e-12)
    best_i=int(np.argmax(y))
    return round((low+best_i)*1000/FS,3),round(float(y[best_i]),6)

result=[]
for ay, live, anchor in ROWS:
    estimates=[best(anchor+q,live+q-2500,live+q+2500) for q in [0,300,800]]
    projected=[round(t-q,3) for (t,c),q in zip(estimates,[0,300,800])]
    result.append(dict(ayah=ay,live_ms=live,ctc_ms=anchor,raw_delta_ms=live-anchor,projected_ms=projected,projected_deltas_ms=[round(live-t,3) for t in projected],r=[c for t,c in estimates]))
print(json.dumps(result,indent=2))

# نتائج التشغيل المحلي (بصمة المصدر مطابقة، exit 0):
# [
#   {
#     "ayah": 1,
#     "live_ms": 235540,
#     "ctc_ms": 9106,
#     "raw_delta_ms": 226434,
#     "projected_ms": [
#       235602.875,
#       235602.875,
#       235602.875
#     ],
#     "projected_deltas_ms": [
#       -62.875,
#       -62.875,
#       -62.875
#     ],
#     "r": [
#       0.988923,
#       0.988513,
#       0.987351
#     ]
#   },
#   {
#     "ayah": 8,
#     "live_ms": 306780,
#     "ctc_ms": 80453,
#     "raw_delta_ms": 226327,
#     "projected_ms": [
#       306949.875,
#       306949.875,
#       306949.875
#     ],
#     "projected_deltas_ms": [
#       -169.875,
#       -169.875,
#       -169.875
#     ],
#     "r": [
#       0.988887,
#       0.988982,
#       0.988923
#     ]
#   },
#   {
#     "ayah": 9,
#     "live_ms": 321040,
#     "ctc_ms": 95623,
#     "raw_delta_ms": 225417,
#     "projected_ms": [
#       322119.875,
#       322119.875,
#       322119.875
#     ],
#     "projected_deltas_ms": [
#       -1079.875,
#       -1079.875,
#       -1079.875
#     ],
#     "r": [
#       0.987716,
#       0.98742,
#       0.987937
#     ]
#   },
#   {
#     "ayah": 10,
#     "live_ms": 327720,
#     "ctc_ms": 102008,
#     "raw_delta_ms": 225712,
#     "projected_ms": [
#       328504.875,
#       328504.875,
#       328504.875
#     ],
#     "projected_deltas_ms": [
#       -784.875,
#       -784.875,
#       -784.875
#     ],
#     "r": [
#       0.988032,
#       0.988099,
#       0.988257
#     ]
#   },
#   {
#     "ayah": 12,
#     "live_ms": 373890,
#     "ctc_ms": 148218,
#     "raw_delta_ms": 225672,
#     "projected_ms": [
#       374714.875,
#       374714.875,
#       374714.875
#     ],
#     "projected_deltas_ms": [
#       -824.875,
#       -824.875,
#       -824.875
#     ],
#     "r": [
#       0.986241,
#       0.986444,
#       0.986391
#     ]
#   },
#   {
#     "ayah": 14,
#     "live_ms": 398530,
#     "ctc_ms": 279466,
#     "raw_delta_ms": 119064,
#     "projected_ms": [
#       400274.375,
#       400274.375,
#       400258.875
#     ],
#     "projected_deltas_ms": [
#       -1744.375,
#       -1744.375,
#       -1728.875
#     ],
#     "r": [
#       0.103155,
#       0.101228,
#       0.100275
#     ]
#   }
# ]
