#!/usr/bin/env python3
"""💸 الشوط الثاني لخفض كلفة Workers AI (2026-12-23): ما لم يُقس بعد «الهاتف أولاً»، واجتماعُه معه.

الأذرعُ على البنود نفسِها، والمرجعُ A (البثّ السحابيّ الحاليّ: قفزة 1.8ث ونافذةٌ تُمدّ إلى 6ث):
- **W4:** النافذةُ تُمدّ إلى 4ث فقط (القفزةُ نفسُها).
- **V:** نافذةُ A بعد حذف الصمت على الجهاز قبل الإرسال (طاقةٌ بإطاراتِ 20مث وهامشِ 250مث). ⚠️ `vad_filter` في الخادم لا يوفّر:
  Workers AI يحاسب بطول الصوت المرسَل، فالتوفيرُ لا يكون إلا بالقصّ قبل الرفع.
- **Lt:** الهاتفُ أوّلاً بحكم الشوط الأوّل (الكلماتُ المغطّاةُ كلُّها بالزمن) — مرجعٌ مقترن.
- **L:** الهاتفُ أوّلاً بحكم التطبيق نفسِه (`LocalFirstGate`): كلُّ كلمةٍ مسموعةٍ تطابق، ولا فجوةَ ولا زيادة.
- **LWV:** الهاتفُ أوّلاً، والنافذةُ المشكوكُ فيها تُرسل بآخر 4ث منها مقصوصةَ الصمت.
- **T:** الجهازُ وحده.
العتبةُ نفسُها: كشفُ X−A حدُّه الأدنى ≥ −3 نقاط، واتّهامٌ كاذبٌ X−A حدُّه الأعلى ≤ +1 نقطة.
"""
import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from hop_sim import MAX_WINDOW_S, SR, CliDecoder, follow_span, judge, load_wav, windows, word_times  # noqa: E402
from lf_sim import doubtful  # noqa: E402

ARMS = ("A", "W4", "V", "Lt", "L", "LWV", "T")
OTHERS = [a for a in ARMS if a != "A"]


def gate_clean(words, times, win, hyp, scorer, margin=2):
    """مرآةُ `LocalFirstGate.clean` في التطبيق (أشدّ: أيُّ زيادةٍ شكّ). المرجعُ كلماتُ المصحف المتقاطعةُ مع النافذة ± [margin]."""
    a, b = win
    n = len(words)
    idx = [i for i in range(n) if times[i][1] > a - 0.05 and times[i][0] < b + 0.05]
    toks = [t for t in hyp.split() if scorer.norm(t)]
    if not idx or not toks:
        return False
    lo_r, hi_r = max(0, idx[0] - margin), min(n, idx[-1] + 1 + margin)
    ref = words[lo_r:hi_r]
    r = scorer.score(ref, hyp)
    if r["additions"]:
        return False
    v = r["words"]
    cor = [i for i, w in enumerate(v) if w[1] == scorer.CORRECT]
    if len(cor) < 2:
        return False
    if any(v[i][1] != scorer.CORRECT and scorer.norm(ref[i]) for i in range(cor[0], cor[-1] + 1)):
        return False
    return len(cor) >= len(toks)


def windows_min(dur, min_s, hop=1.8, window=3.6, overlap=2.0):
    """كـ`hop_sim.windows("A")` لكن بتمديدٍ إلى [min_s] بدل 6ث."""
    def cmf(frm, to, floor):
        if to - frm >= min_s:
            return frm
        cand = to - min_s
        return cand if cand >= floor - 1e-9 else None
    out, total, last_end = [], 0.0, 0.0
    while total + hop <= dur + 1e-9:
        total += hop
        sp = follow_span(total, last_end, total, window, overlap)
        last_end = total
        if sp is None:
            continue
        frm = cmf(sp[0], sp[1], max(0.0, total - MAX_WINDOW_S))
        out.append((sp[0] if frm is None else frm, sp[1]))
    if last_end < dur - 0.3:
        sp = follow_span(dur, last_end, dur, window, overlap)
        if sp:
            frm = cmf(sp[0], sp[1], max(0.0, dur - MAX_WINDOW_S))
            out.append((sp[0] if frm is None else frm, sp[1]))
    return [(a, min(b, dur)) for a, b in out]


def vad_trim(seg, frame=320, pad_s=0.25, rel=0.15, floor=0.004):
    """حذفُ الصمت بالطاقة: يُبقى ما فوق max(floor, rel × المئين95) مع هامش [pad_s]. يعيد (المقطع، ثوانيه)."""
    import numpy as np
    n = len(seg) // frame
    if n == 0:
        return seg, len(seg) / SR
    rms = np.sqrt((seg[:n * frame].reshape(n, frame) ** 2).mean(axis=1) + 1e-12)
    thr = max(floor, rel * float(np.percentile(rms, 95)))
    voiced = rms >= thr
    pad = int(pad_s * SR / frame)
    keep = np.zeros(n, dtype=bool)
    for i in np.flatnonzero(voiced):
        keep[max(0, i - pad):min(n, i + pad + 1)] = True
    if not keep.any():
        return seg[:0], 0.0
    parts = [seg[i * frame:(i + 1) * frame] for i in np.flatnonzero(keep)]
    out = np.concatenate(parts)
    return out, len(out) / SR


class ArrDecoder(CliDecoder):
    """whisper-cli على مصفوفةٍ معطاة (مقصوصةِ الصمت)، مخبّأٌ بالمفتاح."""

    def __call__(self, wav_path, audio, a, b):
        return self.arr(hashlib.md5(f"{wav_path}|{a:.3f}|{b:.3f}".encode()).hexdigest(), audio[int(a * SR):int(b * SR)])

    def arr(self, key, seg):
        if key in self.cache:
            return self.cache[key]
        if len(seg) < SR // 4:
            self.cache[key] = ""
            return ""
        import numpy as np
        import soundfile as sf
        with tempfile.TemporaryDirectory() as td:
            f = os.path.join(td, "w.wav")
            sf.write(f, seg.astype(np.float32), SR, subtype="PCM_16")
            r = subprocess.run([self.cli, "-m", self.model, "-f", f, "-l", self.lang, "-t", str(self.threads),
                                "-bo", "1", "-bs", "1", "-nt", "-np"] + self.flags, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300)  # هلوسةٌ ببايتٍ مبتور لا تُسقط الشظيّة
            if r.returncode != 0:
                raise RuntimeError(f"whisper-cli rc={r.returncode}: {r.stderr[-200:]}")
            text = " ".join(r.stdout.split())
        self.cache[key] = text
        return text


def measure_item(it, wav_path, dl, dc, scorer):
    audio = load_wav(wav_path)
    dur = len(audio) / SR
    words = it["refText"].split()
    skip = it["wordIndex"] if it["op"] == "OMIT" else None
    times = word_times(words, dur, skip)
    wa = [(a, min(b, dur)) for a, b in windows("A", dur)]
    local = [dl(wav_path, audio, a, b) for a, b in wa]
    cloud = [dc(wav_path, audio, a, b) for a, b in wa]
    flags_t = [doubtful(words, times, w, h, scorer) for w, h in zip(wa, local)]
    flags = [not gate_clean(words, times, w, h, scorer) for w, h in zip(wa, local)]
    res = {}
    res["A"] = {"verdict": judge(words, times, wa, cloud, scorer), "billed": sum(b - a for a, b in wa)}
    w4 = windows_min(dur, 4.0)
    h4 = [dc(wav_path, audio, a, b) for a, b in w4]
    res["W4"] = {"verdict": judge(words, times, w4, h4, scorer), "billed": sum(b - a for a, b in w4)}
    hv, sv = [], 0.0
    for a, b in wa:
        seg, s = vad_trim(audio[int(a * SR):int(b * SR)])
        hv.append(dc.arr(hashlib.md5(f"{wav_path}|V|{a:.3f}|{b:.3f}".encode()).hexdigest(), seg))
        sv += s
    res["V"] = {"verdict": judge(words, times, wa, hv, scorer), "billed": sv}
    hlt = [c if f else l for f, l, c in zip(flags_t, local, cloud)]
    res["Lt"] = {"verdict": judge(words, times, wa, hlt, scorer), "billed": sum(b - a for (a, b), f in zip(wa, flags_t) if f)}
    hl = [c if f else l for f, l, c in zip(flags, local, cloud)]
    res["L"] = {"verdict": judge(words, times, wa, hl, scorer), "billed": sum(b - a for (a, b), f in zip(wa, flags) if f)}
    spans, hyps, s_lwv = [], [], 0.0
    for (a, b), f, l in zip(wa, flags, local):
        if not f:
            spans.append((a, b)); hyps.append(l); continue
        a4 = max(a, b - 4.0)
        seg, s = vad_trim(audio[int(a4 * SR):int(b * SR)])
        hyps.append(dc.arr(hashlib.md5(f"{wav_path}|LWV|{a4:.3f}|{b:.3f}".encode()).hexdigest(), seg))
        spans.append((a4, b)); s_lwv += s
    res["LWV"] = {"verdict": judge(words, times, spans, hyps, scorer), "billed": s_lwv}
    res["T"] = {"verdict": judge(words, times, wa, local, scorer), "billed": 0.0}
    return {"id": it["id"], "op": it["op"], "target": it["wordIndex"], "n": len(words), "skip": skip, "dur": dur, "arms": res}


def aggregate(rows, seed=7, boot=2000):
    def per_item(r, arm):
        v, t = r["arms"][arm]["verdict"], r["target"]
        det = v[t][0] if 0 <= t < len(v) else None
        others = [x[0] for i, x in enumerate(v) if abs(i - t) > 1 and x[0] is not None and i != r["skip"]]
        return det, (sum(others) / len(others) if others else None)
    table = {a: [per_item(r, a) for r in rows] for a in ARMS}
    rng = random.Random(seed)

    def ci(xs):
        xs = [x for x in xs if x is not None]
        if not xs:
            return None
        ms = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(boot))
        return sum(xs) / len(xs), ms[int(0.025 * boot)], ms[int(0.975 * boot)]

    out = {"n": len(rows)}
    for k, name in ((0, "detect"), (1, "false_accuse")):
        a = [None if t[k] is None else float(t[k]) for t in table["A"]]
        out[name] = {"A": ci(a)}
        for arm in OTHERS:
            b = [None if t[k] is None else float(t[k]) for t in table[arm]]
            d = [(y - x) if (x is not None and y is not None) else None for x, y in zip(a, b)]
            out[name][arm] = ci(b)
            out[name][arm + "-A"] = ci(d)
    out["billed_s"] = {a: sum(r["arms"][a]["billed"] for r in rows) for a in ARMS}
    base = out["billed_s"]["A"]
    out["saving"] = {a: (1 - out["billed_s"][a] / base) if base else None for a in OTHERS}
    return out


def verdict_text(agg, margin_det=0.03, margin_fa=0.01):
    parts = []
    for arm in OTHERS:
        d, f = agg["detect"].get(arm + "-A"), agg["false_accuse"].get(arm + "-A")
        if not d or not f:
            parts.append(f"{arm}: لا بنود"); continue
        ok = d[1] >= -margin_det and f[2] <= margin_fa
        parts.append(f"{arm}: {'✅' if ok else '⛔'} كشف {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}] · اتّهام {f[0]:+.4f} [{f[1]:+.4f}, {f[2]:+.4f}] · توفير {100 * agg['saving'][arm]:.1f}٪")
    return " | ".join(parts)


def selftest():
    import numpy as np
    class FS:
        CORRECT = "CORRECT"
        @staticmethod
        def norm(w): return w
        @staticmethod
        def score(ref, hyp):
            h = hyp.split(); return {"words": [(i, "CORRECT" if w in h else "MISSED", None) for i, w in enumerate(ref)], "additions": [x for x in h if x not in ref]}
    ws = ["a", "b", "c", "d"]; tm = word_times(ws, 8.0)
    assert gate_clean(ws, tm, (0.0, 8.0), "a b c d", FS)
    assert not gate_clean(ws, tm, (0.0, 8.0), "a b d", FS)          # فجوة
    assert not gate_clean(ws, tm, (0.0, 8.0), "a b c x", FS)        # طرفٌ خاطئ
    w4 = windows_min(60.0, 4.0)
    assert all(b - a <= 6.0 + 1e-6 for a, b in w4[3:])
    s4 = sum(b - a for a, b in w4); s6 = sum(b - a for a, b in windows("A", 60.0))
    assert s4 < s6, (s4, s6)
    sil = np.zeros(SR, dtype=np.float32); tone = (0.2 * np.sin(np.arange(SR) * 0.05)).astype(np.float32)
    seg, s = vad_trim(np.concatenate([sil, tone, sil]))
    assert 1.0 <= s <= 1.6, s
    print("selftest: ok  (A %.1f ث/د · W4 %.1f ث/د · V يقصّ الصمت)" % (s6, s4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--set", default="clean", choices=["clean", "noisy"])
    ap.add_argument("--cli", default="bin/whisper-cli")
    ap.add_argument("--local-model")
    ap.add_argument("--cloud-model")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None)
    ap.add_argument("--sub", default=None, help="j/m: جزءٌ من الشظيّة نفسِها (لإعادة شظيّةٍ تجاوزت المهلة مقسّمةً)")
    ap.add_argument("--merge", nargs="+", default=None)
    ap.add_argument("--plan", default=os.path.join(HERE, "inject_plan_riwaya.json"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.merge:
        rows = []
        for f in args.merge:
            rows += json.load(open(f, encoding="utf-8"))["rows"]
        agg = aggregate(rows)
        print(json.dumps(agg, ensure_ascii=False, indent=1)); print(verdict_text(agg))
        if args.out:
            json.dump({"agg": agg, "verdict": verdict_text(agg), "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)
        return
    import scorer
    plan = json.load(open(args.plan, encoding="utf-8"))["items"]
    wdir = os.path.join(HERE, "work", "g3r", args.set)
    items = [(it, os.path.join(wdir, it["id"] + ".wav")) for it in plan]
    items = [(it, p) for it, p in items if os.path.exists(p)]
    if args.limit:
        random.Random(1).shuffle(items); items = items[:args.limit]
    if args.shard:
        k, n = (int(x) for x in args.shard.split("/"))
        items = [x for i, x in enumerate(items) if i % n == k]
    if args.sub:
        j, m = (int(x) for x in args.sub.split("/"))
        items = [x for i, x in enumerate(items) if i % m == j]
    dl = ArrDecoder(args.cli, args.local_model, threads=args.threads)
    dc = ArrDecoder(args.cli, args.cloud_model, threads=args.threads)
    rows = []
    for k, (it, p) in enumerate(items, 1):
        rows.append(measure_item(it, p, dl, dc, scorer))
        print(f"… {k}/{len(items)}", flush=True)
    agg = aggregate(rows)
    print(verdict_text(agg))
    out = args.out or os.path.join(HERE, "work", f"lf2_{args.set}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"agg": agg, "verdict": verdict_text(agg), "rows": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
