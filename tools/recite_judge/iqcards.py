#!/usr/bin/env python3
"""بطاقاتُ مصادرَ مفتوحةٍ مرشّحة: الرخصةُ والملفاتُ وعيّنةُ الأعمدة. قراءةٌ فقط."""
import json, urllib.request as R, os
H = "https://huggingface.co/"; O = "ops/out/recite_iq/cards/"; os.makedirs(O, exist_ok=True)
def g(u):
    try: return R.urlopen(R.Request(u, headers={"User-Agent": "curl/8"}), timeout=60).read()
    except Exception as e: return ("ERR " + str(e)).encode()
for m in ["datasets/nurlingo/quran-recitation-events","datasets/nurlingo/quran-recitation-detect-split","datasets/eyadnnasr/walaw-aya-tajweed-dataset","datasets/tarteel-ai/tlog","datasets/RetaSy/quranic_audio_dataset","datasets/obadx/qdat_bench","datasets/obadx/ood_muaalem_test","datasets/Elbakrin/quran-recitation-contributions","datasets/Luxbg/quran-muaalem-aligned","datasets/omar-abu-hfs-siraj/tasmee3-muaalem-findings","datasets/AliEldeen/muaalem-noon-ikhfaa-izhar-modified","datasets/moukal/warsh-recitation-dataset","datasets/Quran-Lab/quran-tajweed-benchmark","datasets/sobolev210/quran-recitation-errors-test","Abddar/muaalem-v3-2-int8-android-onnx","uabbas79/quran-phoneme-w2v-bert","tryzahid/rawaan-tajweed-v2","AiArtifisens/michkat-tajweed-v1","mostafanewir70/quran-recitation-ctc-onnx","obadx/muaalem-model-v3_1","obadx/muaalem-model-v3_2","Hisnlabs/tajweed-v2","safisaf5/salam-hafs"]:
    a = "api/" + m if m.startswith("datasets/") else "api/models/" + m
    try: d = json.loads(g(H + a + "?blobs=true"))
    except Exception: d = {}
    f = [(s["rfilename"], s.get("size")) for s in d.get("siblings", [])]
    s = f"{m} {[t for t in d.get('tags', []) if t.startswith(('license','size'))]} {d.get('lastModified','')[:10]} used={d.get('usedStorage')}\n{f[:30]}\n"
    if m.startswith("datasets/"):
        s += g(f"https://datasets-server.huggingface.co/first-rows?dataset={m[9:].replace('/','%2F')}&config=default&split=train").decode()[:3500] + "\n"
    s += g(f"{H}{m}/resolve/main/README.md").decode("utf8", "replace")[:9000]
    open(O + m.replace("/", "__") + ".txt", "w", encoding="utf8").write(s); print(m, len(s))
for f in ("imam.py", "inference.py", "warsh.py", "config.json", "modeling.py"): open(O + "tv2_" + f + ".txt", "wb").write(g(H + "Hisnlabs/tajweed-v2/resolve/main/" + f))
