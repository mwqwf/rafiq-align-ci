#!/usr/bin/env python3
"""كناري «معين» اليوميّ على GitHub (المستودع العامّ، دقائق مجّانية): يرسل مجسّات `x-mueen: route-only` إلى الخادم الحيّ
(لا نموذج ولا خصم ولا عدّ في serve/seen) ويقارن القرار والنيّة بالمتوقَّع. أيُّ تراجع ⇒ خروجٌ 1 ويُلخَّص في GITHUB_STEP_SUMMARY.
المجسّات أسئلةٌ كتبناها نحن لا أسئلة مستخدمين، ولا رموز ولا أسرار تُطبع."""
import json, os, sys, time, urllib.request, urllib.error
from pathlib import Path
BASE = "https://mushafak-api.mushafak.workers.dev"; UA = "Mushafak-QA/1.0"
def post(path, body=None, tok=None, hdr=None, method="POST"):
    h = {"Content-Type": "application/json", "User-Agent": UA, **(hdr or {})}
    if tok: h["Authorization"] = "Bearer " + tok
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body, ensure_ascii=False).encode(), headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, None
    except Exception as e: return 0, {"error": type(e).__name__}
def main():
    probes = json.loads((Path(__file__).parent / "probes.json").read_text("utf-8"))["probes"]
    def reg():
        st, d = post("/v1/device", {"app_version": "qa-2.0", "platform": "qa"})
        return (d or {}).get("token") if st == 200 and isinstance(d, dict) else None
    tok = reg()
    if not tok: print("تعذّر تسجيل جهاز القياس"); return 2
    bad = []; t0 = time.time(); used = 0
    try:
        for p in probes:
            # سقفُ الخادم يقطع بعد ~240 نداءً للجهاز الواحد (429): جهازُ قياسٍ جديدٌ كلَّ 150 مجسّاً (يُحذف القديم)
            if used >= 150:
                post("/v1/device", None, tok, method="DELETE"); tok = reg() or tok; used = 0
            used += 1
            body = {"q": p["q"], "lang": "ar", **({"ctx": p["ctx"]} if p.get("ctx") else {}), **({"hist": p["hist"]} if p.get("hist") else {})}
            s, r = post("/v1/ai/ask", body, tok, {"x-mueen": "route-only"})
            if s == 429: time.sleep(20); s, r = post("/v1/ai/ask", body, tok, {"x-mueen": "route-only"})
            m = (r or {}).get("mueen") if isinstance(r, dict) else None
            dec, it, ws = (m or {}).get("decision"), (m or {}).get("intent"), (m or {}).get("wouldServe")
            # dataDependent: التمرير يقع عند جلب البيانات لا عند التوجيه، والتوجيه وحده يعطي serve
            ok = s == 200 and ((dec == "serve" and p.get("dataDependent")) or (dec == p["decision"] and (p["decision"] == "pass" or (it == p.get("intent") and ws is True))))
            if not ok: bad.append((p["q"], p["decision"], p.get("intent"), s, dec, it))
            time.sleep(0.3)
    finally:
        post("/v1/device", None, tok, method="DELETE")
    line = f"كناري معين: {len(probes) - len(bad)}/{len(probes)} مجسّاً سليماً في {time.time() - t0:.0f}ث"
    print(line)
    for b in bad: print("  ✗", b)
    sm = os.environ.get("GITHUB_STEP_SUMMARY")
    if sm:
        with open(sm, "a", encoding="utf-8") as f:
            f.write(f"## {line}\n" + "".join(f"- ✗ `{b[0]}` متوقَّع {b[1]}/{b[2]} فجاء HTTP {b[3]} {b[4]}/{b[5]}\n" for b in bad))
    return 1 if bad else 0
if __name__ == "__main__": sys.exit(main())
