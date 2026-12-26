#!/usr/bin/env python3
"""مخرجاتُ ثلاثة نماذج على تلاواتِ متعلّمين موسومةٍ مرخَّصةٍ علناً: أرقامٌ لا صوت، للقياس وحده.
المصادر: MuazAhmad7/Surah_Ikhlas-Labeled_Dataset (CC BY 4.0) · obadx/qdat_bench (Apache-2.0) · RetaSy/quranic_audio_dataset (CC BY 4.0)."""
import csv, io, json, os, subprocess, sys, urllib.request as R
import numpy as np, onnxruntime as ort, bench as B, gop
from concurrent.futures import ThreadPoolExecutor
from transformers import WhisperFeatureExtractor, SeamlessM4TFeatureExtractor
H = "https://huggingface.co/datasets/"; K, N = map(int, os.environ["SH"].split("/")); OUT = "ops/out/recite_iq/"
g = lambda u: R.urlopen(R.Request(u, headers={"User-Agent": "curl/8"}), timeout=300).read()
dec = lambda b: np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], input=b, check=True, capture_output=True).stdout, np.int16).astype(np.float32) / 32768
items = []
rows = list(csv.DictReader(io.StringIO(g(H + "MuazAhmad7/Surah_Ikhlas-Labeled_Dataset/resolve/main/metadata.csv").decode("utf-8-sig"))))[K::N]
def one(r):
    for _ in range(4):
        try: return "ikh|" + r["file_name"].split("/")[-1][:-4], dec(g(H + "MuazAhmad7/Surah_Ikhlas-Labeled_Dataset/resolve/main/" + R.quote(r["file_name"])))
        except Exception as e: err = e
    print("تعذّر", r["file_name"], err); return None
items += [x for x in ThreadPoolExecutor(8).map(one, rows) if x]
import pyarrow.parquet as pq
def par(u, p): open(p, "wb").write(g(u)); return pq.read_table(p).to_pylist()
meta = {}
for i, r in enumerate(par(H + "obadx/qdat_bench/resolve/main/data/train-00000-of-00001.parquet", "/tmp/q.pq")):
    if i % N == K:
        k = f"qdat|{r['id']}"; items.append((k, dec(r["audio"]["bytes"]))); meta[k] = {q: v for q, v in r.items() if q not in ("audio", "sifat", "gender", "age")}
for s in range(3):
    for i, r in enumerate(par(H + f"RetaSy/quranic_audio_dataset/resolve/main/data/train-0000{s}-of-00003.parquet", "/tmp/r.pq")):
        if i % N == K and r["final_label"] in ("correct", "in_correct"):
            k = f"ret|{s}_{i}"
            try: items.append((k, dec(r["audio"]["bytes"])))
            except Exception as e: print("تعذّر", k, str(e)[:80]); continue
            meta[k] = {q: r[q] for q in ("Surah", "Aya", "final_label", "golden", "judgments_num", "reciter_qiraah")}
o = ort.SessionOptions(); o.intra_op_num_threads = 4
tv, te = [ort.InferenceSession(p, o, providers=["CPUExecutionProvider"]) for p in sys.argv[1:3]]; mu = gop.M("/tmp/m.onnx")
W = WhisperFeatureExtractor(feature_size=80); S = SeamlessM4TFeatureExtractor(feature_size=80, num_mel_bins=80, stride=2, sampling_rate=16000, padding_value=1.0)
print([(i.name, i.shape, i.type) for i in te.get_inputs()], [(i.name, i.shape) for i in te.get_outputs()], flush=True)
q8 = lambda lp: np.clip(np.round(-lp * 12), 0, 144).astype(np.uint8)
def lsm(z): z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))
res = {"tv": {}, "mu": {}, "te": {}}; Z = np.zeros(6400, np.float32); al = []
for n, (k, x) in enumerate(items):
    if len(x) < 6000: continue
    x = x[:29 * 16000]; a = np.concatenate([Z, x, Z]); m = W._np_extract_fbank_features(a[None], "cpu")[0]; m = m[:, :min(3000, m.shape[1] // 2 * 2)]
    res["tv"][k] = q8(tv.run(None, {"mel": m[None].astype(np.float32), "riwaya": np.zeros(1, np.int64)})[0][0]); res["mu"][k] = q8(mu.run(x))
    f = S(x, sampling_rate=16000, return_tensors="np"); ins = {}
    for i in te.get_inputs():
        ins[i.name] = f["input_features"].astype(np.float32) if "feature" in i.name else f["attention_mask"].astype(np.int64 if "int64" in i.type else np.float32)
    for q, z in zip(te.get_outputs(), te.run(None, ins)): res["te"][k + "|" + q.name] = q8(lsm(z[0].astype(np.float32)))
    al.append([k, round(len(x) / 16000, 2)])
    if n % 50 == 0: print(n, len(items), flush=True)
for q, d in res.items(): np.savez_compressed(f"{OUT}iq_{q}_{K}.npz", **d)
json.dump([al, meta], open(f"{OUT}iq_{K}.json", "w"), ensure_ascii=False); print("تمّ", len(al))
