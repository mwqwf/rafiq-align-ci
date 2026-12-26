#!/usr/bin/env python3
"""التحقق الصوتي كما يسمع التطبيق: نوافذ 6ث كلَّ 1.8ث بحدودها المبتورة، ونصُّ نموذج الجهاز نفسُه دليلُ الموضع.
لكل نافذة: يُحاذى تفريغُ الجهاز على المتوقَّع من المصحف، ثم يُقسَر النموذج على نصّ المصحف بين أول مرساة وآخرها (وما بعدها إن سُمع شيء)،
ويُقاس لكل كلمة لوغاريتمُ احتمالها بالصوت ناقصَ احتمالها بلا صوت."""
import argparse, gzip, json, os, re, time
import numpy as np, torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor
from bench import SR, HERE, build
norm = lambda w: re.sub("[^ء-ي]", "", re.sub("[أإآٱ]", "ا", re.sub("[ًٌٍَُِّْٰـ]", "", w)))


def eq(forms, x):
    return any(f == x or (len(f) >= 5 and abs(len(f) - len(x)) <= 1 and dist(f, x) <= max(1, len(f) // 5)) for f in forms)


def dist(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        c = [i]
        for j, y in enumerate(b, 1): c.append(min(p[j] + 1, c[-1] + 1, p[j - 1] + (x != y)))
        p = c
    return p[-1]


def align(h, R):
    n, m = len(h), len(R); C = np.zeros((n + 1, m + 1)); O = np.zeros((n + 1, m + 1), int)
    for i in range(1, n + 1): C[i, 0] = i; O[i, 0] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            b, o = C[i - 1, j - 1] + (0 if eq(R[j - 1], h[i - 1]) else 1.4), 1
            if C[i - 1, j] + 1 < b: b, o = C[i - 1, j] + 1, 2
            if C[i, j - 1] + .9 < b: b, o = C[i, j - 1] + .9, 3
            C[i, j], O[i, j] = b, o
    j = int(max(range(m + 1), key=lambda q: (-C[n, q], q))); i = n; at = {}
    while i > 0:
        o = O[i, j]
        if o == 1:
            if eq(R[j - 1], h[i - 1]): at[j - 1] = i - 1
            i -= 1; j -= 1
        elif o == 2: i -= 1
        else: j -= 1
    return at


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--align", required=True); ap.add_argument("--shard", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="tarteel-ai/whisper-tiny-ar-quran"); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(); os.makedirs("/tmp/ayat", exist_ok=True); k, n = map(int, a.shard.split("/")); torch.set_num_threads(4)
    items = [i for i in json.load(open(os.path.join(HERE, "plan.json"), encoding="utf-8"))["items"] if i["kind"] in ("subst", "omit", "twin", "clean", "plain")][k::n]
    if a.limit: items = items[:a.limit]
    RS = {r["id"]: r for r in json.load(gzip.open(os.path.join(HERE, "../../ops/out/recite_judge/plan.json.gz"), "rt", encoding="utf-8"))}
    W = json.load(open(os.path.join(HERE, "words.json"), encoding="utf-8")); res = []
    P = WhisperProcessor.from_pretrained(a.model); M = WhisperForConditionalGeneration.from_pretrained(a.model).eval(); tok = P.tokenizer
    pre = tok.convert_tokens_to_ids(["<|startoftranscript|>", "<|ar|>", "<|transcribe|>", "<|notimestamps|>"]); eot = tok.eos_token_id
    ftz = P.feature_extractor([np.zeros(SR * 6, np.float32)], sampling_rate=SR, return_tensors="pt").input_features
    with torch.no_grad(): ez = M.model.encoder(ftz).last_hidden_state
    enc = lambda s: tok(s, add_special_tokens=False).input_ids
    for it in items:
        t0 = time.time(); r = RS.get(it["id"])
        if not r or "wins" not in r: continue
        b, why = build(it, a.align, "/tmp/ayat")
        if b is None: continue
        x = b[0]; E = []
        if it["kind"] in ("subst", "omit", "twin"):
            f0 = it["segs"][0]; E = [(f0[0], q) for q in range(f0[1], f0[2])] + [(it["flat"], q) for q in range(len(W[str(it["flat"])]))]
            E += [(s[0], q) for s in it["segs"][1:] if s[0] == it["flat"] + 1 for q in range(s[1], s[2])]
        else:
            E = [(s[0], q) for s in it["segs"] for q in range(s[1], s[2])]
        R = [sorted({norm(f.replace(" ", "")) for f in W[str(f_)][q]}) for f_, q in E]; wo = []
        for wi, (s, e, cw, lt) in enumerate(r["wins"]):
            raw = [w for w in (lt or "").split() if norm(w)]; h = [norm(w) for w in raw]
            if len(h) < 3: continue
            at = align(h, R)
            if len(at) < 3: continue
            ks = sorted(at); r0, r1 = ks[0], ks[-1]
            if r1 - r0 + 1 - len(at) > 6: continue
            ext = max(0, len(h) - 1 - at[r1] - 1); end = min(len(R) - 1, r1 + min(3, ext))
            var = []
            for alt in (0, 1):
                ids = enc(" ".join(raw[:at[r0]])) if at[r0] else []; sp = []
                for q in range(r0, end + 1):
                    f_, w_ = E[q]; fs = W[str(f_)][w_]; txt = raw[at[q]] if q in at else fs[min(alt, len(fs) - 1)]
                    c = enc((" " if ids else "") + txt); sp.append((q, len(ids), len(ids) + len(c))); ids = ids + c
                var.append((ids, sp))
            if var[0][0] == var[1][0]: var = var[:1]
            L = max(len(v[0]) for v in var) + len(pre); D = torch.full((len(var), L), eot)
            for z, v in enumerate(var): q = pre + v[0]; D[z, :len(q)] = torch.tensor(q)
            seg = x[int(s * SR):int(e * SR)]
            ft = P.feature_extractor([seg], sampling_rate=SR, return_tensors="pt").input_features
            with torch.no_grad():
                ea = M.model.encoder(ft).last_hidden_state; out = {}
                la, lz = [torch.log_softmax(M(encoder_outputs=(u.expand(len(var), -1, -1),), decoder_input_ids=D).logits.float(), -1) for u in (ea, ez)]
            for z, (ids, sp) in enumerate(var):
                for q, i0, i1 in sp:
                    g = [la[z, len(pre) - 1 + i, ids[i]].item() for i in range(i0, i1)]; p = [lz[z, len(pre) - 1 + i, ids[i]].item() for i in range(i0, i1)]
                    c = [round(sum(g), 2), round(sum(p), 2), i1 - i0, round(min(g), 2)]
                    if q not in out or c[0] > out[q][0]: out[q] = c
            wo.append([wi, [[*E[q], 1 if q in at else (2 if q > r1 else 0), *out[q]] for q in sorted(out)]])
        res.append({"id": it["id"], "w": wo}); print(it["id"], len(wo), f"{time.time()-t0:.0f}ث", flush=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
