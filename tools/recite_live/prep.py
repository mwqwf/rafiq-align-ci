#!/usr/bin/env python3
"""مقاطعُ الجولة الحيّة: تلاواتٌ حقيقية بخطأ معلوم الموضع، WAV بـ16 ك.هـ."""
import json, os, sys, wave, numpy as np, bench as B
out = sys.argv[2]; os.makedirs(out, exist_ok=True); os.makedirs("/tmp/ayat", exist_ok=True); info = {}
for it in json.load(open(os.path.join(B.HERE, "items.json"), encoding="utf-8")):
    try: b, why = B.build(it, sys.argv[1], "/tmp/ayat")
    except Exception as e: b, why = None, str(e)[:80]
    if b is None: print("تخطّي", it["id"], why); continue
    x, marks = b; w = wave.open(f"{out}/{it['id']}.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); w.close(); info[it["id"]] = {"rw": it.get("rw") or "hafs", "dur": len(x) / 16000, "marks": marks}
json.dump(info, open(f"{out}/info.json", "w"), ensure_ascii=False); print(len(info))
