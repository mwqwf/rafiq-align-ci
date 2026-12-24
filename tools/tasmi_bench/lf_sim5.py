#!/usr/bin/env python3
"""💸 الشوط الخامس (2026-12-24): نافذةٌ سحابيّةٌ أقصر **مع تمرير ما سُمع قبلها** (initial_prompt) بدل تمديدها إلى 6ث.
سقطت النافذةُ 4ث وحدها (lf2: اتّهامٌ +3.5–5.5) لأنّ كلمةَ الطرف تُسمع بلا سياق؛ والسببُ الجديد: السياقُ نصّاً لا صوتاً، فلا يُدفع ثمنُه.
الأذرع: A (6ث، الحاليّ) · W4 (4ث بلا سياق، مرجعٌ ساقط) · P4 (4ث + سياق) · P38 (النافذةُ الطبيعيّة ≈3.8ث + سياق).
السياقُ: آخرُ 20 كلمةً سمعتها السحابةُ في النافذة السابقة للذراع نفسِها (لا نصُّ المصحف، كي لا يُلقَّن الصواب فيختفي الخطأ).
"""
import argparse, hashlib, json, os, random, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from hop_sim import SR, judge, load_wav, windows, word_times  # noqa: E402
from lf_sim2 import ArrDecoder, windows_min  # noqa: E402
import lf_sim4  # noqa: E402

ARMS = ("A", "W4", "P4", "P38")
OTHERS = [a for a in ARMS if a != "A"]
CTX_WORDS = 20


class PromptDecoder(ArrDecoder):
    def prompted(self, wav_path, audio, a, b, prompt):
        seg = audio[int(a * SR):int(b * SR)]
        key = hashlib.md5(f"{wav_path}|{a:.3f}|{b:.3f}|{prompt}".encode()).hexdigest()
        if not prompt:
            return self(wav_path, audio, a, b)
        if key in self.cache: return self.cache[key]
        if len(seg) < SR // 4: self.cache[key] = ""; return ""
        import numpy as np, soundfile as sf
        with tempfile.TemporaryDirectory() as td:
            f = os.path.join(td, "w.wav"); sf.write(f, seg.astype(np.float32), SR, subtype="PCM_16")
            r = subprocess.run([self.cli, "-m", self.model, "-f", f, "-l", self.lang, "-t", str(self.threads), "-bo", "1", "-bs", "1",
                                "-nt", "-np", "--prompt", prompt] + self.flags, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=300)
            if r.returncode != 0: raise RuntimeError(f"whisper-cli rc={r.returncode}: {r.stderr[-200:]}")
            text = " ".join(r.stdout.split())
        self.cache[key] = text
        return text


def chain(dc, wav_path, audio, wins):
    out, prev = [], ""
    for a, b in wins:
        h = dc.prompted(wav_path, audio, a, b, " ".join(prev.split()[-CTX_WORDS:]))
        out.append(h); prev = h
    return out


def measure_item(it, wav_path, dc, sc):
    audio = load_wav(wav_path); dur = len(audio) / SR
    words = it["refText"].split()
    skip = it["wordIndex"] if it["op"] == "OMIT" else None
    times = word_times(words, dur, skip)
    res = {}
    for arm, wins, pr in (("A", [(a, min(b, dur)) for a, b in windows("A", dur)], False),
                          ("W4", windows_min(dur, 4.0), False), ("P4", windows_min(dur, 4.0), True),
                          ("P38", windows_min(dur, 0.0), True)):
        hyp = chain(dc, wav_path, audio, wins) if pr else [dc(wav_path, audio, a, b) for a, b in wins]
        res[arm] = {"verdict": judge(words, times, wins, hyp, sc), "billed": sum(b - a for a, b in wins)}
    return {"id": it["id"], "riwaya": it.get("riwaya") or "hafs", "op": it["op"], "target": it["wordIndex"], "n": len(words),
            "skip": skip, "dur": dur, "arms": res}


def main():
    lf_sim4.ARMS, lf_sim4.OTHERS = ARMS, OTHERS
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--set", default="clean", choices=["clean", "noisy"])
    ap.add_argument("--gdir", default="g3r"); ap.add_argument("--cli", default="bin/whisper-cli"); ap.add_argument("--cloud-model")
    ap.add_argument("--threads", type=int, default=4); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None); ap.add_argument("--merge", nargs="+", default=None)
    ap.add_argument("--plan", default=os.path.join(HERE, "inject_plan_riwaya_x4.json")); ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.selftest:
        w = windows_min(30.0, 4.0); assert all(b - a >= 3.99 or a == 0.0 for a, b in w[3:]); print("selftest: ok"); return
    if args.merge:
        rows = []
        for f in args.merge: rows += json.load(open(f, encoding="utf-8"))["rows"]
        agg = lf_sim4.aggregate(rows); print("الكلّ", lf_sim4.verdict_text(agg))
        for rw in ("hafs", "warsh", "qalun"):
            sub = [r for r in rows if r.get("riwaya") == rw]
            if sub: agg[rw] = lf_sim4.aggregate(sub); print(rw, lf_sim4.verdict_text(agg[rw]))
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
    dc = PromptDecoder(args.cli, args.cloud_model, threads=args.threads)
    rows = []
    for k, (it, p) in enumerate(items, 1):
        rows.append(measure_item(it, p, dc, scorer)); print(f"… {k}/{len(items)}", flush=True)
    json.dump({"agg": lf_sim4.aggregate(rows), "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
