#!/usr/bin/env python3
"""مخرجاتُ نموذج الفونيمات المتدفّق (munsit-1.0، ONNX int8) إطاراً إطاراً على مقاطع القياس نفسِها. أرقامٌ لا نصّ؛ والحكمُ يُعاد خارج هذا المستودع."""
import argparse, json, os, time, zipfile
import numpy as np, onnxruntime as ort, bench as B
SR = 16000


def fbank(x):
    """fbank كالدي: 80 بُعداً، 25/10 م.ث، snip_edges=false، povey، بلا dither."""
    n = len(x); nf = (n + 80) // 160
    k = np.arange(400); w = (0.5 - 0.5 * np.cos(2 * np.pi * k / 399)) ** 0.85
    mel = lambda f: 1127.0 * np.log(1.0 + np.asarray(f, float) / 700.0)
    lo, hi = mel(20.0), mel(7600.0); d = (hi - lo) / 81; fm = mel(SR / 512 * np.arange(257)); bk = np.zeros((80, 257))
    for m in range(80):
        l, c, r = lo + m * d, lo + (m + 1) * d, lo + (m + 2) * d
        bk[m] = np.where((fm > l) & (fm < r), np.where(fm <= c, (fm - l) / (c - l), (r - fm) / (r - c)), 0)
    bk[:, 256] = 0
    ix = np.arange(nf)[:, None] * 160 - 120 + k[None]
    ix = np.where(ix < 0, -ix - 1, ix); ix = np.clip(np.where(ix >= n, 2 * n - ix - 1, ix), 0, n - 1)
    f = x[ix].astype(np.float64); f -= f.mean(1, keepdims=True)
    f = np.concatenate([f[:, :1] * 0.03, f[:, 1:] - 0.97 * f[:, :-1]], 1) * w
    return np.log(np.maximum((np.abs(np.fft.rfft(f, 512)) ** 2) @ bk.T, 1.1920929e-07)).astype(np.float32)


class M:
    def __init__(s, p):
        o = ort.SessionOptions(); o.intra_op_num_threads = 4; s.s = ort.InferenceSession(p, o, providers=["CPUExecutionProvider"])
        m = s.s.get_modelmeta().custom_metadata_map; s.T, s.hop = int(m["T"]), int(m["decode_chunk_len"]); s.ins = s.s.get_inputs()

    def zero(s): return [np.zeros([d if isinstance(d, int) else 1 for d in i.shape], np.int64 if "int64" in i.type else np.float32) for i in s.ins[1:]]

    def run(s, x):
        f = fbank(np.concatenate([x, np.zeros(int(0.6 * SR), np.float32)])); f = np.concatenate([f, np.repeat(f[-1:], s.T, 0)]); st, out, p = s.zero(), [], 0
        end = int(len(x) / SR * 100) + 60
        while p + s.T <= len(f) and p < end:
            o = s.s.run(None, {"x": f[p:p + s.T][None], **{i.name: v for i, v in zip(s.ins[1:], st)}}); out.append(o[0][0]); st = o[1:]; p += s.hop
        return np.concatenate(out)


def causal(m, x, ws, seg):
    """بثٌّ متّصلٌ رخيص (‏كلُّ قطعةٍ تُفكّ مرّةً) بعلاجَي الركود: رجوعُ `MunsitStreamer` إلى آخر قطعةٍ بثّت بحالةٍ جديدة، و[seg]>0: حالةٌ جديدةٌ كلَّ
    seg قطعةٍ بإحماء 4 قطع. المخرَجُ لكلّ نافذةٍ ما كان متاحاً عند نهايتها."""
    f = fbank(np.concatenate([x, np.zeros(int(0.6 * SR), np.float32)])); T, H = m.T, m.hop; n = len(x) // 160
    en = np.sqrt((x[:n * 160].reshape(-1, 160).astype(np.float64) ** 2).mean(1) + 1e-12); names = [i.name for i in m.ins[1:]]
    run = lambda p, st: (lambda o: (o[0][0], o[1:]))(m.s.run(None, {"x": f[p:p + T][None], **dict(zip(names, st))}))
    lp, st, k, le, rw, cost, out, base = [], m.zero(), 0, -1, set(), 0, [], 0
    for s0, e0 in ws:
        while k * H + T <= min(int(e0 * 100), len(f)):
            if seg and k - base >= seg and k >= 4:      # حالةٌ جديدةٌ محمّاةٌ بأربع قطعٍ سابقة
                st = m.zero(); base = k
                for j in range(k - 4, k): _, st = run(j * H, st); cost += 1
            y, st = run(k * H, st); cost += 1; del lp[k:]; lp.append(y); em = (y.argmax(1) != 0).any()
            if em: le = k
            hi = min(n, k * H + T); a = le * H + T
            if le >= 0 and le not in rw and le != k and hi - a >= 100:
                p90 = np.percentile(en[:hi], 90)
                if p90 > 1e-3 and (en[a:hi] > 0.25 * p90).mean() >= 0.5: rw.add(le); k = le + 1; st = m.zero(); base = k; le = -1; continue
            k += 1
        z = np.concatenate(lp[:k]) if k else np.zeros((0, 56), np.float32); out.append(z[int(s0 / 0.04):])
    return out, cost


def snr(x):
    """مرآةُ `NoiseGate.snrDb`: مئين 95 ÷ مئين 1 لطاقات إطارات 512 عيّنة."""
    e = (x[:len(x) // 512 * 512].reshape(-1, 512).astype(np.float64) ** 2).mean(1); e = np.sort(e[e > 1e-9]); k = len(e) - 1
    return round(float(10 * np.log10(e[int(.95 * k)] / e[int(.01 * k)])), 1) if k > 8 else None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("align", "shard", "out", "model", "plan"): ap.add_argument("--" + k, required=True)
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--seg", type=int, default=-1); ap.add_argument("--noise", type=int, default=-1); a = ap.parse_args(); os.makedirs("/tmp/ayat", exist_ok=True); m = M(a.model)
    k, n = map(int, a.shard.split("/")); its = json.load(open(a.plan, encoding="utf-8"))["items"][k::n]; res, meta = {}, []
    for it in its[:a.limit or None]:
        t = time.time(); it = {**it, "noise": a.noise} if a.noise >= 0 else it
        try: b, why = B.build(it, a.align, "/tmp/ayat")
        except Exception as e: b, why = None, "err:" + str(e)[:80]
        if b is None: print("تخطّي", it["id"], why, flush=True); continue
        x, marks = b; x = x[:int(B.MAX_S * SR)].astype(np.float32); u = time.time(); d = len(x) / SR; ws = B.windows(d)
        # نافذةٌ بحالةٍ جديدة كلَّ مرّة (‏6ث كلَّ 1.8ث كنوافذ المتابعة): الحالةُ الممتدّةُ تعلق بعد المدّ الطويل فتبتلع ثوانيَ من الكلام
        o, c = causal(m, x, ws, a.seg) if a.seg >= 0 else ([m.run(x[int(s0 * SR):int(e0 * SR)]) for s0, e0 in ws], 0)
        o = [z if len(z) else np.full((1, 56), -12, np.float32) for z in o]; lp = np.concatenate(o); q = np.clip(np.round(-lp * 12), 0, 144)
        q = np.where(q > 48, q // 8 * 8, q) if a.seg >= 0 else q; res[it["id"]] = q.astype(np.uint8); meta.append([it["id"], round(d, 2), marks, [[round(s0, 3), round(e0, 3), len(z)] for (s0, e0), z in zip(ws, o)], snr(x)])
        print(it["id"], lp.shape, f"{len(x)/SR:.0f}ث قطع {c} بناء {u-t:.1f} نموذج {time.time()-u:.1f}", flush=True)
    np.savez_compressed(a.out + ".npz", **res); json.dump(meta, open(a.out + ".json", "w"))
