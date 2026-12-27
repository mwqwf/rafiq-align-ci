#!/usr/bin/env python3
"""سورُ القرّاء الذين لا فهرسَ آياتٍ لهم، ومددُها. أرقامٌ وروابطُ عامّة فقط."""
import json, os, subprocess, urllib.request
if not os.environ["SH"].startswith("0/"): raise SystemExit(0)
a = json.loads(urllib.request.urlopen(urllib.request.Request("https://mp3quran.net/api/v3/reciters?language=ar", headers={"User-Agent": "Mozilla/5.0 (recite bench)"}), timeout=60).read())
o = []
for r in a["reciters"]:
    for m in r["moshaf"]:
        k = r["name"] + m["name"]
        if any(x in r["name"] for x in ("صابر", "ديبان", "السلطني", "مصطفى غربي")) and any(x in m["name"] for x in ("السوسي", "شعبة", "الدوري عن أبي عمرو")): o.append([r["name"], m["name"], m["server"], [int(s) for s in m["surah_list"].split(",")]])
for x in o:
    D = {}
    for s in [s for s in x[3] if s >= 36]:
        p = subprocess.run(["ffprobe", "-v", "error", "-user_agent", "Mozilla/5.0 (recite bench)", "-show_entries", "format=duration", "-of", "csv=p=0", f"{x[2]}{s:03d}.mp3"], capture_output=True, text=True, timeout=90)
        try: D[s] = round(float(p.stdout))
        except ValueError: D[s] = -1
    x.append(D); print(x[0], x[1], len(x[3]), flush=True)
json.dump(o, open("ops/out/recite_iq/survey2.json", "w"), ensure_ascii=False)
