#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قارئٌ محضٌ: يطبع audioSha256 الكاملة وfileRef لسورٍ من فهرسٍ في الدلو (الرابط العامّ). لا كتابة."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import surah_audio_probe as p

def main(argv):
    key, surahs = argv[0], [int(x) for x in argv[1].split(",")]
    d, _ = p.load_index(key)
    for s in surahs:
        print(f"س{s} audioSha256={d['audioSha256'][s-1]}")
if __name__ == "__main__":
    main(sys.argv[1:])
