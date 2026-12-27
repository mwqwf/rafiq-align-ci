#!/usr/bin/env python3
"""جردُ بياناتٍ ونماذجَ مفتوحةٍ لأخطاء الحرف والتجويد: رخصٌ وأحجامٌ وأبعاد. قراءةٌ فقط، ولا يُودَع صوت."""
import json, sys, urllib.request as R, csv, io, collections
H = "https://huggingface.co/"
def j(u):
    try: return json.loads(R.urlopen(R.Request(u, headers={"User-Agent": "curl/8"}), timeout=60).read())
    except Exception as e: return {"err": str(e)}
for m in ["models/Hisnlabs/tajweed-v2","models/obadx/muaalem-model-v3_2","models/ahmady36/shaikhy-models","datasets/MuazAhmad7/Surah_Ikhlas-Labeled_Dataset","datasets/RetaSy/quranic_audio_dataset","datasets/obadx/qdat_bench","datasets/sobolev210/quran-recitation-errors","datasets/obadx/muaalem-annotated-v3"]:
    d = j(H + "api/" + m); print("==", m, d.get("err", ""), d.get("sha", "")[:12], d.get("lastModified", "")[:10], "gated", d.get("gated"), [t for t in d.get("tags", []) if t.startswith(("license", "size"))], len(d.get("siblings", [])), [s["rfilename"] for s in d.get("siblings", []) if "." in s["rfilename"] and not s["rfilename"].endswith((".wav", ".mp3"))][:25])
seen = {}
for q in ["tajweed", "quran+error", "quran+mistake", "recitation+error", "quran+learner", "quran+phoneme", "muaalem", "qalqalah", "warsh", "qalun", "quran+pronunciation", "quran+mispronunciation", "tarteel", "quran+zipformer", "quran+recitation"]:
    for k in ("datasets", "models"):
        r = j(f"{H}api/{k}?search={q}&limit=60&sort=lastModified&direction=-1&full=true")
        if isinstance(r, list):
            for d in r: seen[k, d["id"]] = (",".join(t[8:] for t in d.get("tags", []) if t.startswith("license")) or "-", d.get("downloads"), d.get("lastModified", "")[:10])
for (k, i), v in sorted(seen.items()): print("L", k, i, *v)
t = R.urlopen(R.Request(H + "datasets/MuazAhmad7/Surah_Ikhlas-Labeled_Dataset/resolve/main/metadata.csv", headers={"User-Agent": "curl/8"})).read().decode("utf-8-sig"); rows = list(csv.DictReader(io.StringIO(t)))
print(len(rows), rows[0]); json.dump(rows, open("ops/out/recite_iq/ikhlas_meta.json", "w"), ensure_ascii=False, indent=0)
for c in ("label", "verse_number", "error_type", "error_location", "error_count"): print(c, collections.Counter(r.get(c) for r in rows).most_common(30))
print("cfg", json.dumps(j(H + "Hisnlabs/tajweed-v2/resolve/main/config.json"), ensure_ascii=False)[:6000])
print("vocab", json.dumps(j(H + "obadx/muaalem-model-v3_2/resolve/main/vocab.json"), ensure_ascii=False)[:5000])
import onnxruntime as ort
for p in sys.argv[1:]:
    s = ort.InferenceSession(p, providers=["CPUExecutionProvider"]); print(p, [(i.name, i.shape, i.type) for i in s.get_inputs()], [(i.name, i.shape) for i in s.get_outputs()], s.get_modelmeta().custom_metadata_map)
