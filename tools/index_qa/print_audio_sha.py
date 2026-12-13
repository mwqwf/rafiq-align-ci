#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قارئٌ محضٌ: يطبع audioSha256 الكاملة لسورٍ من فهرسٍ في الدلو، ثمّ بصمةَ مرآة الدلو العامّة
(`audio/<riwaya>/<id>/NNN.mp3`) وحجمَها وإدخالَ manifest إن وُجد. لا كتابة ولا سرّ."""
import hashlib, json, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import surah_audio_probe as p

def main(argv):
    key, surahs = argv[0], [int(x) for x in argv[1].split(",")]
    d, _ = p.load_index(key)
    rid = Path(key).name.split(".")[0]; riw = Path(key).parent.name
    if riw == "qalun" or True:
        pass
    for s in surahs:
        print(f"س{s} indexed={d['audioSha256'][s-1]}")
        m = f"{p.PUBLIC}/audio/{riw}/{rid}/{s:03d}.mp3"
        try:
            b = p.http(m).read()
            print(f"   mirror size={len(b)} sha={hashlib.sha256(b).hexdigest()}")
        except Exception as e:
            print(f"   mirror ✗ {str(e)[:100]}")
    try:
        mf = json.loads(p.http(f"{p.PUBLIC}/audio/{riw}/manifest.json").read())
        ent = mf.get(rid) or (mf.get("reciters") or {}).get(rid)
        print("manifest:", json.dumps(ent, ensure_ascii=False)[:1500])
    except Exception as e:
        print("manifest ✗", str(e)[:100])

if __name__ == "__main__":
    main(sys.argv[1:])
