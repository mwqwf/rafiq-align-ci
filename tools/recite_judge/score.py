#!/usr/bin/env python3
"""التحقق الصوتي من الكلمة المشكوك فيها بنموذج الجهاز نفسه: هل يحتمل الصوتُ كلمةَ المصحف في موضعها؟
لكل موضع: لوغاريتم احتمال النص بالكلمة، وبحذفها، واحتمالُ الكلمة وحدها، وكلُّ ذلك بصوتٍ صامت (سابقةُ اللغة) لطرحها.
المخرج أرقامٌ ونصُّ التفريغ الحرّ فقط."""
import argparse, json, os, random, time
import numpy as np, torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor
import bench
from bench import SR, HERE, build, timings, bounds, RECITERS
CTX = 4


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--align", required=True); ap.add_argument("--shard", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--models", default="tarteel-ai/whisper-tiny-ar-quran,tarteel-ai/whisper-base-ar-quran"); ap.add_argument("--neg", type=int, default=12); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(); os.makedirs("/tmp/ayat", exist_ok=True); k, n = map(int, a.shard.split("/")); torch.set_num_threads(4)
    items = [i for i in json.load(open(os.path.join(HERE, "plan.json"), encoding="utf-8"))["items"] if i["kind"] in ("subst", "omit", "twin", "clean", "plain")][k::n]
    if a.limit: items = items[:a.limit]
    W = json.load(open(os.path.join(HERE, "words.json"), encoding="utf-8")); res = []; ms = {}
    for m in a.models.split(","):
        ms[m.split("/")[1]] = (WhisperProcessor.from_pretrained(m), WhisperForConditionalGeneration.from_pretrained(m).eval())
    for it in items:
        t0 = time.time()
        try: b, why = build(it, a.align, "/tmp/ayat")
        except Exception as e: b, why = None, str(e)[:80]
        if b is None: print("تخطّي", it["id"], why, flush=True); continue
        x, marks = b; T = timings(a.align, RECITERS[it["rec"]]); said = []; cut = None
        for q, ((flat, f, to, p0, p1, off), (s, y, cnt, raw)) in enumerate(zip(marks, it["src"])):
            t = bounds(T.get((s, y), []) or [[0, 1, 0, 0]], cnt, raw)
            for w in range(f, to):
                tt = t[w] if t else None
                said.append((W[str(flat)][w], None if tt is None else (p0 + tt[0] - off, p0 + tt[1] - off)))
            if q == 1 and it["kind"] in ("subst", "omit", "twin"): cut = len(said)
        cases = []
        if it["kind"] in ("subst", "omit", "twin"):
            ref = W[str(it["flat"])][it["segs"][1][2]]
            r0 = cut if it["kind"] == "omit" else cut + 1
            cases.append((1, cut, r0, ref))
        else:
            rng = random.Random(it["id"]); c = [j for j in range(CTX, len(said) - CTX)]; rng.shuffle(c)
            cases += [(0, j, j + 1, said[j][0]) for j in c[:a.neg]]
        for bad, l1, r0, ref in cases:
            L, R = said[max(0, l1 - CTX):l1], said[r0:r0 + CTX]
            if not L or not R or L[0][1] is None or R[-1][1] is None: continue
            s0, s1 = max(0, L[0][1][0] - 0.08), min(len(x) / SR, R[-1][1][1] + 0.12)
            if not 1.0 < s1 - s0 < 14: continue
            seg = x[int(s0 * SR):int(s1 * SR)]; lt = [w[0][0] for w in L]; rt = [w[0][0] for w in R]
            row = {"id": it["id"], "kind": it["kind"], "bad": bad, "j": l1, "rec": it["rec"], "noise": it["noise"] or 0, "ref": ref[0], "said": "" if l1 == r0 else said[l1][0][0], "sec": round(s1 - s0, 2)}
            for name, (proc, M) in ms.items():
                tok = proc.tokenizer; pre = tok.convert_tokens_to_ids(["<|startoftranscript|>", "<|ar|>", "<|transcribe|>", "<|notimestamps|>"]); eot = tok.eos_token_id
                enc = lambda ws: tok(" ".join(ws), add_special_tokens=False).input_ids
                hy = [(enc(lt), enc(lt + [f]), enc(lt + [f] + rt)) for f in ref] + [(None, None, enc(lt + rt))]
                if l1 != r0 and bad: hy.append((None, None, enc(lt + [said[l1][0][0]] + rt)))
                ln = max(len(h[2]) for h in hy) + len(pre) + 1
                ids = torch.full((len(hy), ln), eot)
                for z, h in enumerate(hy): q = pre + h[2]; ids[z, :len(q)] = torch.tensor(q)
                ft = proc.feature_extractor([seg, np.zeros_like(seg)], sampling_rate=SR, return_tensors="pt").input_features
                with torch.no_grad():
                    eo = M.model.encoder(ft).last_hidden_state; fe = {}
                    for tag, e in (("a", eo[:1]), ("z", eo[1:])):
                        lp = torch.log_softmax(M(encoder_outputs=(e.expand(len(hy), -1, -1),), decoder_input_ids=ids).logits.float(), -1)
                        o = []
                        for z, h in enumerate(hy):
                            seq = h[2] + [eot]; v = [lp[z, len(pre) - 1 + i, c].item() for i, c in enumerate(seq)]
                            w = v[len(h[0]):len(h[1])] if h[0] is not None else []
                            o.append([round(sum(v), 2), round(sum(w), 2), round(min(w), 2) if w else 0, len(w)])
                        fe[tag] = o
                    q = torch.tensor([pre]); sc = 0.0; gt = []
                    for _ in range(48):
                        lp = torch.log_softmax(M(encoder_outputs=(eo[:1],), decoder_input_ids=q).logits[0, -1].float(), -1); c = int(lp.argmax()); sc += lp[c].item()
                        if c == eot: break
                        gt.append(c); q = torch.cat([q, torch.tensor([[c]])], 1)
                row[name] = {"nf": len(ref), **fe, "g": round(float(sc), 2), "gt": tok.decode(gt, skip_special_tokens=True).strip()}
            res.append(row)
        print(it["id"], len(cases), f"{time.time()-t0:.0f}ث", flush=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
