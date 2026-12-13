#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قارئٌ محضٌ: يطبع ترويسة فهرسٍ (كلَّ ما عدا المداخل الثقيلة) لمفاتيحَ في الدلو العامّ ويقارن بين الأوّل وما بعده."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import surah_audio_probe as p

def head(d):
    out = {}
    for k, v in d.items():
        s = json.dumps(v, ensure_ascii=False)
        out[k] = v if len(s) < 1500 or k in ("missing","transform") else f"<{type(v).__name__} len={len(v) if hasattr(v,'__len__') else '?'}>"
    return out

def main(keys):
    hs = []
    for k in keys:
        d, sha = p.load_index(k); h = head(d); hs.append(h)
        print("══", k, sha[:8])
        for kk, v in h.items():
            print(" ", kk, "=", json.dumps(v, ensure_ascii=False)[:5000])
    for kk in sorted(set(hs[0]) | set(hs[-1])):
        if hs[0].get(kk) != hs[-1].get(kk):
            print("≠", kk)

if __name__ == "__main__":
    main(sys.argv[1:])
