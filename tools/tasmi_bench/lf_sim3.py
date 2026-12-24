#!/usr/bin/env python3
"""💸 الشوط الثالث (2026-12-24): حكمُ «الهاتف أوّلاً» المتسامحُ في الطرف الأيسر وحده (Lr) مقابل الصارم (L) والحاليّ (A).

الطرفُ الأيسر من النافذة سمعته النوافذُ السابقةُ في وسطها (التداخلُ ≥ 2ث)، فشذرةٌ هناك لا تستحقّ نداءً سحابيّاً؛ والطرفُ الأيمن
(أحدثُ كلمة) يبقى صارماً لأنّ كلمةً قبل وقفةٍ قد لا تصير في وسط نافذةٍ أبداً. ورش وقالون (g3r)، والصفوفُ تحمل الرواية.
"""
import argparse, hashlib, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from hop_sim import SR, judge, load_wav, windows, word_times  # noqa: E402
from lf_sim import doubtful  # noqa: E402
from lf_sim2 import ArrDecoder, gate_clean  # noqa: E402

ARMS = ("A", "L", "Lr", "Lt", "T")
OTHERS = [a for a in ARMS if a != "A"]
MAX_LEFT_EXTRA = 2


def gate_left(words, times, win, hyp, scorer, margin=2):
    """مرآةُ `LocalFirstGate.clean` المتسامح يساراً: كلماتٌ مسموعةٌ غيرُ مطابِقةٍ (≤2) مسموحةٌ قبل أوّل مطابَقةٍ فقط، والوسطُ والطرفُ الأيمن صارمان."""
    a, b = win
    n = len(words)
    idx = [i for i in range(n) if times[i][1] > a - 0.05 and times[i][0] < b + 0.05]
    toks = [t for t in hyp.split() if scorer.norm(t)]
    if not idx or not toks:
        return False
    lo_r, hi_r = max(0, idx[0] - margin), min(n, idx[-1] + 1 + margin)
    ref = words[lo_r:hi_r]
    r = scorer.score(ref, hyp)
    v = r["words"]
    cor = [i for i, w in enumerate(v) if w[1] == scorer.CORRECT]
    if len(cor) < 2:
        return False
    if any(v[i][1] != scorer.CORRECT and scorer.norm(ref[i]) for i in range(cor[0], cor[-1] + 1)):
        return False
    hx = r.get("hyp_idx")
    if isinstance(hx, dict):
        matched = {hx[i] for i in cor if i in hx}
    else:
        matched = {hx[i] for i in cor if hx is not None and i < len(hx) and hx[i] is not None}
    if not matched:
        return False
    fm = min(matched)
    unmatched = [j for j in range(len(toks)) if j not in matched]
    return all(j < fm for j in unmatched) and len(unmatched) <= MAX_LEFT_EXTRA


def measure_item(it, wav_path, dl, dc, scorer):
    audio = load_wav(wav_path); dur = len(audio) / SR
    words = it["refText"].split()
    skip = it["wordIndex"] if it["op"] == "OMIT" else None
    times = word_times(words, dur, skip)
    wa = [(a, min(b, dur)) for a, b in windows("A", dur)]
    local = [dl(wav_path, audio, a, b) for a, b in wa]
    cloud = [dc(wav_path, audio, a, b) for a, b in wa]
    sec = [b - a for a, b in wa]
    res = {"A": {"verdict": judge(words, times, wa, cloud, scorer), "billed": sum(sec)},
           "T": {"verdict": judge(words, times, wa, local, scorer), "billed": 0.0}}
    for arm, flags in (("Lt", [doubtful(words, times, w, h, scorer) for w, h in zip(wa, local)]),
                       ("L", [not gate_clean(words, times, w, h, scorer) for w, h in zip(wa, local)]),
                       ("Lr", [not gate_left(words, times, w, h, scorer) for w, h in zip(wa, local)])):
        hyp = [c if f else l for f, l, c in zip(flags, local, cloud)]
        res[arm] = {"verdict": judge(words, times, wa, hyp, scorer), "billed": sum(s for s, f in zip(sec, flags) if f)}
    return {"id": it["id"], "riwaya": it.get("riwaya"), "op": it["op"], "target": it["wordIndex"], "n": len(words), "skip": skip, "dur": dur, "arms": res}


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
        if not xs: return None
        ms = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(boot))
        return sum(xs) / len(xs), ms[int(0.025 * boot)], ms[int(0.975 * boot)]
    out = {"n": len(rows)}
    for k, name in ((0, "detect"), (1, "false_accuse")):
        a = [None if t[k] is None else float(t[k]) for t in table["A"]]
        out[name] = {"A": ci(a)}
        for arm in OTHERS:
            b = [None if t[k] is None else float(t[k]) for t in table[arm]]
            out[name][arm] = ci(b)
            out[name][arm + "-A"] = ci([(y - x) if (x is not None and y is not None) else None for x, y in zip(a, b)])
    out["billed_s"] = {a: sum(r["arms"][a]["billed"] for r in rows) for a in ARMS}
    base = out["billed_s"]["A"]
    out["saving"] = {a: (1 - out["billed_s"][a] / base) if base else None for a in OTHERS}
    return out


def verdict_text(agg, md=0.03, mf=0.01):
    parts = []
    for arm in OTHERS:
        d, f = agg["detect"].get(arm + "-A"), agg["false_accuse"].get(arm + "-A")
        if not d or not f: parts.append(f"{arm}: لا بنود"); continue
        ok = d[1] >= -md and f[2] <= mf
        parts.append(f"{arm}: {'✅' if ok else '⛔'} كشف {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}] · اتّهام {f[0]:+.4f} [{f[1]:+.4f}, {f[2]:+.4f}] · توفير {100 * agg['saving'][arm]:.1f}٪")
    return " | ".join(parts)


def selftest():
    class FS:
        CORRECT = "CORRECT"
        @staticmethod
        def norm(w): return w
        @staticmethod
        def score(ref, hyp):
            h = hyp.split(); idx = {}
            out = []
            for i, w in enumerate(ref):
                if w in h: idx[i] = h.index(w); out.append((i, "CORRECT", w))
                else: out.append((i, "MISSED", None))
            return {"words": out, "additions": [x for x in h if x not in ref], "hyp_idx": idx}
    ws = ["a", "b", "c", "d"]; tm = word_times(ws, 8.0)
    assert gate_left(ws, tm, (0.0, 8.0), "x b c d", FS)       # شذرةٌ يساراً
    assert not gate_left(ws, tm, (0.0, 8.0), "a b c x", FS)   # طرفٌ أيمن خاطئ
    assert not gate_left(ws, tm, (0.0, 8.0), "a b d", FS)     # فجوة
    print("selftest: ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--set", default="clean", choices=["clean", "noisy"])
    ap.add_argument("--cli", default="bin/whisper-cli"); ap.add_argument("--local-model"); ap.add_argument("--cloud-model")
    ap.add_argument("--threads", type=int, default=4); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--skip", type=int, default=0)
    ap.add_argument("--shard", default=None); ap.add_argument("--sub", default=None); ap.add_argument("--merge", nargs="+", default=None)
    ap.add_argument("--plan", default=os.path.join(HERE, "inject_plan_riwaya.json")); ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.selftest: return selftest()
    if args.merge:
        rows = []
        for f in args.merge: rows += json.load(open(f, encoding="utf-8"))["rows"]
        agg = aggregate(rows); print(verdict_text(agg))
        for rw in ("warsh", "qalun"):
            sub = [r for r in rows if r.get("riwaya") == rw]
            if sub: agg[rw] = aggregate(sub); print(rw, verdict_text(agg[rw]))
        if args.out: json.dump({"agg": agg, "verdict": verdict_text(agg), "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)
        return
    import scorer
    plan = json.load(open(args.plan, encoding="utf-8"))["items"]
    wdir = os.path.join(HERE, "work", "g3r", args.set)
    items = [(it, os.path.join(wdir, it["id"] + ".wav")) for it in plan]
    items = [(it, p) for it, p in items if os.path.exists(p)]
    if args.limit: random.Random(1).shuffle(items); items = items[args.skip:args.skip + args.limit]
    if args.shard:
        k, n = (int(x) for x in args.shard.split("/")); items = [x for i, x in enumerate(items) if i % n == k]
    if args.sub:
        j, m = (int(x) for x in args.sub.split("/")); items = [x for i, x in enumerate(items) if i % m == j]
    dl = ArrDecoder(args.cli, args.local_model, threads=args.threads); dc = ArrDecoder(args.cli, args.cloud_model, threads=args.threads)
    rows = []
    for k, (it, p) in enumerate(items, 1):
        rows.append(measure_item(it, p, dl, dc, scorer)); print(f"… {k}/{len(items)}", flush=True)
    out = args.out or os.path.join(HERE, "work", f"lf3_{args.set}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"agg": aggregate(rows), "rows": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
