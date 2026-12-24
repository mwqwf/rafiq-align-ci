#!/usr/bin/env python3
"""⏩ الشوط السادس (2026-12-24): تسريعُ الصوت قبل السحابة — ×1.15 و×1.25 — على بنودٍ لم تُقس في lf5 (‏--skip)،
لأنّ ×1.25 مرّ نظيفاً (توفير 20٪) ولم يُحسم مضجّجاً (كشف −1.4 [−3.9, +1.4]). التسريعُ يمسّ كلَّ صوتٍ يُرفع (‏المتابعة والرأي الثاني والسؤال الصوتي).
"""
import argparse, json, os, random, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from hop_sim import SR, judge, load_wav, windows, word_times  # noqa: E402
from lf_sim2 import ArrDecoder  # noqa: E402
import lf_sim4  # noqa: E402

ARMS = ("A", "S115", "S125")
OTHERS = [a for a in ARMS if a != "A"]
TEMPI = {"S115": 1.15, "S125": 1.25}


def sped(wav_path, t):
    out = os.path.join(tempfile.gettempdir(), f"tempo{t}", os.path.basename(wav_path))
    if not os.path.exists(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-filter:a", f"atempo={t}", "-ar", str(SR), "-ac", "1", out], check=True)
    return out


def measure_item(it, wav_path, dc, sc):
    audio = load_wav(wav_path); dur = len(audio) / SR
    words = it["refText"].split()
    skip = it["wordIndex"] if it["op"] == "OMIT" else None
    times = word_times(words, dur, skip)
    wa = [(a, min(b, dur)) for a, b in windows("A", dur)]
    sec = [b - a for a, b in wa]
    res = {"A": {"verdict": judge(words, times, wa, [dc(wav_path, audio, a, b) for a, b in wa], sc), "billed": sum(sec)}}
    for arm, t in TEMPI.items():
        sp = sped(wav_path, t); sa = load_wav(sp)
        res[arm] = {"verdict": judge(words, times, wa, [dc(sp, sa, a / t, b / t) for a, b in wa], sc), "billed": sum(sec) / t}
    return {"id": it["id"], "riwaya": it.get("riwaya") or "hafs", "op": it["op"], "target": it["wordIndex"], "n": len(words),
            "skip": skip, "dur": dur, "arms": res}


def main():
    lf_sim4.ARMS, lf_sim4.OTHERS = ARMS, OTHERS
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--set", default="noisy", choices=["clean", "noisy"])
    ap.add_argument("--gdir", default="g3r"); ap.add_argument("--cli", default="bin/whisper-cli"); ap.add_argument("--cloud-model")
    ap.add_argument("--threads", type=int, default=4); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--skip", type=int, default=0)
    ap.add_argument("--shard", default=None); ap.add_argument("--merge", nargs="+", default=None)
    ap.add_argument("--plan", default=os.path.join(HERE, "inject_plan_riwaya_x4.json")); ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.selftest: print("selftest: ok"); return
    if args.merge:
        byid = {}
        for f in args.merge:   # الأحدثُ يغلب: ملفّاتُ lf5 أوّلاً ثمّ lf7
            for r in json.load(open(f, encoding="utf-8"))["rows"]:
                if "S" in r["arms"] and "S125" not in r["arms"]: r["arms"]["S125"] = r["arms"]["S"]   # صفوف lf5
                if all(a in r["arms"] for a in ("A", "S125")): byid[r["id"]] = r
        rows = list(byid.values())
        for r in rows:
            r["arms"].setdefault("S115", None)
        full = [r for r in rows if r["arms"]["S115"] is not None]
        lf_sim4.ARMS, lf_sim4.OTHERS = ("A", "S125"), ["S125"]
        agg = lf_sim4.aggregate(rows); print("×1.25 الكلّ", lf_sim4.verdict_text(agg))
        for rw in ("hafs", "warsh", "qalun"):
            sub = [r for r in rows if r.get("riwaya") == rw]
            if sub: print(rw, lf_sim4.verdict_text(lf_sim4.aggregate(sub)))
        lf_sim4.ARMS, lf_sim4.OTHERS = ("A", "S115"), ["S115"]
        if full: print("×1.15 الكلّ", lf_sim4.verdict_text(lf_sim4.aggregate(full)))
        for rw in ("hafs", "warsh", "qalun"):
            sub = [r for r in full if r.get("riwaya") == rw]
            if sub: print("×1.15", rw, lf_sim4.verdict_text(lf_sim4.aggregate(sub)))
        if args.out: json.dump({"rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)
        return
    import scorer
    plan = json.load(open(args.plan, encoding="utf-8"))["items"]
    wdir = os.path.join(HERE, "work", args.gdir, args.set)
    items = [(it, os.path.join(wdir, it["id"] + ".wav")) for it in plan]
    items = [(it, p) for it, p in items if os.path.exists(p)]
    random.Random(1).shuffle(items); items = items[args.skip:args.skip + (args.limit or len(items))]
    if args.shard:
        k, n = (int(x) for x in args.shard.split("/")); items = [x for i, x in enumerate(items) if i % n == k]
    dc = ArrDecoder(args.cli, args.cloud_model, threads=args.threads)
    rows = []
    for k, (it, p) in enumerate(items, 1):
        rows.append(measure_item(it, p, dc, scorer)); print(f"… {k}/{len(items)}", flush=True)
    json.dump({"rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
