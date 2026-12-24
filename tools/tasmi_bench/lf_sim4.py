#!/usr/bin/env python3
"""💸 الشوط الرابع (2026-12-24): بوّابةُ #1409 (G2: تعفو الطرفَ المبتور وترفض القفز) مقابل Lr (#1408)، بالنموذج المشحون tiny
والأكبر base، وتسريعُ الصوت قبل السحابة (S: ×1.25 بلا تغيير طبقة، فتُدفع ثوانٍ أقلّ)، في حفص (g3) وورش وقالون (g3r).
"""
import argparse, json, os, random, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from hop_sim import SR, judge, load_wav, windows, word_times  # noqa: E402
from lf_sim2 import ArrDecoder  # noqa: E402
from lf_sim3 import gate_left  # noqa: E402

ARMS = ("A", "Lr", "G2", "Lrb", "G2b", "Tb", "S", "G2bS")
OTHERS = [a for a in ARMS if a != "A"]
TEMPO = 1.25
BACK, AHEAD, MIN_HITS = 16, 10, 2


def _hit(sc, forms, x):
    return forms is not None and any(f == x or sc._matches(f, x, sc.DEFAULT) for f in forms)


def _run(sc, h, r, i, s):
    while i < len(h) and s < len(r):
        if _hit(sc, r[s], h[i]): i += 1; s += 1
        elif i + 1 < len(h) and _hit(sc, r[s], h[i] + h[i + 1]): i += 2; s += 1
        elif s + 1 < len(r) and any(h[i].startswith(q) and _hit(sc, r[s + 1], h[i][len(q):]) for q in r[s]): i += 1; s += 2
        else: break
    return i, s


def _head_cut(sc, prev, x):
    return prev is None or len(x) <= 2 or any(p.endswith(x[-min(2, len(x) - 1):]) or sc._edit(p, x) <= 1 for p in prev)


def _tail_cut(sc, r, k, x):
    pre = x[:max(1, min(3, len(x) - 1))]
    return any(p.startswith(pre) or sc._edit(p, x) <= 1 for q in range(max(0, k - 1), min(len(r) - 1, k + 1) + 1) for p in r[q])


def gate2(words, times, win, hyp, sc):
    """مرآةُ `LocalFirstGate.clean` في #1409: وصلٌ متّصلٌ من المرجع، يُعفى طرفٌ مبتورٌ وحدَه، ولا يبدأ بعد الموضع."""
    a, b = win; n = len(words)
    started = [i for i in range(n) if times[i][0] < b]
    cur = started[-1] if started else 0
    lo, hi = max(0, cur - BACK), min(n, cur + AHEAD + 1)
    ref, at = words[lo:hi], cur - lo
    h = [x for x in (sc.norm(t) for t in hyp.split()) if x]
    if len(h) < MIN_HITS: return False
    said = [(i, w) for i, w in enumerate(ref) if sc.norm(w)]
    r = [list(sc.variants(w)) or [sc.norm(w)] for _, w in said]
    frm = sum(1 for i, _ in said if i < at) + 1
    for s in range(0, min(len(r) - 1, frm) + 1):
        for cut in (0, 1):
            if len(h) - cut < MIN_HITS or (cut == 1 and not _head_cut(sc, r[s - 1] if s >= 1 else None, h[0])): continue
            heard, nxt = _run(sc, h, r, cut, s)
            left = len(h) - heard
            if left > 1 or (left == 1 and not _tail_cut(sc, r, nxt, h[heard])): continue
            if heard - cut >= MIN_HITS + (1 if cut == 1 and left == 1 else 0): return True
    return False


def sped(wav_path):
    out = os.path.join(tempfile.gettempdir(), "tempo", os.path.basename(wav_path))
    if not os.path.exists(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-filter:a", f"atempo={TEMPO}", "-ar", str(SR), "-ac", "1", out], check=True)
    return out


def measure_item(it, wav_path, dl, db, dc, sc):
    audio = load_wav(wav_path); dur = len(audio) / SR
    sp = saud = None if os.environ.get("LF_MIN") else sped(wav_path)
    if sp: saud = load_wav(sp)
    words = it["refText"].split()
    skip = it["wordIndex"] if it["op"] == "OMIT" else None
    times = word_times(words, dur, skip)
    wa = [(a, min(b, dur)) for a, b in windows("A", dur)]
    lt = [dl(wav_path, audio, a, b) for a, b in wa]
    cloud = [dc(wav_path, audio, a, b) for a, b in wa]
    if os.environ.get("LF_MIN"):   # الشحنُ وحده (A · Lr · G2): بلا النموذج الأكبر ولا التسريع
        lb, cs = lt, cloud
    else:
        lb = [db(wav_path, audio, a, b) for a, b in wa]
        cs = [dc(sp, saud, a / TEMPO, b / TEMPO) for a, b in wa]
    sec = [b - a for a, b in wa]
    J = lambda hyp: judge(words, times, wa, hyp, sc)
    res = {"A": {"verdict": J(cloud), "billed": sum(sec)},
           "Tb": {"verdict": J(lb), "billed": 0.0},
           "S": {"verdict": J(cs), "billed": sum(sec) / TEMPO}}
    for arm, loc, gate, cl, k in (("Lr", lt, gate_left, cloud, 1.0), ("G2", lt, gate2, cloud, 1.0),
                                  ("Lrb", lb, gate_left, cloud, 1.0), ("G2b", lb, gate2, cloud, 1.0),
                                  ("G2bS", lb, gate2, cs, TEMPO)):
        flags = [not gate(words, times, w, h, sc) for w, h in zip(wa, loc)]
        hyp = [c if f else l for f, l, c in zip(flags, loc, cl)]
        res[arm] = {"verdict": J(hyp), "billed": sum(s for s, f in zip(sec, flags) if f) / k}
    return {"id": it["id"], "riwaya": it.get("riwaya") or "hafs", "op": it["op"], "target": it["wordIndex"], "n": len(words),
            "skip": skip, "dur": dur, "arms": res}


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
    for arm in (("Lr", "G2") if os.environ.get("LF_MIN") else OTHERS):
        d, f = agg["detect"].get(arm + "-A"), agg["false_accuse"].get(arm + "-A")
        if not d or not f: parts.append(f"{arm}: لا بنود"); continue
        ok = d[1] >= -md and f[2] <= mf
        parts.append(f"{arm}: {'✅' if ok else '⛔'} كشف {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}] · اتّهام {f[0]:+.4f} [{f[1]:+.4f}, {f[2]:+.4f}] · توفير {100 * agg['saving'][arm]:.1f}٪")
    return f"n={agg['n']} " + " | ".join(parts)


def selftest():
    import scorer as sc
    ws = "الحمد لله رب العالمين الرحمن الرحيم مالك يوم الدين".split()
    tm = word_times(ws, 9.0)
    W = (0.0, 9.0)
    assert gate2(ws, tm, W, "رب العالمين الرحمن الرحيم", sc)
    assert not gate2(ws, tm, W, "رب العالمين الرحيم مالك", sc)          # فجوة
    assert not gate2(ws, tm, W, "رب العالمين الكريم الرحيم مالك", sc)   # إبدالٌ في الوسط
    assert not gate2(ws, tm, W, "الرحمن", sc)
    print("selftest: ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--set", default="clean", choices=["clean", "noisy"])
    ap.add_argument("--gdir", default="g3r"); ap.add_argument("--cli", default="bin/whisper-cli")
    ap.add_argument("--local-model"); ap.add_argument("--base-model"); ap.add_argument("--cloud-model")
    ap.add_argument("--threads", type=int, default=4); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None); ap.add_argument("--merge", nargs="+", default=None)
    ap.add_argument("--plan", default=os.path.join(HERE, "inject_plan_riwaya_x4.json")); ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.selftest: return selftest()
    if args.merge:
        rows = []
        for f in args.merge: rows += json.load(open(f, encoding="utf-8"))["rows"]
        agg = aggregate(rows); print("الكلّ", verdict_text(agg))
        for rw in sorted({r.get("riwaya") for r in rows}):
            sub = [r for r in rows if r.get("riwaya") == rw]
            if sub: agg[rw] = aggregate(sub); print(rw, verdict_text(agg[rw]))
        if args.out: json.dump({"agg": agg, "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)
        return
    import scorer
    plan = json.load(open(args.plan, encoding="utf-8"))["items"]
    wdir = os.path.join(HERE, "work", args.gdir, args.set)
    items = [(it, os.path.join(wdir, it["id"] + ".wav")) for it in plan]
    items = [(it, p) for it, p in items if os.path.exists(p)]
    if args.limit: random.Random(1).shuffle(items); items = items[:args.limit]
    if args.shard:
        k, n = (int(x) for x in args.shard.split("/")); items = [x for i, x in enumerate(items) if i % n == k]
    dl = ArrDecoder(args.cli, args.local_model, threads=args.threads)
    db = ArrDecoder(args.cli, args.base_model, threads=args.threads)
    dc = ArrDecoder(args.cli, args.cloud_model, threads=args.threads)
    rows = []
    for k, (it, p) in enumerate(items, 1):
        rows.append(measure_item(it, p, dl, db, dc, scorer)); print(f"… {k}/{len(items)}", flush=True)
    json.dump({"agg": aggregate(rows), "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
