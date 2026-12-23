#!/usr/bin/env python3
"""قياس «سمّع معي»: تلاواتٌ حقيقية (everyayah) تُقصّ وتوصل بأخطاء معلومة بالبناء، ثم تُفرَّغ نوافذُ المتابعة نفسُها.
الأنواع: twin انزلاقٌ إلى المتشابه · clean/plain صحيحة · subst إبدال · omit إسقاط · skip تخطي آية · cross سورة أخرى.
المخرج نصوصُ التفريغ وأزمنتها فقط؛ والحكمُ يُعاد خارج هذا المستودع. لا صوتَ مولَّد ولا أسرار.
توقيتاتُ الكلمات: quran-align (MIT) — https://github.com/cpfair/quran-align
"""
import argparse, glob, json, os, subprocess, sys, time, urllib.request
import numpy as np
SR = 16000
HERE = os.path.dirname(os.path.abspath(__file__))
RECITERS = ["Alafasy_128kbps", "Husary_64kbps", "Minshawy_Murattal_128kbps", "Abu_Bakr_Ash-Shaatree_128kbps",
            "Abdul_Basit_Murattal_64kbps", "Hani_Rifai_192kbps"]
HOP, MIN_W, MAX_S = 1.8, 6.0, 75.0


def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (recite bench)"})
            with urllib.request.urlopen(req, timeout=90) as r, open(path + ".p", "wb") as f:
                f.write(r.read())
            os.replace(path + ".p", path)
            return path
        except Exception as e:
            if i == 4:
                raise
            time.sleep(2 * i + 1)


def load(rec, s, a, cache):
    p = get(f"https://everyayah.com/data/{rec}/{s:03d}{a:03d}.mp3", os.path.join(cache, f"{rec}_{s:03d}{a:03d}.mp3"))
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0


def timings(adir, rec):
    fs = [f for f in glob.glob(os.path.join(adir, "**", "*.json"), recursive=True) if os.path.basename(f).startswith(rec)]
    if not fs:
        raise SystemExit("⛔ لا توقيتات لـ" + rec + " في " + str([os.path.basename(f) for f in glob.glob(os.path.join(adir, '**', '*.json'), recursive=True)]))
    return {(e["surah"], e["ayah"]): e["segments"] for e in json.load(open(fs[0], encoding="utf-8"))}


def bounds(segs, n, raw):
    """بدايةُ كلِّ كلمةٍ غير فارغة ونهايتُها (ث)، أو None إن لم يطابق العددُ عددَ كلمات النص."""
    t = {}
    for a, b, s, e in segs:
        for k in range(int(a), max(int(a) + 1, int(b))):
            t.setdefault(k, (s / 1000.0, e / 1000.0) if int(b) - int(a) <= 1 else None)
    m = max(t) + 1
    if m != n:
        return None
    return [t.get(k) for k in range(n)]


def quiet(x, a, b):
    """أخمدُ إطارٍ (10 م.ث) بين الزمنين."""
    w = SR // 100
    lo, hi = max(0, int(a * SR)), min(len(x) - w, int(b * SR))
    if hi <= lo:
        return max(0, min(len(x), int((a + b) / 2 * SR)))
    ps = range(lo, hi, w // 2)
    return min(ps, key=lambda p: float(np.sum(np.abs(x[p:p + w])))) + w // 2


def trim(x):
    e = np.sqrt(np.convolve(x * x, np.ones(400) / 400, "same")); ix = np.where(e > 0.02 * e.max())[0]
    a = max(0, ix[0] - SR // 10) if len(ix) else 0
    return x[a:ix[-1] + SR // 5] if len(ix) else x, a / SR


def pink(n, rng):
    sp = np.fft.rfft(rng.standard_normal(n)); f = np.arange(sp.size, dtype=float); f[0] = 1
    y = np.fft.irfft(sp / np.sqrt(f), n); return (y / np.sqrt(np.mean(y ** 2))).astype(np.float32)


def build(it, adir, cache):
    rec = RECITERS[it["rec"]]; T = timings(adir, rec); out, marks, pos = [], [], 0.0
    fade = SR // 100
    for (flat, a, b), (s, y, n, raw) in zip(it["segs"], it["src"]):
        x = load(rec, s, y, cache)
        if a == 0 and b == n:
            c, off = trim(x)
        else:
            t = bounds(T.get((s, y), []) or [[0, 1, 0, 0]], n, raw)
            if t is None:
                return None, "count"
            def edge(k):   # الحدُّ بين الكلمتين k-1 وk
                if k <= 0: return 0
                if k >= n: return len(x)
                p, q = t[k - 1], t[k]
                if p is None or q is None: return None
                return quiet(x, min(p[1], q[0]) - 0.06, max(p[1], q[0]) + 0.06)
            i, j = edge(a), edge(b)
            if i is None or j is None or j - i < SR * 0.15:
                return None, "edge"
            c = x[i:j].copy(); off = i / SR
            k = min(fade, len(c) // 2); r = np.linspace(0, 1, k, dtype=np.float32); c[:k] *= r; c[-k:] *= r[::-1]
        if out and a == 0:
            g = np.zeros(int(0.35 * SR), np.float32); out.append(g); pos += len(g) / SR
        marks.append([flat, a, b, round(pos, 3), round(pos + len(c) / SR, 3), round(off, 3)])
        out.append(c); pos += len(c) / SR
    x = np.concatenate(out)
    if it["noise"]:
        rng = np.random.default_rng(int(it["id"].split("_")[1])); act = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
        x = x + pink(len(x), rng) * act * 10 ** (-it["noise"] / 20)
    m = np.max(np.abs(x)); x = x * (0.7 / m) if m > 0 else x
    return (x, marks), None


def windows(d):
    """نوافذُ البث المشحونة: قفزة 1.8ث ونافذة 6ث (الأولى أقصر)."""
    o, t = [], 0.0
    while t + HOP <= d + 1e-9:
        t += HOP
        if t >= 3.6 - 1e-9 or t + HOP > d: o.append((max(0.0, t - MIN_W), t))
    if d - t > 0.3: o.append((max(0.0, d - MIN_W), d))
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--align", required=True); ap.add_argument("--shard", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default="/tmp/ayat"); ap.add_argument("--cli"); ap.add_argument("--local"); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-cloud", action="store_true"); ap.add_argument("--plan", default=os.path.join(HERE, "plan.json"))
    a = ap.parse_args(); os.makedirs(a.cache, exist_ok=True)
    k, n = map(int, a.shard.split("/"))
    items = json.load(open(a.plan, encoding="utf-8"))["items"][k::n]
    if a.limit: items = items[:a.limit]
    import soundfile as sf
    if not a.no_cloud: from faster_whisper import WhisperModel
    M = None if a.no_cloud else WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4)
    res = []
    for it in items:
        t0 = time.time()
        try:
            b, why = build(it, a.align, a.cache)
        except Exception as e:
            b, why = None, "err:" + str(e)[:80]
        if b is None:
            print("تخطّي", it["id"], why, flush=True); res.append({"id": it["id"], "skip": why}); continue
        x, marks = b; d = len(x) / SR
        if d > MAX_S:
            x = x[:int(MAX_S * SR)]; d = MAX_S
        wins = []
        for s, e in windows(d):
            seg = x[int(s * SR):int(e * SR)]
            sg = [] if a.no_cloud else M.transcribe(seg, language="ar", task="transcribe", beam_size=5, word_timestamps=True, vad_filter=False)[0]
            cw = [[w.word.strip(), round(s + w.start, 2), round(s + w.end, 2), round(w.probability, 3), 1 if (g.temperature or 0) > 0 else 0]
                  for g in sg for w in (g.words or [])]
            lt = None
            if a.cli:
                sf.write("/tmp/w.wav", seg, SR, subtype="PCM_16")
                r = subprocess.run([a.cli, "-m", a.local, "-f", "/tmp/w.wav", "-l", "ar", "-t", "4", "-bo", "1", "-bs", "1", "-nt", "-np"], capture_output=True, text=True, timeout=120)
                lt = " ".join(r.stdout.split())
            wins.append([round(s, 2), round(e, 2), cw, lt])
        res.append({"id": it["id"], "dur": round(d, 2), "marks": marks, "wins": wins})
        print(it["id"], f"{d:.0f}ث {len(wins)} نافذة في {time.time()-t0:.0f}ث", flush=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
