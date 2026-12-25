#!/usr/bin/env python3
"""مقاطعُ رواية واحدة لميكروفون المحاكي: micprep.py <align> <out> <riwaya>. تلاواتٌ حقيقيةٌ لقرّاء مختلفين، والخطأُ معلومُ الموضع."""
import copy, json, os, sys, wave, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recite_live")); import bench as B
import prepikh
AL, out, rw = sys.argv[1:4]; W2 = len(sys.argv) > 4; os.makedirs(out, exist_ok=True); os.makedirs("/tmp/ayat", exist_ok=True); info = {}
gap = lambda s: np.random.default_rng(1).normal(0, 0.0006, int(s * 16000)).astype(np.float32)


def save(k, x, **z):
    w = wave.open(f"{out}/{k}.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()); w.close()
    info[k] = {"rw": rw, "dur": len(x) / 16000, **z}


def make(it):
    try: b, why = B.build(it, AL, "/tmp/ayat")
    except Exception as e: b, why = None, str(e)[:90]
    if b is None: print("تخطّي", it["id"], why, flush=True)
    return b


need = {"clean": 2, "subst": 3, "omit": 2, "skip": 1, "twin": 1, "cross": 1}; got = {k: 0 for k in need}; first = None; seen = {}
items = [i for i in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mic_items.json"), encoding="utf-8")) if (i.get("rw") or "hafs") == rw]
for it in items:
    k = it["kind"]
    if got.get(k, 9) >= need.get(k, 0): continue
    seen[k] = seen.get(k, 0) + 1
    if W2 and seen[k] <= need[k] + (k == "clean"): continue   # الموجةُ الثانية: مقاطعُ غيرُ الأولى
    b = make(it)
    if b is None: continue
    x, m = b; got[k] += 1; save(it["id"], x, kind=k, marks=m, flat=it.get("flat"), word=it.get("word"), ref=it.get("ref"), alt=it.get("alt"))
    if k == "clean" and first is None and it["segs"][0][2] >= 6: first = (it, x, m)
if first:   # الرجوعُ والسكوتُ في قراءةٍ سليمة: لا تنبيهَ منتظر
    it, x, m = first; r = copy.deepcopy(it); s = r["segs"][0]
    for f in ("segs", "src", "nb", "txt"):
        if f in r: r[f].insert(1, copy.deepcopy(r[f][0]))
    r["segs"][1] = [s[0], s[2] - 4, s[2]]; r["id"] = f"{rw}-return"; b = make(r)
    if b: save(r["id"], b[0], kind="return", marks=b[1])
    e = int(m[0][4] * 16000); save(f"{rw}-pause", np.concatenate([x[:e], gap(7), x[e:]]), kind="pause", marks=m)
    if W2:   # يُوقَف عند الكلمة فيسكت ثمّ يعيد الآيةَ من قبلها صحيحةً: البطاقةُ تزول ويُثنى عليه
        it = next(i for i in reversed(items) if i["kind"] == "subst"); r = copy.deepcopy(it); a = r["segs"][-1]; w = it["word"]
        for f in ("segs", "src", "nb", "txt"):
            if f in r: r[f] = r[f][:-1] + [copy.deepcopy(r[f][-1])] * 2
        r["segs"][-2] = [a[0], a[1], min(a[1] + 3, a[2])]; r["segs"][-1] = [a[0], max(0, w - 2), a[2]]; r["id"] = f"{rw}-repair"; b = make(r)
        if b: x, m = b; e = int(m[-2][4] * 16000); save(r["id"], np.concatenate([x[:e], gap(6), x[e:]]), kind="repair", marks=m, ref=it.get("ref"), alt=it.get("alt"))
if rw == "hafs" and not W2: prepikh.add(save, gap)
json.dump(info, open(f"{out}/info.json", "w"), ensure_ascii=False); print(len(info), got)
