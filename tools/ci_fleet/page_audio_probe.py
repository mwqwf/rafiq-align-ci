#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مسبارُ صوتِ صفحةٍ عامّة — قراءةٌ محضة (‏2026-12-14، بحثُ مصدرٍ كاملٍ لسورة النور عند العكري).

    python tools/ci_fleet/page_audio_probe.py <رابط صفحة> [--pattern 024\\.mp3]

يجلب الصفحةَ، ويستخرج أوّلَ رابط mp3 يطابق النمط، ثم يطلب رأسَ الملفّ (‏Range: bytes=0-65535) ليقرأ
الحجمَ الكامل من `Content-Range`/`Content-Length` ومعدّلَ البتّ من أوّل إطار MPEG، فيقدّر المدّة.
⛔ لا يطبع الرابطَ بسلسلة استعلامه (‏قد تحمل توقيعاً)، ولا ينزّل الملفّ كاملاً، ولا يكتب شيئاً.
"""
import argparse, html, re, sys, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (QuranRafiq tools)"}
BR = {1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]}


def bitrate(buf):
    i = 0
    if buf[:3] == b"ID3":
        size = (buf[6] << 21) | (buf[7] << 14) | (buf[8] << 7) | buf[9]
        i = 10 + size
    while i + 4 < len(buf):
        if buf[i] == 0xFF and (buf[i + 1] & 0xE0) == 0xE0:
            ver, layer = (buf[i + 1] >> 3) & 3, (buf[i + 1] >> 1) & 3
            if ver == 3 and layer == 1:
                return BR[1][buf[i + 2] >> 4]
        i += 1
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--pattern", default=r"\.mp3")
    a = ap.parse_args()
    if urllib.parse.urlsplit(a.page).scheme != "https":
        raise SystemExit("⛔ https فقط")
    with urllib.request.urlopen(urllib.request.Request(a.page, headers=UA), timeout=30) as r:
        page = r.read(3_000_000).decode("utf-8", "replace")
    links = [html.unescape(u) for u in re.findall(r'https://[^"\'\s<>]+?\.mp3[^"\'\s<>]*', page)]
    links = [u for u in links if re.search(a.pattern, urllib.parse.urlsplit(u).path)]
    if not links:
        raise SystemExit("لا رابطَ mp3 يطابق النمط في الصفحة")
    u = links[0]
    sp = urllib.parse.urlsplit(u)
    print("المضيف والمسار:", sp.netloc + sp.path, "· بتوقيع" if sp.query else "")
    req = urllib.request.Request(u, headers={**UA, "Range": "bytes=0-65535"})
    with urllib.request.urlopen(req, timeout=60) as r:
        cr, cl = r.headers.get("Content-Range"), r.headers.get("Content-Length")
        head = r.read(65536)
    total = int(cr.rsplit("/", 1)[1]) if cr and "/" in cr else (int(cl) if cl else None)
    kb = bitrate(head)
    print("الحجم:", total, "بايت · معدّل البتّ:", kb, "ك.ب/ث")
    if total and kb:
        print(f"المدّة المقدّرة: {total * 8 / (kb * 1000):.0f} ث")


if __name__ == "__main__":
    main()
