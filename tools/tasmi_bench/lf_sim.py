#!/usr/bin/env python3
"""📱 **الجهاز أولاً والسحابة عند الشك** — قياسُ عدم الدونيّة مقابل البثّ السحابيّ الحاليّ (2026-12-23 · دراسة خفض كلفة Workers AI).

الذراعان على نوافذ المتابعة نفسِها (هندسةُ A المشحونة في `hop_sim.py`: قفزة 1.8ث):
- **A (الحاليّ):** كلُّ نافذةٍ تُرسل إلى السحابة ⇒ يحكم وكيلُ السحابة (whisper large-v3-turbo عبر whisper.cpp — النموذجُ نفسُه الذي في Workers AI).
- **L (المرشَّح):** النموذجُ المشحونُ على الجهاز (tiny q8) يفرّغ كلَّ نافذة؛ النافذةُ «مشكوكٌ فيها» إن لم تصحّ عنده كلُّ كلمةٍ تغطّيها،
  فتُرسل وحدها إلى السحابة ويُعتمد حكمُها؛ وغيرُها يُعتمد فيه حكمُ الجهاز (صحيحةٌ كلُّها). الكلفةُ = ثواني النوافذ المشكوك فيها فقط.
- **T (مرجع):** الجهازُ وحده بلا سحابة (كلفةٌ صفر).

القاعدةُ والعتبةُ كما في `hop_sim.py`: قاعدةُ الشاهدين نفسُها، وكشفُ L−A حدُّه الأدنى ≥ −3 نقاط، واتّهامٌ كاذبٌ L−A حدُّه الأعلى ≤ +1 نقطة.
بالبناء: اتّهامُ L الكاذبُ ⊆ اتّهام A (لا يُتّهم في L إلا ما اتّهمته السحابةُ في نافذةٍ شكّ فيها الجهاز)، فالسؤالُ الحقيقيّ هو الكشف والتوفير.
وكيلٌ لا المتابِعُ الحقيقيّ: توقيتُ الكلمات تناسبيّ بالحروف، وفكُّ ترميزٍ جشع؛ يقيس أثرَ الهندسة لا مطلقَ الدقّة.
"""
import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from hop_sim import SR, CliDecoder, billed, judge, load_wav, windows, word_times  # noqa: E402

ARMS = ("A", "L", "T")


def doubtful(words, times, win, hyp, scorer, margin=1):
    """هل في النافذة كلمةٌ مغطّاةٌ كلَّها لم تصحّ عند الجهاز؟ (نافذةٌ لا تغطّي كلمةً كاملة ⇒ لا شكَّ ولا إرسال)."""
    a, b = win
    n = len(words)
    idx = [i for i in range(n) if times[i][1] > times[i][0] and times[i][0] >= a - 0.05 and times[i][1] <= b + 0.05]
    if not idx:
        return False
    lo, hi = max(0, idx[0] - margin), min(n, idx[-1] + 1 + margin)
    res = scorer.score(words[lo:hi], hyp)["words"]
    return any(res[i - lo][1] != scorer.CORRECT for i in idx)


def arms_for(words, times, wins, local, cloud, scorer):
    flags = [doubtful(words, times, w, h, scorer) for w, h in zip(wins, local)]
    hyp_l = [c if f else l for f, l, c in zip(flags, local, cloud)]
    sec_all = sum(b - a for a, b in wins)
    sec_l = sum(b - a for (a, b), f in zip(wins, flags) if f)
    return {
        "A": {"verdict": judge(words, times, wins, cloud, scorer), "billed": sec_all, "calls": len(wins)},
        "L": {"verdict": judge(words, times, wins, hyp_l, scorer), "billed": sec_l, "calls": sum(flags)},
        "T": {"verdict": judge(words, times, wins, local, scorer), "billed": 0.0, "calls": 0},
    }


def measure_item(it, wav_path, dec_local, dec_cloud, scorer):
    audio = load_wav(wav_path)
    dur = len(audio) / SR
    words = it["refText"].split()
    skip = it["wordIndex"] if it["op"] == "OMIT" else None
    times = word_times(words, dur, skip)
    wins = [(a, min(b, dur)) for a, b in windows("A", dur)]
    local = [dec_local(wav_path, audio, a, b) for a, b in wins]
    cloud = [dec_cloud(wav_path, audio, a, b) for a, b in wins]
    res = arms_for(words, times, wins, local, cloud, scorer)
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
        for arm in ("L", "T"):
            b = [None if t[k] is None else float(t[k]) for t in table[arm]]
            d = [(y - x) if (x is not None and y is not None) else None for x, y in zip(a, b)]
            out[name][arm] = ci(b)
            out[name][arm + "-A"] = ci(d)
    out["billed_s"] = {a: sum(r["arms"][a]["billed"] for r in rows) for a in ARMS}
    out["calls"] = {a: sum(r["arms"][a]["calls"] for r in rows) for a in ARMS}
    base = out["billed_s"]["A"]
    out["saving_L"] = (1 - out["billed_s"]["L"] / base) if base else None
    return out


def verdict_text(agg, margin_det=0.03, margin_fa=0.01):
    d, f = agg["detect"].get("L-A"), agg["false_accuse"].get("L-A")
    if not d or not f:
        return "L: لا بنود كافية"
    ok = d[1] >= -margin_det and f[2] <= margin_fa
    s = agg.get("saving_L")
    return ("L: " + ("✅ عدمُ دونيّة" if ok else "⛔ لا يثبت عدمُ الدونيّة")
            + f" (كشف L−A {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}] · اتّهام كاذب L−A {f[0]:+.4f} [{f[1]:+.4f}, {f[2]:+.4f}]"
            + (f" · توفير ثواني السحابة {100 * s:.1f}٪" if s is not None else "") + ")")


def selftest():
    class FakeScorer:
        CORRECT = "CORRECT"

        @staticmethod
        def score(ref, hyp):
            return {"words": [(i, "CORRECT" if w in hyp.split() else "MISSED", None) for i, w in enumerate(ref)]}
    words = ["a", "b", "c", "d"]
    times = word_times(words, 8.0)
    wins = [(0.0, 5.0), (3.0, 8.0)]
    # الجهاز يرى النافذتين صحيحتين ⇒ لا إرسال، والسحابةُ كانت ستتّهم b: L يفوّت (هذا ما يقيسه الكشف)
    r = arms_for(words, times, wins, ["a b", "c d"], ["a c", "c d"], FakeScorer)
    assert r["L"]["calls"] == 0 and r["L"]["billed"] == 0.0
    assert r["A"]["verdict"][1][0] is True and r["L"]["verdict"][1][0] is False
    # الجهاز يشكّ في الأولى ⇒ تُرسل وحدها، وحكمُ السحابة يغلب
    r = arms_for(words, times, wins, ["a", "c d"], ["a c", "c d"], FakeScorer)
    assert r["L"]["calls"] == 1 and abs(r["L"]["billed"] - 5.0) < 1e-9
    assert r["L"]["verdict"][1][0] is True
    # الجهاز يشكّ والسحابة تصحّح ⇒ لا اتّهام (اتّهامُ L ⊆ اتّهام A)
    r = arms_for(words, times, wins, ["a", "c d"], ["a b", "c d"], FakeScorer)
    assert r["L"]["verdict"][1][0] is False and r["T"]["verdict"][1][0] is True
    sa, ca = billed("A", 60.0)
    print("selftest: ok  (A: %.2f ث/ث، %d نداء/د)" % (sa / 60, ca))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--set", default="clean", choices=["clean", "noisy"])
    ap.add_argument("--cli", default="bin/whisper-cli")
    ap.add_argument("--local-model", default=None)
    ap.add_argument("--cloud-model", default=None)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None)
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
        print(json.dumps(agg, ensure_ascii=False, indent=1))
        print(verdict_text(agg))
        if args.out:
            json.dump({"agg": agg, "verdict": verdict_text(agg), "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)
        return
    import scorer
    if not (args.local_model and args.cloud_model):
        raise SystemExit("⛔ --local-model و--cloud-model مطلوبان")
    plan = json.load(open(args.plan, encoding="utf-8"))["items"]
    wdir = os.path.join(HERE, "work", "g3r", args.set)
    items = [(it, os.path.join(wdir, it["id"] + ".wav")) for it in plan]
    items = [(it, p) for it, p in items if os.path.exists(p)]
    if args.limit:
        random.Random(1).shuffle(items)
        items = items[:args.limit]
    if not items:
        raise SystemExit(f"⛔ لا صوتَ في {wdir}")
    if args.shard:
        k, n = (int(x) for x in args.shard.split("/"))
        items = [x for i, x in enumerate(items) if i % n == k]
    dl = CliDecoder(args.cli, args.local_model, threads=args.threads)
    dc = CliDecoder(args.cli, args.cloud_model, threads=args.threads)
    rows = []
    for k, (it, p) in enumerate(items, 1):
        rows.append(measure_item(it, p, dl, dc, scorer))
        if k % 5 == 0:
            print(f"… {k}/{len(items)}", flush=True)
    agg = aggregate(rows)
    print(json.dumps(agg, ensure_ascii=False, indent=1))
    print(verdict_text(agg))
    out = args.out or os.path.join(HERE, "work", f"lf_sim_{args.set}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"agg": agg, "verdict": verdict_text(agg), "rows": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print("→", out)


if __name__ == "__main__":
    main()
