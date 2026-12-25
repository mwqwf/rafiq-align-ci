#!/usr/bin/env python3
"""قياسُ زمن «اسأل» على الخادم الحيّ كما يراه التطبيق (بلا سرّ): أجهزةُ قياسٍ مؤقّتة تُسجَّل ثم تُحذف.
المراحل: اسم النطاق · الاتصال · التشفير · أوّلُ بايت · أوّلُ حدث (سطر الحالة) · الجوابُ الكامل. الناتج: ops/out/ask_speed/<الوسم>.json"""
import http.client, json, socket, ssl, sys, time, uuid
from pathlib import Path

HOST = "mushafak-api.mushafak.workers.dev"
UA = "Mushafak-QA/1.0"
CTX = ssl.create_default_context()
ms = lambda a, b: round((b - a) * 1000)


class Conn:
    def __init__(self):
        t0 = time.perf_counter()
        ip = socket.getaddrinfo(HOST, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4]
        t1 = time.perf_counter()
        s = socket.create_connection(ip, 60)
        t2 = time.perf_counter()
        self.s = CTX.wrap_socket(s, server_hostname=HOST)
        t3 = time.perf_counter()
        self.phases = {"dns": ms(t0, t1), "tcp": ms(t1, t2), "tls": ms(t2, t3)}
        self.c = http.client.HTTPConnection(HOST)
        self.c.sock = self.s
        self.s.settimeout(180)

    def close(self):
        try: self.c.close()
        except Exception: pass


def call(method, path, body=None, tok=None, hdr=None, conn=None):
    """يعيد (الحالة، الجسم، الأزمنة). اتصالٌ جديدٌ لكلّ نداء كالتطبيق، إلا إن مُرّر conn."""
    t0 = time.perf_counter()
    own = conn is None
    try:
        conn = conn or Conn()
        t = dict(conn.phases) if own else {"reused": True}
        h = {"content-type": "application/json; charset=utf-8", "user-agent": UA, **(hdr or {})}
        if tok: h["authorization"] = "Bearer " + tok
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        conn.c.request(method, path, body=data, headers=h)
        r = conn.c.getresponse()
        t["headers"] = ms(t0, time.perf_counter())
        t["colo"] = (r.getheader("cf-ray") or "").split("-")[-1]
        if r.getheader("cf-placement"): t["place"] = r.getheader("cf-placement")
        if "event-stream" in (r.getheader("content-type") or ""):
            ev, out, st = "", None, 0
            t["events"] = []
            while True:
                ln = r.readline()
                if not ln: break
                ln = ln.decode().rstrip("\r\n")
                if ln.startswith("event:"):
                    ev = ln[6:].strip(); t["events"].append([ev, ms(t0, time.perf_counter())])
                elif ln.startswith("data:"):
                    d = ln[5:].strip()
                    if ev == "done": st, out = 200, json.loads(d)
                    elif ev == "fail":
                        j = json.loads(d); st, out = j.get("status", 0), j.get("body")
                elif not ln and out is not None: break
            t["total"] = ms(t0, time.perf_counter())
            conn.close()
            return st, out, t
        raw = r.read()
        t["total"] = ms(t0, time.perf_counter())
        t["bytes"] = len(raw)
        if own: conn.close()
        try: return r.status, json.loads(raw or b"null"), t
        except Exception: return r.status, None, t
    except Exception as e:
        return 0, {"error": type(e).__name__}, {"total": ms(t0, time.perf_counter())}


def device():
    st, d, _ = call("POST", "/v1/device", {"app_version": "ask-eval", "platform": "eval"})
    if st != 200: raise SystemExit(f"تعذّر تسجيل جهاز القياس: {st} {d}")
    return d["token"]


def base(req, out, tok):
    """أساسُ الزمن بلا نموذج: عاملٌ بلا تخزين · قراءةُ KV · D1 · سؤالٌ توجيهيٌّ فقط؛ على اتصالٍ واحدٍ محفوظ، ثم باتصالٍ جديدٍ لكلّ نداء."""
    ask = {"q": req.get("base_q", "ما حكم قراءة المأموم الفاتحة خلف الإمام في الصلاة الجهرية؟"), "lang": "ar", "nomem": True, "ver": 106}
    kinds = [("none", "OPTIONS", "/v1/ai/ask", None, None, None), ("kv", "GET", "/v1/config", None, None, None), ("d1", "GET", "/v1/app/version", None, None, None),
             ("credits", "GET", "/v1/ai/credits", None, tok, None), ("route", "POST", "/v1/ai/ask", ask, tok, {"x-mueen": "route-only"})]
    for mode in ("kept", "new"):
        c = Conn() if mode == "kept" else None
        for i in range(req["base"]):
            for name, m, p, b, k, h in kinds:
                st, _, t = call(m, p, b, k, h, conn=c)
                out["rows"].append({"kind": "base", "mode": mode, "name": name, "http": st, "t": t})
        if c: c.close()
    for mode in ("kept", "new"):
        for k in kinds:
            v = [r["t"] for r in out["rows"] if r.get("kind") == "base" and r["mode"] == mode and r["name"] == k[0]]
            print(mode, k[0], sorted(x.get("headers", -1) for x in v), {x.get("colo") for x in v}, {x.get("place") for x in v}, flush=True)


def iso(req, out):
    """أيبقى العاملُ دافئاً؟ نداءاتٌ متلاصقةٌ على اتصالٍ واحدٍ بلا تخزين، ومقابلَها ردُّ الحافّة نفسِها بلا عامل (/cdn-cgi/trace)."""
    c = Conn()
    for name, m, p, n in (("edge", "GET", "/cdn-cgi/trace", 10), ("worker", "OPTIONS", "/v1/ai/ask", req["iso"]), ("edge", "GET", "/cdn-cgi/trace", 5), ("version", "GET", "/v1/app/version", req.get("iso_ver", 0))):
        v = []
        for _ in range(n):
            st, _, t = call(m, p, conn=c); v.append([st, t.get("headers")])
        out["rows"].append({"kind": "iso", "name": name, "v": v}); print("iso", name, v, flush=True)
    c.close()


def main():
    req = json.loads(Path("ops/ask_speed/request.json").read_text("utf-8"))
    out = {"at": time.strftime("%FT%TZ", time.gmtime()), "tag": req["tag"], "rows": []}
    toks = []
    def tok_new():
        toks.append(device()); return toks[-1]
    try:
        for _ in range(3): out["rows"].append({"kind": "rtt", "t": call("GET", "/v1/app/version")[2]})
        tok = tok_new(); used = {"free": 0, "chip": 0}
        if req.get("base"): base(req, out, tok)
        if req.get("iso"): iso(req, out)
        for q in req["questions"]:
            body = {"q": q["q"], "lang": q.get("lang", "ar"), "nomem": True, "ver": 106}
            if q.get("acct", True): body["acct"] = {"wal": 0, "sub": "none", "pass": False}
            for k in ("ctx", "hist", "via"):
                if q.get(k): body[k] = q[k]
            s0, r0, t0 = call("POST", "/v1/ai/ask", body, tok, {"x-mueen": "route-only"}) if q.get("route", True) else (0, None, {})
            m = (r0 or {}).get("mueen") if isinstance(r0, dict) else None
            row = {"kind": "ask", "id": q["id"], "q": q["q"], "via": q.get("via"), "acct": q.get("acct", True), "route": {"http": s0, "decision": (m or {}).get("decision"), "intent": (m or {}).get("intent"), "ms": t0.get("total")}}
            for i in range(q.get("times", 1)):
                k = "chip" if q.get("via") else "free"
                if used[k] >= (10 if k == "chip" else 5): tok = tok_new(); used = {"free": 0, "chip": 0}
                st, r, t = call("POST", "/v1/ai/ask", body, tok, {"accept": "text/event-stream", "idempotency-key": str(uuid.uuid4())})
                if (m or {}).get("decision") != "serve": used[k] += 1
                run = {"http": st, "t": t}
                if isinstance(r, dict):
                    run["answer"] = {k2: r.get(k2) for k2 in ("status", "declined", "parts", "sources", "topic") if r.get(k2) is not None}
                    run["credits"] = r.get("credits")
                    run["chars"] = sum(len(p.get("text", "")) for p in r.get("parts") or [])
                else: run["error"] = r
                row.setdefault("runs", []).append(run)
                print(q["id"], st, t.get("headers"), t.get("events"), t.get("total"), run.get("chars"), flush=True)
                time.sleep(1)
            out["rows"].append(row)
        # شبكةٌ واحدة: اتصالٌ جديدٌ لكلّ سؤال (كالتطبيق اليوم) مقابل اتصالٍ محفوظ، بسؤالٍ يجيبه المحرّكُ المحلّي في الخادم
        fast = {"q": req.get("net_q", "ما تفسير آية الكرسي"), "lang": "ar", "nomem": True, "ver": 106}
        for i in range(req.get("net_runs", 0)):
            _, _, a = call("POST", "/v1/ai/ask", fast, tok)
            c = Conn(); call("GET", "/v1/app/version", conn=c)
            _, _, b = call("POST", "/v1/ai/ask", fast, tok, conn=c); c.close()
            out["rows"].append({"kind": "net", "new": a, "kept": b})
            print("net", a, b, flush=True)
    finally:
        for t in toks: call("DELETE", "/v1/device", None, t)
        p = Path("ops/out/ask_speed"); p.mkdir(parents=True, exist_ok=True)
        name = req["tag"] + (f"-{sys.argv[1]}" if len(sys.argv) > 1 else "")
        (p / f"{name}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__": main()
