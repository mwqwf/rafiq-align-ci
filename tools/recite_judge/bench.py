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
HOP, MIN_W, MAX_S = float(os.environ.get("HOP", 1.8)), float(os.environ.get("MIN_W", 6.0)), 75.0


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


# ورش وقالون: ملفُّ السورة + فهرسُ الآيات المنشور، وحدودُ الكلمات بمحاذاةٍ قسريّة (CTC، Apache-2.0) على نصّ الرواية
R2 = "https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev"
RW = {"warsh": ["husary_warsh", "basit_warsh", "koshi_warsh", "qazabri", "bl3_warsh", "benkirane_warsh"],
      "qalun": ["husary_qalun", "huthaify_qalun", "dokali", "trablsi", "qeniwa_qalun", "tareq_qalun"]}
RW2 = {"warsh": ["m_sayed_warsh", "qari_warsh", "deban_warsh"], "qalun": ["akri_qalun", "deban_qalun", "sneineh_qalun", "kshidan_qalun"]}   # قرّاءُ التحقّق: لم يُضبط على أيٍّ منهم
RW3 = {"shuba": ["deban_shuba", "huthaify_shuba"], "douri": ["husary_douri", "nourin_douri", "fateh_douri", "deban_douri", "sultani_douri"], "sousi": ["soufi_sousi"]}   # بقيّةُ روايات التطبيق
CTC = ("jonatasgrosman/wav2vec2-large-xlsr-53-arabic", "af46c2d8531b8dcbb5e23b952f739b372c2e5d2d")
_IDX, _C = {}, {}


def rw_load(rw, rec, s, a, cache):
    import gzip
    if (rw, rec) not in _IDX:
        t = json.loads(gzip.open(get(f"{R2}/timings/{rw}/{rec}.jz", os.path.join(cache, f"{rw}_{rec}.jz"))).read())
        _IDX[rw, rec] = {e["ayahId"]: e for e in t["entries"] if e.get("confBand", "HIGH") != "LOW"}
    e = _IDX[rw, rec].get(f"{s}:{a}")
    if e is None: return None
    for i in range(4):
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-user_agent", "Mozilla/5.0 (recite bench)", "-ss", f"{e['startMs']/1000:.3f}", "-t", f"{(e['endMs']-e['startMs'])/1000:.3f}",
                            "-i", e["fileRef"], "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True)
        if r.returncode == 0 and len(r.stdout) > SR // 2: break
        time.sleep(3 * i + 2)
    else: raise RuntimeError("ffmpeg " + r.stderr.decode("utf8", "ignore")[-60:])
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0


SUR = {}      # {رواية: {سورة: [كلماتُ كلّ آية]}} من الخطّة، لمن لا فهرسَ آياتٍ له
_SEG = {}


def srv_load(it, s, a, cache):
    """آيةٌ من ملفّ السورة بمحاذاةٍ قسريّةٍ على نصّ السورة كلِّه (‏البسملةُ تُبتلع في أوّل فراغ)."""
    key = (it["r"], s)
    if key not in _SEG:
        p = get(f"{it['url']}{s:03d}.mp3", os.path.join(cache, f"{it['r']}_{s:03d}.mp3"))
        pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], check=True, capture_output=True).stdout
        x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0; T = SUR[it["rw"]][str(s)]
        pre = [] if s in (1, 9) else [["بسم", "الله", "الرحمن", "الرحيم"]]; fl = [(k, w) for k, ay in enumerate(pre + T) for w in ay]
        w = ctc_words(x, [z for _, z in fl]); B = {}
        for (k, _), z in zip(fl, w):
            if z: b = B.setdefault(k - len(pre), [z[0], z[1], []]); b[1] = z[1]; b[2].append(z[2])
        _SEG[key] = (x, B)
    x, B = _SEG[key]; y = a - 1
    if y not in B or float(np.median(B[y][2])) < 0.35: return None
    lo = quiet(x, B[y - 1][1], B[y][0] + 0.05) / SR if y - 1 in B else max(0, B[y][0] - 0.3)
    hi = quiet(x, B[y][1] - 0.05, B[y + 1][0]) / SR if y + 1 in B else min(len(x) / SR, B[y][1] + 0.4)
    return x[int(lo * SR):int(hi * SR)]


VOICE = {"hi": "rubberband=pitch=1.33", "kid": "rubberband=pitch=1.6:tempo=1.1", "fast": "atempo=1.35", "slow": "atempo=0.8",
         "phone": "highpass=f=250,lowpass=f=3600,aecho=0.8:0.6:35|60:0.28|0.16,volume=0.12"}   # أصواتٌ وسرعاتٌ ومكبّرٌ بعيد


def voiced(x, v):
    f = VOICE[v]; go = lambda f: subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                                                input=x.astype(np.float32).tobytes(), capture_output=True)
    p = go(f)
    if p.returncode and "rubberband" in f:   # بلا مكتبة المطّ: رفعُ الطبقة بإعادة العيّنة ثمّ ردُّ الزمن
        r = 1.33 if v == "hi" else 1.6; p = go(f"asetrate={int(SR * r)},aresample={SR},atempo={(1 if v == 'hi' else 1.1) / r:.4f}")
    if p.returncode: raise RuntimeError("voice " + p.stderr.decode("utf8", "ignore")[-60:])
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def lps(x):
    """احتمالاتُ الحروف؛ والطويلُ قطعاً متداخلةً (20ث وتداخلُ 2ث) تُلصق من أوساطها."""
    import torch
    f = lambda z: torch.log_softmax(_C["m"](_C["p"](z, sampling_rate=SR, return_tensors="pt").input_values).logits, -1)[0]
    if len(x) <= 40 * SR: return f(x)[None]
    out, S, V = [], 20 * SR, 2 * SR
    for p in range(0, len(x), S):
        a, b = max(0, p - V), min(len(x), p + S + V); y = f(x[a:b]); r = y.shape[0] / (b - a)
        out.append(y[round((p - a) * r):round((min(len(x), p + S) - a) * r)])
        if p + S >= len(x): break
    return torch.cat(out)[None]


def ctc_words(x, words):
    """(بدء، نهاية، ثقة) لكلِّ كلمة، بمحاذاةٍ قسريّة."""
    import torch, torchaudio
    if not _C:
        from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
        _C["p"] = Wav2Vec2Processor.from_pretrained(CTC[0], revision=CTC[1]); m = Wav2Vec2ForCTC.from_pretrained(CTC[0], revision=CTC[1]).eval()
        _C["m"] = torch.quantization.quantize_dynamic(m, {torch.nn.Linear}, dtype=torch.qint8); _C["v"] = _C["p"].tokenizer.get_vocab()
    v, blank = _C["v"], _C["p"].tokenizer.pad_token_id
    al = {"ء": ["ء", "ا"], "ؤ": ["ؤ", "و"], "ئ": ["ئ", "ي"], "ى": ["ى", "ا"], "ة": ["ة", "ه"]}
    tk, own = [], []
    for k, w in enumerate(words):
        for ch in w:
            c = next((z for z in al.get(ch, [ch]) if z in v), None)
            if c is not None: tk.append(v[c]); own.append(k)
    with torch.inference_mode():
        lp = lps(x)
        path, sc = torchaudio.functional.forced_align(lp, torch.tensor([tk], dtype=torch.int32), blank=blank)
        sp = torchaudio.functional.merge_tokens(path[0], sc[0].exp(), blank=blank)
    h = len(x) / lp.shape[1] / SR; o = [None] * len(words); q = [[] for _ in words]
    for z, k in zip(sp, own):
        o[k] = (z.start * h if o[k] is None else o[k][0], z.end * h); q[k].append(z.score)
    return [None if o[k] is None else (o[k][0], o[k][1], float(np.mean(q[k]))) for k in range(len(words))]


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
    rw = it.get("rw"); rec = it["r"] if it.get("set") == 4 else ({2: RW2, 3: RW3}.get(it.get("set"), RW)[rw] if rw else RECITERS)[it["rec"]]; T = None if rw else timings(adir, rec); out, marks, pos = [], [], 0.0
    fade = SR // 100
    for si, ((flat, a, b), (s, y, n, raw)) in enumerate(zip(it["segs"], it["src"])):
        x = srv_load(it, s, y, cache) if "url" in it else rw_load(rw, rec, s, y, cache) if rw else load(rec, s, y, cache)
        if x is None: return None, "noentry"
        if rw:
            ct = ctc_words(x, it["txt"][si]); sc = [w[2] if w else 0.0 for w in ct]
            if float(np.median(sc)) < 0.35: return None, "ctc-low"
            if any(min(sc[max(0, k - 1):k + 1]) < 0.2 for k in (a, b) if 0 < k < n): return None, "ctc-edge"
        if a == 0 and b == n:
            c, off = trim(x)
        else:
            t = ct if rw else bounds(T.get((s, y), []) or [[0, 1, 0, 0]], n, raw)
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
        gp = it.get("gap", {}).get(str(si), 0.35 if out and a == 0 else 0)
        if gp: g = np.zeros(int(gp * SR), np.float32); out.append(g); pos += len(g) / SR
        marks.append([flat, a, b, round(pos, 3), round(pos + len(c) / SR, 3), round(off, 3)])
        out.append(c); pos += len(c) / SR
    x = np.concatenate(out)
    if it.get("voice"):
        y = voiced(x, it["voice"]); r = len(y) / len(x); x = y; marks = [m[:3] + [round(m[3] * r, 3), round(m[4] * r, 3), m[5]] for m in marks]
    if it["noise"]:
        rng = np.random.default_rng(int(it["id"].split("_")[-1])); act = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
        x = x + pink(len(x), rng) * act * 10 ** (-it["noise"] / 20)
    m = np.max(np.abs(x)); x = x * (0.7 / m) if m > 0 else x
    return (x, marks), None


def windows(d):
    """نوافذُ البث المشحونة: قفزة 1.8ث ونافذة 6ث (الأولى أقصر)."""
    if "plan_hop" in " ".join(sys.argv):   # ⏱️ النوافذُ البينيّة (‏نصفُ القفزة) لقياس تعجيل التنبيه
        return [(max(0.0, t - MIN_W), t) for t in (0.9 + 1.8 * i for i in range(2, int(d / 1.8) + 1)) if t <= d]
    o, t = [], 0.0
    while t + HOP <= d + 1e-9:
        t += HOP
        if t >= min(3.6, 2 * HOP) - 1e-9 or t + HOP > d: o.append((max(0.0, t - MIN_W), t))
    if d - t > 0.3: o.append((max(0.0, d - MIN_W), d))
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--align", required=True); ap.add_argument("--shard", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default="/tmp/ayat"); ap.add_argument("--cli"); ap.add_argument("--local"); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--cli-args", default=""); ap.add_argument("--no-cloud", action="store_true"); ap.add_argument("--plan", default=os.path.join(HERE, "plan.json"))
    a = ap.parse_args(); os.makedirs(a.cache, exist_ok=True)
    k, n = map(int, a.shard.split("/"))
    P = json.load(open(a.plan, encoding="utf-8")); SUR.update(P.get("surahs", {})); items = P["items"][k::n]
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
            lt = None; ls = []
            for lm in (a.local or "").split(",") if a.cli else []:
                sf.write("/tmp/w.wav", seg, SR, subtype="PCM_16")
                r = subprocess.run([a.cli, "-m", lm, "-f", "/tmp/w.wav", "-l", "ar", "-t", "4", "-bo", "1", "-bs", "1", "-nt", "-np"] + a.cli_args.split(), capture_output=True, text=True, errors="replace", timeout=120)
                ls.append(" ".join(r.stdout.split()))
            if ls: lt = ls[0]
            wins.append([round(s, 2), round(e, 2), cw, lt] + ls[1:])
        res.append({"id": it["id"], "dur": round(d, 2), "marks": marks, "wins": wins})
        print(it["id"], f"{d:.0f}ث {len(wins)} نافذة في {time.time()-t0:.0f}ث", flush=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
