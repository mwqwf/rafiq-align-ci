# -*- coding: utf-8 -*-
"""🔀 **خطّةُ حقنٍ لشعبةَ والدوريِّ والسوسيّ** — كي لا تنوب ثلاثُ رواياتٍ عن الستّ (أمر المالك 2026-12-24:
«ليس ثلاث روايات فقط بل كل الروايات التي يدعمها التطبيق»).

لا فهرسَ توقيتٍ كلميٍّ لهذه الثلاث في المستودع، فيُبنى هنا من مصدرين:
1. **حدودُ الآية** من توقيتات mp3quran الرسمية (`api/v3/ayat_timing`) على ملفّ السورة نفسه؛
   والسورةُ التي يخالف عدُّ آيها عدَّ نصّنا (العدُّ البصريّ للدوري والسوسي) **تُترك** لا تُخمَّن.
2. **حدودُ الكلمة** من تفريغ large-v3-turbo بطوابع الكلمات (`-ml 1 -sow`) مطابَقاً على نصّ الرواية؛
   ولا يُؤخذ بندٌ إلا إذا طابقت الكلمةُ المقطوعةُ (وجارتُها في المبادلة) نصَّها مطابقةً قويّة.

المخرج بصيغة `inject_plan_riwaya_x4.json` نفسها فيعمل عليه `inject_riwaya_local.py` و`lf_sim4.py` بلا تغيير.
⛔ قياسٌ لا غير: الصوتُ يُبثّ من الناشر كما في الروايتين السابقتين ولا يُعاد توزيعه.

    python build_plan_six.py --cli bin/whisper-cli --model models/cloud.bin --out inject_plan_six.json
"""
import argparse
import difflib
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "alignment"))
from common import load_index, load_text  # noqa: E402

UA = "Mozilla/5.0"
API = "https://mp3quran.net/api/v3"
WANT = {"shuba": ("شعبة",), "douri": ("الدوري",), "sousi": ("السوسي",)}
OPS = ("OMIT", "SUBSTITUTE", "SWAP", "INSERT")
SEED = 1446
MIN_WORD_MS, MIN_WORDS, MAX_WORDS = 200, 5, 20
FIRST_SURAH = 78
SR = 16000
_DIAC = re.compile("[\u064B-\u065F\u0670\u06D6-\u06ED\u08D3-\u08FF\u0615-\u061A\u0640]")


def norm(w):
    w = _DIAC.sub("", w)
    w = re.sub("[إأآٱا]", "ا", w).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub("[^\u0621-\u064A]", "", w)


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"  ↻ {url[:80]}: {type(e).__name__}", flush=True)
            time.sleep(3 * (i + 1))


def discover():
    """قرّاءُ كلِّ روايةٍ مع رقم القراءة في توقيتات الآي — يُطبع كلُّ ما وُجد ولا يُخمَّن."""
    reciters = json.loads(get(f"{API}/reciters?language=ar"))["reciters"]
    found = {r: [] for r in WANT}
    for rc in reciters:
        for m in rc.get("moshaf", []):
            name = m.get("name", "")
            for rw, keys in WANT.items():
                if any(k in name for k in keys):
                    found[rw].append({"reciter": rc["name"], "moshaf": m["id"], "server": m["server"],
                                      "surahs": {int(x) for x in str(m.get("surah_list", "")).split(",") if x},
                                      "name": name})
    try:
        reads = json.loads(get(f"{API}/ayat_timing/reads"))
        reads = reads.get("reads", reads) if isinstance(reads, dict) else reads
    except Exception as e:  # noqa: BLE001
        print(f"⚠️ لا قائمةَ قراءاتٍ موقَّتة: {e}", flush=True)
        reads = []
    for rw, lst in found.items():
        print(f"🔎 {rw}: {len(lst)} مصحفاً — " + " · ".join(f"{x['reciter']} ({x['moshaf']})" for x in lst[:8]), flush=True)
    return found, reads


def timing_for(read_id, surah):
    try:
        d = json.loads(get(f"{API}/ayat_timing?surah={surah}&read={read_id}", tries=2))
    except Exception:  # noqa: BLE001
        return None
    rows = [x for x in d if int(x.get("ayah", 0)) > 0] if isinstance(d, list) else []
    return [(int(x["start_time"]), int(x["end_time"])) for x in rows] or None


def pick_read(cands, reads):
    """أوّلُ مصحفٍ تعطي توقيتاتُه سورةَ الإخلاص بعدٍّ صحيح؛ رقمُ القراءة من القائمة أو رقمُ المصحف نفسه."""
    ids = []
    for c in cands:
        for r in reads or []:
            if isinstance(r, dict) and (str(r.get("moshaf_id", r.get("moshaf", ""))) == str(c["moshaf"])
                                        or c["reciter"] in str(r.get("name", ""))):
                ids.append((c, r.get("id")))
        ids.append((c, c["moshaf"]))
    for c, rid in ids:
        t = timing_for(rid, 112)
        if t and len(t) == 4:
            return c, rid
    return None, None


def word_bounds(cli, model, wav, a_ms, b_ms, threads):
    clip = wav + f".{a_ms}.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-ss", f"{a_ms / 1000:.3f}", "-to", f"{b_ms / 1000:.3f}",
                    "-ar", str(SR), "-ac", "1", clip], check=True)
    subprocess.run([cli, "-m", model, "-f", clip, "-l", "ar", "-t", str(threads), "-ml", "1", "-sow", "-oj",
                    "-of", clip, "-np"], check=True, capture_output=True)
    js = json.load(open(clip + ".json", encoding="utf-8"))
    os.remove(clip); os.remove(clip + ".json")
    out = []
    for s in js.get("transcription", []):
        t = s["text"].strip()
        if norm(t):
            out.append((norm(t), a_ms + int(s["offsets"]["from"]), a_ms + int(s["offsets"]["to"])))
    return out


def match(ref, hyp):
    """كلُّ كلمةٍ مرجعيّةٍ وحدودُها إن طابقت تفريغاً بنسبةٍ ≥ 0.8، وإلا None."""
    rn = [norm(w) for w in ref]
    hn = [h[0] for h in hyp]
    sm = difflib.SequenceMatcher(a=rn, b=hn, autojunk=False)
    wb = [None] * len(ref)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                wb[i1 + k] = (hyp[j1 + k][1], hyp[j1 + k][2])
        elif op == "replace" and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                if difflib.SequenceMatcher(a=rn[i1 + k], b=hn[j1 + k]).ratio() >= 0.8:
                    wb[i1 + k] = (hyp[j1 + k][1], hyp[j1 + k][2])
    return wb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", required=True); ap.add_argument("--model", required=True)
    ap.add_argument("--out", default=os.path.join(HERE, "inject_plan_six.json"))
    ap.add_argument("--per-op", type=int, default=20); ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--ayat", type=int, default=150, help="سقفُ الآيات المفرَّغة لكلّ رواية")
    args = ap.parse_args()
    index = load_index(); start = {s["n"]: (s["start"], s["ayahs"]) for s in index["surahs"]}
    found, reads = discover()
    rng = random.Random(SEED)
    items, census = [], {}
    work = os.path.join(HERE, "work", "six_src"); os.makedirs(work, exist_ok=True)
    for rw in WANT:
        c, rid = pick_read(found[rw], reads)
        if not c:
            census[rw] = "⛔ لا مصحفَ بتوقيتاتٍ صالحة — لا بنود"; print(census[rw], flush=True); continue
        print(f"✅ {rw}: {c['reciter']} · {c['name']} · read={rid}", flush=True)
        text = load_text(rw)
        pool, skipped = [], []
        surahs = [s for s in range(FIRST_SURAH, 115) if not c["surahs"] or s in c["surahs"]]
        rng.shuffle(surahs)
        for s in surahs:
            if len(pool) >= args.ayat:
                break
            t = timing_for(rid, s)
            st, n = start[s]
            if not t or len(t) != n:
                skipped.append(s); continue
            url = c["server"].rstrip("/") + f"/{s:03d}.mp3"
            mp3 = os.path.join(work, f"{rw}_{s:03d}.mp3"); wav = mp3[:-4] + ".wav"
            if not os.path.exists(wav):
                open(mp3, "wb").write(get(url))
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-ar", str(SR), "-ac", "1", wav], check=True)
                os.remove(mp3)
            for a, (a0, b0) in enumerate(t, 1):
                ref = text[st + a - 1].split()
                if not (MIN_WORDS <= len(ref) <= MAX_WORDS) or b0 - a0 < 1500:
                    continue
                wb = match(ref, word_bounds(args.cli, args.model, wav, a0, b0, args.threads))
                pool.append((s, a, ref, wb, url, (a0, b0)))
        good = lambda wb, i: wb[i] is not None and wb[i][1] - wb[i][0] >= MIN_WORD_MS  # noqa: E731
        rng.shuffle(pool)
        used, per = 0, {}
        for op in OPS:
            per[op] = 0
            while per[op] < args.per_op and used < len(pool):
                s, a, ref, wb, url, (a0, b0) = pool[used]; used += 1
                inner = [i for i in range(1, len(ref) - 1) if good(wb, i) and (op != "SWAP" or good(wb, i + 1))]
                if not inner:
                    continue
                wi = rng.choice(inner)
                it = {"id": f"inj_{rw}_{op.lower()}_{s:03d}{a:03d}", "op": op, "surah": s, "ayah": a, "wordIndex": wi,
                      "riwaya": rw, "reciter": f"mp3quran_{c['moshaf']}", "refText": " ".join(ref), "wordCount": len(ref),
                      "targetWord": ref[wi], "url": url, "ayahMs": [a0, b0], "cutMs": list(wb[wi])}
                if op == "SWAP":
                    it["swapMs"] = list(wb[wi + 1]); it["targetWord"] = ref[wi] + " ↔ " + ref[wi + 1]
                if op in ("SUBSTITUTE", "INSERT"):
                    for _ in range(60):
                        sj, aj, refj, wbj, urlj, _r = pool[rng.randrange(len(pool))]
                        j = rng.randrange(len(refj))
                        if good(wbj, j) and norm(refj[j]) != norm(ref[wi]):
                            it["donor"] = {"url": urlj, "cutMs": list(wbj[j]), "word": refj[j], "ayah": f"{sj}:{aj}"}
                            break
                    if "donor" not in it:
                        continue
                items.append(it); per[op] += 1
        census[rw] = {"القارئ": c["reciter"], "المصحف": c["name"], "آياتٌ مفرَّغة": len(pool),
                      "سورٌ تُركت لاختلاف العدّ أو غياب التوقيت": skipped, "بنود": per}
        print(rw, json.dumps(census[rw], ensure_ascii=False), flush=True)
    json.dump({"seed": SEED, "endsPolicy": "whisper-word-ts", "pad": 0,
               "note": "شعبة والدوري والسوسي: حدودُ الآية من توقيتات mp3quran والكلمةُ من large-v3-turbo مطابَقةً على النصّ",
               "census": census, "items": items}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"✅ {len(items)} بنداً ⇒ {args.out}")


if __name__ == "__main__":
    main()
