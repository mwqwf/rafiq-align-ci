#!/usr/bin/env python3
"""المُنصِتُ (نوافذَ وتيّاراً) والنموذجُ الصغير على بنود الجولة الرابعة. أرقامٌ لا صوت."""
import json, os, sys, subprocess
import numpy as np, onnxruntime as ort, bench as B, gop
from transformers import WhisperFeatureExtractor
W = WhisperFeatureExtractor(feature_size=80); K, N = map(int, os.environ["SH"].split("/")); OUT = "ops/out/recite_iq/"
o = ort.SessionOptions(); o.intra_op_num_threads = 4; tv = ort.InferenceSession(sys.argv[1], o, providers=["CPUExecutionProvider"]); mu = gop.M("/tmp/m.onnx"); Z = np.zeros(3200, np.float32)
q8 = lambda lp, k: np.clip(np.round(-lp * k), 0, 255).astype(np.uint8)
def hear(x):
    a = np.concatenate([Z, x, Z]); m = W._np_extract_fbank_features(a[None], "cpu")[0]; m = m[:, :m.shape[1] // 2 * 2]
    return q8(np.minimum(0, tv.run(None, {"mel": m[None].astype(np.float32), "riwaya": np.array([0], np.int64)})[0][0]), 12)
subprocess.run("curl -sSLf --retry 3 -o /tmp/a.zip https://github.com/cpfair/quran-align/releases/download/release-2016-11-24/quran-align-data-2016-11-24.zip; mkdir -p /tmp/align /tmp/ayat; unzip -qo /tmp/a.zip -d /tmp/align", shell=True, check=True)
PN = os.environ.get("PLAN", "plan_rw4"); P = json.load(open(f"tools/recite_judge/{PN}.json", encoding="utf-8")); B.SUR.update(P.get("surahs", {})); TG = {"plan_rw4": "r4"}[PN]
rm, rt, rs, meta = {}, {}, {}, []
for it in P["items"][K::N]:
    try: b, why = B.build(it, "/tmp/align", "/tmp/ayat")
    except Exception as e: b, why = None, str(e)[:80]
    if b is None: print("تخطّي", it["id"], why, flush=True); continue
    x = b[0][:int(B.MAX_S * 16000)].astype(np.float32); d = len(x) / 16000; ws = B.windows(d)
    if not ws: continue
    a = [mu.run(x[int(s * 16000):int(e * 16000)]) for s, e in ws]; t = [hear(x[int(s * 16000):int(e * 16000)]) for s, e in ws]
    rs[it["id"]] = q8(mu.run(x), 12); rm[it["id"]] = np.concatenate([q8(v, 12) for v in a]); rt[it["id"]] = np.concatenate(t); meta.append([it["id"], round(d, 2), [[round(s, 3), round(e, 3), len(v), len(u)] for (s, e), v, u in zip(ws, a, t)]])
np.savez_compressed(f"{OUT}{TG}_mu_{K}.npz", **rm); np.savez_compressed(f"{OUT}{TG}_st_{K}.npz", **rs); np.savez_compressed(f"{OUT}{TG}_tv_{K}.npz", **rt); json.dump(meta, open(f"{OUT}{TG}_{K}.json", "w")); print(len(meta))
