#!/usr/bin/env python3
"""
الدكالي قالون، طه 26–28: تدقيق سبب رفض المرشح (لا نشر).
python3 docs/plans/2026-12-05-dokali-taha-27-28-boundary.py  (NumPy + SciPy + ffmpeg + curl).
بصمة الحي 450f1d53 وبصمة الصوت الكامل تثبتان المدخلات. الفهرس الحي:
26: 215811–218254؛ 27: 226180–230273؛ 28: 230273–232320م.ث.
الحد 220308م.ث في سجل رفض 27 ليس نهاية الآية الحية. لا تُصلح الترتيب
بقص الحد عند نقطة عشوائية أو بتقديم 27 بلا شاهد. الفراغ الحي 7.926ث:
بين 218.25 و222.75ث تراوحت النوافذ الربعية بين -18.9 و-29.81dBFS،
ثم وجد سكون أشد (223.00–226.00ث: بين -48.01 و-66.58dBFS).
البحث في ±1ث لم يجد تطابقًا موجيًا مباشرًا بين 220.308 و230.273،
أو بين 218.254 و226.180، ضمن النوافذ القصيرة المحددة. ليس هذا نفيًا
لتكرار قراءة مختلفة ولا حكمًا لهوية الكلمات. يلزم قياس لفظي معتمد
لذيل 26 وبدء 27 و28 بين 215.8 و232.3ث، ثم حارس السورة كاملًا.
"""
import gzip,subprocess,json,hashlib
x=subprocess.run(["curl","-fLsS","--max-time","20","https://cdn.menbar.app/timings/qalun/dokali.jz"],capture_output=True,check=True).stdout
assert hashlib.sha256(x).hexdigest()=="450f1d5319d96058c6bae3ec94a4b442010e5bab2a5a2ef0264f3e5c67b6281f"
d=json.loads(gzip.decompress(x))

assert d["audioSha256"][19]=="733da7b617d410aa23a5006ba6109b2d56bf7a43d1075d3fd68819ce0dbcfd04"
rows={e["ayahId"]: (e["startMs"],e["endMs"]) for e in d["entries"] if e["ayahId"] in {"20:26","20:27","20:28"}}
assert rows=={"20:26":(215811,218254),"20:27":(226180,230273),"20:28":(230273,232320)}
print(json.dumps(rows,sort_keys=True))
import numpy as np, hashlib, subprocess, json
from scipy.signal import correlate
URL="https://server7.mp3quran.net/dokali/020.mp3"
SHA="733da7b617d410aa23a5006ba6109b2d56bf7a43d1075d3fd68819ce0dbcfd04"
b=subprocess.run(["curl","-fLsS","--max-time","45",URL],check=True,capture_output=True).stdout
assert hashlib.sha256(b).hexdigest()==SHA
fs=8000
q=subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-ss","215","-t","30","-ac","1","-af","highpass=f=150,lowpass=f=3400","-ar",str(fs),"-f","f32le","pipe:1"],input=b,check=True,capture_output=True).stdout
x=np.frombuffer(q,dtype="<f4").astype(np.float64)
def select(a,b):return x[round((a-215)*fs):round((b-215)*fs)]
def db(z):return round(float(20*np.log10(max(np.sqrt(np.mean(z*z)),1e-15))),2)
def norm(a,b):return round(float(np.corrcoef(a,b)[0,1]),4)
def best(t, left, right):
  h=select(t,t+1.5);h=h-h.mean();n=len(h);z=select(left,right+1.5)
  sums=np.r_[0,np.cumsum(z)];sq=np.r_[0,np.cumsum(z*z)];cums=sums[n:]-sums[:-n]
  y=correlate(z,h,mode="valid",method="fft")/np.maximum(np.sqrt((sq[n:]-sq[:-n]-cums*cums/n)*(h@h)),1e-12)
  i=int(np.argmax(y));return round(left+i/fs,6),round(float(y[i]),5)
pairs=[[220.308,230.273],[220.608,230.573],[218.254,226.180],[218.554,226.480]]
report={"sha":SHA,"measurements":[[start,end,db(select(start,end))] for start,end in [(218.254,220.308),(220.308,226.180),(218.254,226.180),(226.180,230.273),(230.273,232.320)]],
        "pairs":[[start,target,norm(select(start,start+1.5),select(target,target+1.5)),best(start,target-1.0,target+1.0)] for start,target in pairs],
        "gap_bins":[[i,round(i+.25,3),db(select(i,i+.25))] for i in [218.25+j/4 for j in range(32)]]}
print(json.dumps(report,ensure_ascii=False,indent=2))

# Exact observed summary (ms offsets in index, seconds in waveform): {"m":[[218.254,220.308,-23.1],[220.308,226.18,-26.75],[218.254,226.18,-25.47],[226.18,230.273,-21.11],[230.273,232.32,-22.64]],"p":[[220.308,230.273,0.0091,[230.078125,0.15769]],[220.608,230.573,0.016,[230.378125,0.14922]],[218.254,226.18,-0.0042,[226.13475,0.11181]],[218.554,226.48,-0.0136,[226.43475,0.13343]]]}
