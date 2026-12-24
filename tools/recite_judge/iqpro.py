#!/usr/bin/env python3
"""النموذجُ الصغير (Hisnlabs/tajweed-v2 · Apache-2.0) على مقاطع القياس نفسِها: نوافذُ 6 ث كلَّ 2.4 ث كما يسمع الهاتف. أرقامٌ لا صوت."""
# ٢: ورش وقالون معها
import json, os, sys, time, subprocess
import numpy as np, onnxruntime as ort, bench as B
from transformers import WhisperFeatureExtractor
W = WhisperFeatureExtractor(feature_size=80); K, N = map(int, os.environ["SH"].split("/")); OUT = "ops/out/recite_iq/"
o = ort.SessionOptions(); o.intra_op_num_threads = 4; tv = ort.InferenceSession(sys.argv[1], o, providers=["CPUExecutionProvider"]); Z = np.zeros(3200, np.float32)
q8 = lambda lp: np.clip(np.round(-lp * 12), 0, 144).astype(np.uint8)
def hear(x, r):
    a = np.concatenate([Z, x, Z]); m = W._np_extract_fbank_features(a[None], "cpu")[0]; m = m[:, :m.shape[1] // 2 * 2]
    return q8(tv.run(None, {"mel": m[None].astype(np.float32), "riwaya": np.array([r], np.int64)})[0][0])
subprocess.run("curl -sSLf --retry 3 -o /tmp/a.zip https://github.com/cpfair/quran-align/releases/download/release-2016-11-24/quran-align-data-2016-11-24.zip; mkdir -p /tmp/align /tmp/ayat; unzip -qo /tmp/a.zip -d /tmp/align", shell=True, check=True)
res, meta, T = {}, [], 0.0
for P in ("plan", "plan_rw", "plan_rw2"):
    for it in json.load(open(f"tools/recite_judge/{P}.json", encoding="utf-8"))["items"][K::N]:
        try: b, why = B.build(it, "/tmp/align", "/tmp/ayat")
        except Exception as e: b, why = None, str(e)[:80]
        if b is None: print("تخطّي", it["id"], why, flush=True); continue
        x = b[0][:int(B.MAX_S * 16000)].astype(np.float32); rw = 0 if "warsh" not in str(it).lower() else 1; ws = []; e = 6.0; t = time.time()
        while True:
            s = x[max(0, int((e - 6) * 16000)):int(e * 16000)]
            if len(s) > 8000: ws.append((round(max(0, e - 6), 2), hear(s, rw)))
            if e * 16000 >= len(x): break
            e += 2.4
        T += time.time() - t; key = P + "|" + it["id"]; res[key] = np.concatenate([w for _, w in ws]); meta.append([key, round(len(x) / 16000, 2), rw, [[s, len(w)] for s, w in ws]])
if K == 0:   # متعلّمو sobolev210 (MIT) بالنوافذ نفسِها
    import urllib.request as R
    U = "https://huggingface.co/datasets/sobolev210/quran-recitation-errors/resolve/main/"; os.makedirs("/tmp/lrn", exist_ok=True); mt = {}
    for l in open(B.get(U + "metadata.jsonl", "/tmp/lrn/metadata.jsonl"), encoding="utf-8"):
        d = json.loads(l); mt.setdefault((d["recording_id"], str(d["surah"]), str(d["ayah"])), d["file_name"])
    for k in json.load(open("tools/recite_judge/learner_keys.json")):
        fn = mt.get(tuple(map(str, k)))
        if not fn: continue
        p = B.get(U + R.quote(fn), "/tmp/lrn/" + "_".join(map(str, k)) + os.path.splitext(fn)[1])
        x = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], check=True, capture_output=True).stdout, np.int16).astype(np.float32) / 32768
        if len(x) < 8000: continue
        ws, e = [], 6.0
        while True:
            q = x[max(0, int((e - 6) * 16000)):int(e * 16000)]
            if len(q) > 8000: ws.append((round(max(0, e - 6), 2), hear(q, 0)))
            if e * 16000 >= len(x): break
            e += 2.4
        key = f"sob|{k[0]}|{k[1]}:{k[2]}"; res[key] = np.concatenate([w for _, w in ws]); meta.append([key, round(len(x) / 16000, 2), 0, [[s, len(w)] for s, w in ws]])
print("ثوانٍ للنافذة", T / max(1, sum(len(m[3]) for m in meta)))
np.savez_compressed(f"{OUT}pro_tv_{K}.npz", **res); json.dump(meta, open(f"{OUT}pro_{K}.json", "w"))
