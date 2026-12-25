#!/usr/bin/env python3
"""جردُ القرّاء العامّين لكلّ رواية، لاختيار عيّنة قياسٍ لم يُضبط عليها شيء. أسماءٌ وروابطُ عامّة فقط."""
import json, os, re, urllib.request
if not os.environ["SH"].startswith("0/"): raise SystemExit(0)
def g(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (recite bench)"}), timeout=60).read().decode("utf8", "replace")
    except Exception as e: return "ERR " + str(e)[:80]
o = {}; a = g("https://mp3quran.net/api/v3/reciters?language=ar")
o["mp3"] = [[r["id"], r["name"], m["name"], m["server"], m["surah_total"]] for r in json.loads(a)["reciters"] for m in r["moshaf"]] if a[0] == "{" else a[:200]
o["ea"] = [[v.get("subfolder"), v.get("name")] for v in json.loads(g("https://everyayah.com/data/recitations.js")).values() if isinstance(v, dict)]
B = "https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev/"
t = g(B + "catalog/reciters.json"); d = json.loads(t) if t[0] in "[{" else None
o["app"] = [{k: r.get(k) for k in ("id", "name", "nameAr", "riwaya", "ayahCertified", "timings")} for r in (d.get("reciters", d) if isinstance(d, dict) else d)] if d else t[:200]
t = g(B + "packages/catalog.json"); o["idx"] = sorted(set(re.findall(r"timings/[a-z]+/[\w\-]+\.jz", t))) or t[:200]
json.dump(o, open("ops/out/recite_iq/survey.json", "w"), ensure_ascii=False, separators=(",", ":")); print({k: len(v) for k, v in o.items()})
