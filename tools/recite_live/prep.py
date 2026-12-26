#!/usr/bin/env python3
"""مقاطعُ الجولة الحيّة: تلاواتٌ حقيقية بخطأ معلوم الموضع، WAV بـ16 ك.هـ."""
import json, os, sys, wave, numpy as np, bench as B
out = sys.argv[2]; os.makedirs(out, exist_ok=True); os.makedirs("/tmp/ayat", exist_ok=True); info = {}; B.SUR.update(json.load(open(os.path.join(B.HERE, "surahs.json"), encoding="utf-8")))
for it in json.load(open(os.path.join(B.HERE, "items.json"), encoding="utf-8")):
    try: b, why = B.build(it, sys.argv[1], "/tmp/ayat")
    except Exception as e: b, why = None, str(e)[:80]
    if b is None: print("تخطّي", it["id"], why); continue
    x, marks = b; w = wave.open(f"{out}/{it['id']}.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); w.close(); info[it["id"]] = {"rw": it.get("rw") or "hafs", "dur": len(x) / 16000, "marks": marks}
# متعلّمون حقيقيّون (MuazAhmad7/Surah_Ikhlas-Labeled_Dataset · CC BY 4.0): الإخلاص كاملةً وضمّةُ «كفوا» متروكة، ثمّ الآيةُ الأخيرةُ صحيحةً بعد سكتة؛ ومصيبون للمقارنة
import subprocess, urllib.request as R
def ikh(n, t):
    v = R.urlopen(R.Request(f"https://huggingface.co/datasets/MuazAhmad7/Surah_Ikhlas-Labeled_Dataset/resolve/main/data/{n}{t}.wav", headers={"User-Agent": "curl/8"}), timeout=120).read()
    x = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], input=v, check=True, capture_output=True).stdout, np.int16).astype(np.float32) / 32768
    return x * (0.5 / max(1e-3, np.abs(x).max()))
def save(k, x, z): w = wave.open(f"{out}/{k}.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); w.close(); info[k] = {"rw": "hafs", "dur": len(x) / 16000, **z}
gap = lambda s: np.random.default_rng(1).normal(0, 0.0006, int(s * 16000)).astype(np.float32)
for i, t in (("35", "TTTF"),):
    save("ikh-" + i, np.concatenate([q for v in range(4) for q in (ikh(f"ID{i}V{v+1}", t[v]), gap(.6))] + [gap(5), ikh("ID3V4", "T"), gap(3)]), {})
for i in ("4",): save("ikh-ok-" + i, np.concatenate([q for v in range(4) for q in (ikh(f"ID{i}V{v+1}", "T"), gap(.6))]), {})
# المدارسة: آيةٌ من المتعلّم ثمّ يسكت فيقرأ صوتُ القارئ التي بعدها
for i in ("4", "21"): save("turns-" + i, np.concatenate([q for v in (0, 2) for q in (ikh(f"ID{i}V{v+1}", "T"), gap(16))]), {"turns": True})
# الفتحُ المتدرّج: قارئٌ من حفظه (النصُّ مخفيّ) أبدل كلمةً ثمّ سكت
for k in [k for k in ("subst_151", "warsh-subst_128") if k in info]:
    w = wave.open(f"{out}/{k}.wav"); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; e = info[k]["marks"][2][3]
    save("coach-" + k, np.concatenate([x[:int((e + 7) * 16000)], gap(32)]), {"eye": "HIDDEN", "rw": info[k]["rw"]})
json.dump(info, open(f"{out}/info.json", "w"), ensure_ascii=False); print(len(info))
