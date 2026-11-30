#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مسحُ **بصمة الصوت** لكلّ فهرسٍ منشور: يُنزَّل ملفُّ كلّ سورةٍ (‏fileRef) ويُحسب sha256 ويُقارن بـ`audioSha256[س−1]`.

    python tools/index_qa/source_sha_sweep.py --out sha-0.json --shard 0/20

⭐ **سببُه (تدقيق 2026-11-30):** jaleel س3 — ملفّ mp3quran استُبدل بعد الفهرسة (‏Last-Modified 2026-10-13، البصمة 12a69efa ≠ المفهرسة
b8f3e18b) فصارت السورةُ كلُّها مزاحةً +33.7ث، و`source_drift_sweep` لم يكشفه: حكمُ `modifiedAfterIndex` يعمّ 14044 ملفّاً (‏إعادةُ رفعٍ
بالبايتات نفسها) فلا يميّز، وحجمُ الملفّ لا مرجعَ له في الفهرس. البصمةُ وحدها حاسمة.
⚖️ قراءةٌ محضة: لا سرَّ ولا دلوَ ولا كتابة؛ الفهارسُ من r2.dev العامّ والصوتُ من مصدره. لا حكمَ آليّاً ولا حجب — تقريرٌ فقط.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

PUBLIC = "https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev"
UA = {"User-Agent": "Mozilla/5.0 (QuranRafiq source-sha-sweep)"}


def get(url, timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)


def sha_of(url, tries=3):
    last = None
    for _ in range(tries):
        try:
            h, n = hashlib.sha256(), 0
            with get(url, timeout=300) as r:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    h.update(b); n += len(b)
            return h.hexdigest(), n, None
        except Exception as ex:                              # noqa: BLE001
            last = f"{type(ex).__name__}: {ex}"[:200]
            time.sleep(5)
    return None, 0, last


def plan(manifest_items, idx_loader, shard):
    """{url: [(riw, rid, surah, expected)]} للشريحة: التجزئةُ بالرابط (‏ملفٌّ مشتركٌ بين فهرسين يُحسب مرّة)."""
    si, sn = shard
    want = {}
    for riw, rid in manifest_items:
        idx = idx_loader(riw, rid)
        shas = idx.get("audioSha256") or []
        refs = {}
        for e in idx.get("entries") or []:
            s = int(str(e["ayahId"]).split(":")[0])
            if e.get("fileRef"):
                refs.setdefault(s, e["fileRef"])
        for s, u in refs.items():
            exp = shas[s - 1] if len(shas) >= s else None
            want.setdefault(u, []).append((riw, rid, s, exp))
    urls = sorted(want)
    return {u: want[u] for u in urls if int(hashlib.md5(u.encode()).hexdigest(), 16) % sn == si}


def verdicts(todo, results):
    rows = []
    for u, users in todo.items():
        got, n, err = results[u]
        for riw, rid, s, exp in users:
            st = "error" if err else ("noExpected" if not exp else ("ok" if got == exp else "MISMATCH"))
            rows.append({"riwaya": riw, "reciter": rid, "surah": s, "url": u, "expected": exp, "got": got,
                         "bytes": n, "status": st, **({"error": err} if err else {})})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--only", default="")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if not a.self_test and not a.out:
        ap.error("--out إلزاميّ")
    if a.self_test:
        sys.exit(self_test())
    si, sn = (int(x) for x in a.shard.split("/"))
    with get(f"{PUBLIC}/timings/manifest.json") as r:
        man = json.loads(r.read())
    items = sorted((x["riwaya"], x["reciterId"]) for x in man["indexes"])
    if a.only:
        keep = {tuple(x.split("/")) for x in a.only.split(",")}
        items = [i for i in items if i in keep]

    def load(riw, rid):
        with get(f"{PUBLIC}/timings/{riw}/{rid}.jz") as r:
            return json.loads(gzip.decompress(r.read()))
    todo = plan(items, load, (si, sn))
    print(f"شريحة {si}/{sn}: {len(todo)} ملفّاً", flush=True)
    res = {}
    with ThreadPoolExecutor(a.workers) as ex:
        for u, v in zip(todo, ex.map(sha_of, todo)):
            res[u] = v
    rows = verdicts(todo, res)
    bad = [r for r in rows if r["status"] == "MISMATCH"]
    err = [r for r in rows if r["status"] == "error"]
    json.dump({"shard": f"{si}/{sn}", "files": len(todo), "rows": rows, "mismatch": bad, "errors": err},
              open(a.out, "w"), ensure_ascii=False)
    print(f"ملفّات {len(todo)} · مطابِق {sum(r['status'] == 'ok' for r in rows)} · مخالِف {len(bad)} · أخطاء {len(err)}")
    for r in bad:
        print(f"MISMATCH {r['riwaya']}/{r['reciter']} س{r['surah']} {r['expected'][:12]} ≠ {r['got'][:12]} {r['url']}")


def self_test():
    idx = {"x": {"audioSha256": ["a" * 64, "b" * 64], "entries": [
        {"ayahId": "1:1", "fileRef": "u1"}, {"ayahId": "1:2", "fileRef": "u1"}, {"ayahId": "2:1", "fileRef": "u2"}]},
        "y": {"audioSha256": ["a" * 64], "entries": [{"ayahId": "1:1", "fileRef": "u1"}]}}
    todo = plan([("hafs", "x"), ("hafs", "y")], lambda r, i: idx[i], (0, 1))
    ok = sorted(todo) == ["u1", "u2"] and len(todo["u1"]) == 2
    rows = verdicts(todo, {"u1": ("a" * 64, 1, None), "u2": ("c" * 64, 1, None)})
    ok &= sorted(r["status"] for r in rows) == ["MISMATCH", "ok", "ok"]
    rows = verdicts({"u2": todo["u2"]}, {"u2": (None, 0, "boom")})
    ok &= rows[0]["status"] == "error"
    parts = [plan([("hafs", "x")], lambda r, i: idx[i], (k, 3)) for k in range(3)]
    ok &= sorted(u for p in parts for u in p) == ["u1", "u2"]
    print("✓ كلّها نجحت" if ok else "✗ فشل")
    return 0 if ok else 1


if __name__ == "__main__":
    main()
