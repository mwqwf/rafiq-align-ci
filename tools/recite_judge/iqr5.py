#!/usr/bin/env python3
"""حَكَمٌ ثالثٌ مستقلّ (muaalem v3.2) على بنود الخطأ في الجولة الرابعة: أيُسمع الخطأُ في المقطع حقّاً أم قُصّ عند التركيب؟ أرقامٌ لا صوت."""
import json, os, sys, subprocess
import numpy as np, onnxruntime as ort, bench as B
from transformers import SeamlessM4TFeatureExtractor
K, N = map(int, os.environ["SH"].split("/")); OUT = "ops/out/recite_iq/"
o = ort.SessionOptions(); o.intra_op_num_threads = 4; te = ort.InferenceSession(sys.argv[2], o, providers=["CPUExecutionProvider"])
S = SeamlessM4TFeatureExtractor(feature_size=80, num_mel_bins=80, stride=2, sampling_rate=16000, padding_value=1.0)
print([(i.name, i.shape, i.type) for i in te.get_inputs()], [(i.name, i.shape) for i in te.get_outputs()], flush=True)
nm = next(q.name for q in te.get_outputs() if "phoneme" in q.name.lower())
def lsm(z): z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))
def run(x):
    f = S(x, sampling_rate=16000, return_tensors="np"); ins = {}
    for i in te.get_inputs(): ins[i.name] = f["input_features"].astype(np.float32) if "feature" in i.name else f["attention_mask"].astype(np.int64 if "int64" in i.type else np.float32)
    return np.clip(np.round(-lsm(te.run([nm], ins)[0][0].astype(np.float32)) * 12), 0, 255).astype(np.uint8)
subprocess.run("curl -sSLf --retry 3 -o /tmp/a.zip https://github.com/cpfair/quran-align/releases/download/release-2016-11-24/quran-align-data-2016-11-24.zip; mkdir -p /tmp/align /tmp/ayat; unzip -qo /tmp/a.zip -d /tmp/align", shell=True, check=True)
P = json.load(open("tools/recite_judge/plan_rw4.json", encoding="utf-8")); B.SUR.update(P.get("surahs", {})); KD = {"near", "subst", "vowel", "irab", "omit", "swap", "insert", "fixed"}
r, meta = {}, []
for it in [i for i in P["items"] if i["kind"] in KD][K::N]:
    it = dict(it, noise=None, voice=None)   # الصوتُ الأصليّ: الحكمُ على ما قيل لا على ما أُضيف إليه
    try: b, why = B.build(it, "/tmp/align", "/tmp/ayat")
    except Exception as e: b, why = None, str(e)[:80]
    if b is None: print("تخطّي", it["id"], why, flush=True); continue
    x, mk = b; e = mk[2]; s = max(0.0, e[3] - 4.0); z = min(len(x) / 16000, e[3] + 5.0)   # حول موضع الخطأ
    r[it["id"]] = run(x[int(s * 16000):int(z * 16000)].astype(np.float32)); meta.append([it["id"], round(s, 3), round(z, 3), mk])
    if len(meta) % 10 == 0: print(len(meta), flush=True)
np.savez_compressed(f"{OUT}r5_te_{K}.npz", **r); json.dump(meta, open(f"{OUT}r5_{K}.json", "w")); print(len(meta))
