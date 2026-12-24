#!/usr/bin/env python3
"""⏸️ (2026-12-24) كم يوفّر ضغطُ الوقفات الطويلة قبل رفع «الرأي الثاني» في التسميع الطويل (أجزاء 24ث)؟
الدفعُ بطول الصوت المرفوع؛ والوقفةُ (> 0.8ث تحت عتبة الطاقة) تُضغط إلى 0.3ث، فتبقى الحدودُ بين الكلمات ويُستعاد الزمنُ بخريطة.
يقيس: نسبةَ الثواني المحذوفة نظيفاً ومضجّجاً (SNR 10)، واتّفاقَ تفريغ large-v3-turbo قبل الضغط وبعده (مسافةُ كلماتٍ منسوبة).
"""
import argparse, json, os, sys, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "alignment"))
import numpy as np, soundfile as sf
SR, FRAME = 16000, 320
CHUNK, PAUSE, KEEP = 24, 0.8, 0.3


def collapse(x, rel=0.15, floor=0.004):
    n = len(x) // FRAME
    if n == 0: return x
    rms = np.sqrt((x[:n * FRAME].reshape(n, FRAME) ** 2).mean(axis=1) + 1e-12)
    voiced = rms >= max(floor, rel * float(np.percentile(rms, 95)))
    out, i, minf, keepf = [], 0, int(PAUSE * SR / FRAME), int(KEEP * SR / FRAME)
    while i < n:
        j = i
        while j < n and voiced[j] == voiced[i]: j += 1
        seg = x[i * FRAME:j * FRAME]
        if not voiced[i] and (j - i) > minf:
            h = keepf // 2; seg = np.concatenate([x[i * FRAME:(i + h) * FRAME], x[(j - h) * FRAME:j * FRAME]])
        out.append(seg); i = j
    out.append(x[n * FRAME:])
    return np.concatenate(out)


def wdist(a, b):
    a, b = a.split(), b.split()
    if not a and not b: return 0.0
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
        prev = cur
    return prev[-1] / max(len(a), len(b))


def transcribe(cli, model, x):
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "c.wav"); sf.write(f, x, SR, subtype="PCM_16")
        r = subprocess.run([cli, "-m", model, "-f", f, "-l", "ar", "-t", "4", "-bo", "1", "-bs", "1", "-nt", "-np"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        return " ".join(r.stdout.split())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cli"); ap.add_argument("--model"); ap.add_argument("--per", type=int, default=10)
    ap.add_argument("--chunks", type=int, default=5); ap.add_argument("--decode", type=int, default=3); ap.add_argument("--out")
    a = ap.parse_args()
    import augment as ag
    from inject_riwaya_local import surah_wav
    from common import FFMPEG
    plan = json.load(open(os.path.join(HERE, "inject_plan_riwaya_x4.json"), encoding="utf-8"))["items"]
    seen, rows = {}, []
    for it in plan:
        k = (it["riwaya"], it["surah"])
        if k in seen or sum(1 for r in seen if r[0] == it["riwaya"]) >= a.per: continue
        seen[k] = it["url"]
    rng = np.random.default_rng(7)
    for (rw, su), url in seen.items():
        p = surah_wav(rw, su, url, FFMPEG)
        if not p: continue
        x = sf.read(p, dtype="float32")[0]
        for c in range(min(a.chunks, len(x) // (CHUNK * SR))):
            seg = x[c * CHUNK * SR:(c + 1) * CHUNK * SR]
            noisy = ag.mix_at_snr(seg, ag.pink_noise(len(seg), rng), 10.0).astype(np.float32)
            cc, cn = collapse(seg), collapse(noisy)
            row = {"riwaya": rw, "surah": su, "chunk": c, "save_clean": 1 - len(cc) / len(seg), "save_noisy": 1 - len(cn) / len(noisy)}
            if c < a.decode and a.cli:
                t0, t1 = transcribe(a.cli, a.model, seg), transcribe(a.cli, a.model, cc)
                row.update(dist=wdist(t0, t1), words=len(t0.split()))
            rows.append(row); print(row, flush=True)
    def mean(k, rr): v = [r[k] for r in rr if k in r]; return sum(v) / len(v) if v else None
    lines = [f"أجزاء {len(rows)} · سور {len(seen)}"]
    for rw in ("warsh", "qalun"):
        rr = [r for r in rows if r["riwaya"] == rw]
        lines.append(f"{rw}: توفير نظيف {100 * (mean('save_clean', rr) or 0):.1f}٪ · مضجّج {100 * (mean('save_noisy', rr) or 0):.1f}٪ · "
                     f"اختلافُ التفريغ {100 * (mean('dist', rr) or 0):.1f}٪ على {sum(1 for r in rr if 'dist' in r)} جزءاً")
    print("\n".join(lines))
    if a.out:
        json.dump(rows, open(a.out + ".json", "w", encoding="utf-8"), ensure_ascii=False)
        open(a.out + ".txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
