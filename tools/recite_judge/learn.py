#!/usr/bin/env python3
"""مخرجاتُ نموذج الفونيمات على تلاواتِ متعلّمين حقيقيّة (sobolev210/quran-recitation-errors · MIT): أرقامٌ لا صوت، للقياس وحده."""
import json, os, subprocess, sys, urllib.request
import numpy as np, bench as B, gop
from concurrent.futures import ThreadPoolExecutor
U = "https://huggingface.co/datasets/sobolev210/quran-recitation-errors/resolve/main/"
keys = json.load(open(os.path.join(B.HERE, "learner_keys.json"))); os.makedirs("/tmp/lrn", exist_ok=True); meta = {}
for l in open(B.get(U + "metadata.jsonl", "/tmp/lrn/metadata.jsonl"), encoding="utf-8"):
    d = json.loads(l); meta.setdefault((d["recording_id"], str(d["surah"]), str(d["ayah"])), d["file_name"])
m = gop.M(sys.argv[1]); res, out = {}, []


def pcm(k):
    fn = meta.get(tuple(map(str, k)))
    if not fn: return k, None
    p = B.get(U + urllib.request.quote(fn), "/tmp/lrn/" + "_".join(map(str, k)) + os.path.splitext(fn)[1])
    return k, np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], check=True, capture_output=True).stdout, np.int16).astype(np.float32) / 32768


for k, x in ThreadPoolExecutor(6).map(pcm, keys):
    if x is None or len(x) < 8000: print("تخطّي", k, flush=True); continue
    d = len(x) / B.SR; ws = B.windows(d) or [(0.0, d)]; o = [m.run(x[int(a * B.SR):int(b * B.SR)]) for a, b in ws]; i = f"{k[0]}|{k[1]}:{k[2]}"
    res[i] = np.clip(np.round(-np.concatenate(o) * 12), 0, 144).astype(np.uint8); out.append([i, round(d, 2), [], [[round(a, 3), round(b, 3), len(z)] for (a, b), z in zip(ws, o)]])
print(len(out)); np.savez_compressed(sys.argv[2] + ".npz", **res); json.dump(out, open(sys.argv[2] + ".json", "w"), ensure_ascii=False)
