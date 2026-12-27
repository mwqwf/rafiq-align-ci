#!/usr/bin/env python3
"""مرجعُ اختبار التطبيق: طيفُ مِل لإشارةٍ مصنوعةٍ بصيغة، ومخرجُ النموذج الصغير عليها، وبصمةُ ملفّه."""
import hashlib, json, os, sys, urllib.request as R
import numpy as np, onnxruntime as ort
from transformers import WhisperFeatureExtractor
if os.environ["SH"].startswith("0/"):
    d = json.loads(R.urlopen(R.Request("https://huggingface.co/api/models/Hisnlabs/tajweed-v2?blobs=true", headers={"User-Agent": "curl/8"})).read())
    print("rev", d["sha"]); print([(s["rfilename"], s.get("size"), (s.get("lfs") or {}).get("sha256")) for s in d["siblings"] if "int8" in s["rfilename"]])
    b = open(sys.argv[1], "rb").read(); print("file", len(b), hashlib.sha256(b).hexdigest())
    n = np.arange(16000); x = (0.3 * np.sin(2 * np.pi * (200 + n * 0.05) * n / 16000) + 0.1 * np.sin(2 * np.pi * 3100 * n / 16000) * (n > 8000)).astype(np.float32)
    m = WhisperFeatureExtractor(feature_size=80)._np_extract_fbank_features(x[None], "cpu")[0]; print(m.shape)
    m = m[:, :m.shape[1] // 2 * 2]; lp = ort.InferenceSession(sys.argv[1], providers=["CPUExecutionProvider"]).run(None, {"mel": m[None].astype(np.float32), "riwaya": np.zeros(1, np.int64)})[0][0]
    json.dump({"mel_every7": [round(float(v), 4) for v in m.reshape(-1)[::7]], "argmax": lp.argmax(1).tolist(), "first": [round(float(v), 3) for v in lp[0]]}, open("ops/out/recite_iq/mel_ref.json", "w"))
# 🔔 أتشوّش طرقةُ التنبيه السماعَ؟ الطرقةُ بصيغة التطبيق نفسِها (TasmiKnock) فوق التلاوة كلَّ 4 ث، بمستوياتٍ من قمّة الصوت: كم صوتاً يتبدّل في فكّ المُنصِت؟
import subprocess, bench as B, gop
K, N = map(int, os.environ["SH"].split("/"))
subprocess.run("curl -sSLf --retry 3 -o /tmp/a.zip https://github.com/cpfair/quran-align/releases/download/release-2016-11-24/quran-align-data-2016-11-24.zip; mkdir -p /tmp/align /tmp/ayat; unzip -qo /tmp/a.zip -d /tmp/align", shell=True, check=True)
mu = gop.M("/tmp/m.onnx"); t = np.arange(1600) / 16000; kn = (np.sin(2*np.pi*620*t) + .5*np.sin(2*np.pi*1480*t)) * np.exp(-55*t) * np.minimum(1, 900*t)
two = np.zeros(4200); two[:1600] += kn; two[2400:4000] += kn; two /= np.abs(two).max()
def greedy(x): a = mu.run(x).argmax(1); return [int(v) for i, v in enumerate(a) if v and (i == 0 or v != a[i-1])]
def ed(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j-1] + 1, p + (x != y))
    return d[-1]
R_ = {l: [0, 0, 0] for l in (0.0, 0.1, 0.3, 1.0)}
for it in json.load(open("tools/recite_judge/plan.json", encoding="utf-8"))["items"][K::N][:14]:
    try: b, _ = B.build(it, "/tmp/align", "/tmp/ayat")
    except Exception: b = None
    if b is None: continue
    x = b[0][:20 * 16000].astype(np.float32); g0 = greedy(x); pk = np.abs(x).max()
    for l in R_:
        y = x.copy()
        for s in range(32000, len(y) - 4200, 64000): y[s:s+4200] += (two * pk * l).astype(np.float32); R_[l][2] += 1
        R_[l][0] += ed(g0, greedy(y)); R_[l][1] += len(g0)
json.dump({str(k): v for k, v in R_.items()}, open(f"ops/out/recite_iq/knock_{K}.json", "w")); print(R_)
