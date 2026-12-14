#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""معين م٥ — قياس «محدِّد الوحدات»: النموذج يختار معرّفاً من أربع وحدات حرفية أو «none». يعمل على خوادم GitHub عبر مسار
المقعد في عامل mushafak-api (يمرّ عبر ربط AI، ضمن الحصة المجانية: توقّفٌ فوريّ عند 429). المفتاح من سرّ MUEEN_BENCH_KEY."""
import json, os, sys, time, urllib.request, urllib.error
URL = "https://mushafak-api.mushafak.workers.dev/v1/mueen/bench"
KEY = os.environ.get("MUEEN_BENCH_KEY", "")
MODELS = sys.argv[1].split(",") if len(sys.argv) > 1 else ["@cf/qwen/qwen3-30b-a3b-fp8"]
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 50
SYS = ("أنت محدِّد وحدات. تُعطى سؤالاً وأربع وحدات نصّية مرقّمة u1..u4. أجب بمعرّف الوحدة التي تجيب السؤال مباشرةً وتامّةً، "
       "أو none إن لم تجبه أيّ وحدة. لا تكتب غير المعرّف.")
def call(model, prompt):
    body = json.dumps({"model": model, "system": SYS, "prompt": prompt, "max_tokens": 16, "temperature": 0}).encode()
    req = urllib.request.Request(URL, body, {"x-bench-key": KEY, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.load(r)
    except urllib.error.HTTPError as e: return e.code, {"error": e.read().decode()[:200]}
def main():
    if not KEY: sys.exit("لا سرّ MUEEN_BENCH_KEY")
    data = json.load(open("ops/mueen_m5/bench_set.json"))["items"][:LIMIT]
    out = {"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "models": {}}
    stop = False
    for m in MODELS:
        ok = n = neurons = 0; wrong_serve = 0; none_ok = none_n = 0; ms = 0; errs = []
        for it in data:
            opts = "\n".join(f"{o['id']}: {o['text']}" for o in it["options"])
            st, r = call(m, f"السؤال: {it['q']}\nالوحدات:\n{opts}\nالجواب:")
            if st == 429: stop = True; errs.append("429"); break
            if st != 200: errs.append(f"{st}:{r.get('error','')[:80]}"); continue
            txt = (r.get("text") or "").strip().lower(); pick = next((t for t in ("u1", "u2", "u3", "u4", "none") if t in txt), "?")
            n += 1; neurons += r.get("neurons") or 0; ms += r.get("ms") or 0
            if it["answer_id"] == "none":
                none_n += 1; none_ok += pick == "none"; wrong_serve += pick not in ("none", "?")
            else: ok += pick == it["answer_id"]; wrong_serve += pick not in (it["answer_id"], "none", "?")
        out["models"][m] = {"n": n, "correct_pick": ok, "none_correct": none_ok, "none_total": none_n, "wrong_serve": wrong_serve,
                            "neurons": neurons, "avg_ms": round(ms / n) if n else None, "errors": errs[:5]}
        print(m, out["models"][m], flush=True)
        if stop: break
    os.makedirs("ops/mueen_m5/out", exist_ok=True)
    json.dump(out, open(f"ops/mueen_m5/out/result_{time.strftime('%Y%m%d_%H%M%S')}.json", "w"), ensure_ascii=False, indent=1)
main()
