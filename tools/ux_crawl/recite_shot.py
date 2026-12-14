#!/usr/bin/env python3
"""📸 لقطتان بالدقّة الكاملة لمراجعة 2.2.4 (Infinix HOT 50i، 720×1612): صفحةُ المصحف، وصفحةُ «سمّع» أثناء المتابعة.
المخرج: OUT/full/*.jpg و OUT/full/notes.txt."""
import os
import subprocess
import sys
import time

PKG = "com.mushafak.app"
ACT = f"{PKG}/com.ali.rafiq.MainActivity"
OUT = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "ux", "full")
os.makedirs(OUT, exist_ok=True)
NOTES = open(os.path.join(OUT, "notes.txt"), "w", encoding="utf-8")


def sh(c, t=60):
    try:
        return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout
    except subprocess.TimeoutExpired:
        return ""


def shot(name):
    png = os.path.join(OUT, name + ".png")
    sh(f"adb exec-out screencap -p > '{png}'")
    sh(f"python3 -c \"from PIL import Image;Image.open('{png}').convert('RGB').save('{png[:-4]}.jpg',quality=82)\"")
    os.remove(png)
    NOTES.write(f"{name}: {sh('adb shell wm size').strip()} · {sh('adb shell wm density').strip()}\n")


sh(f"adb shell cmd locale set-app-locales {PKG} --locales ar")
sh(f"adb shell am start -W -n {ACT}"); time.sleep(30)
shot("1_mushaf")
sh(f"adb shell am force-stop {PKG}")
# 🎧 حقنةُ تلاوةٍ عامّة (الحصري، البقرة 1–5 من everyayah) بدل الميكروفون: بناءُ debug يقرأ files/tasmi_inject.wav،
#    والمُنصت على الجهاز (tasmiCloud off) فلا يُحسب شيءٌ على سقف الخادم العامّ.
wav = "/tmp/inj.wav"
parts = []
for a in range(1, 6):
    mp3 = f"/tmp/002{a:03d}.mp3"
    sh(f"curl -fsSL -A 'Mozilla/5.0' -o {mp3} https://everyayah.com/data/Husary_64kbps/002{a:03d}.mp3", 120)
    if os.path.exists(mp3) and os.path.getsize(mp3) > 1000:
        parts.append(mp3)
NOTES.write(f"مقاطع الحقنة: {len(parts)}\n")
if parts:
    lst = "/tmp/inj.txt"
    open(lst, "w").write("".join(f"file '{m}'\n" for m in parts))
    ff = sh("command -v ffmpeg").strip()
    if not ff:  # المشغّل بلا ffmpeg: نسخةٌ ثابتة من حزمة imageio-ffmpeg
        sh("python3 -m pip install -q imageio-ffmpeg", 300)
        ff = sh("python3 -c 'import imageio_ffmpeg as m;print(m.get_ffmpeg_exe())'").strip()
    NOTES.write("ffmpeg: " + (ff or "غائب") + "\n")
    sh(f"{ff or 'ffmpeg'} -loglevel error -y -f concat -safe 0 -i {lst} -ac 1 -ar 16000 -c:a pcm_s16le {wav}", 120)
    NOTES.write("ملف الحقنة محلياً: " + str(os.path.getsize(wav) if os.path.exists(wav) else "غائب") + "\n")
    r = subprocess.run(f"adb shell run-as {PKG} sh -c \"'cat > files/tasmi_inject.wav'\" < {wav}",
                       shell=True, capture_output=True, text=True, timeout=120)
    NOTES.write("نسخ الحقنة: " + (r.stderr.strip()[:200] or "بلا خطأ") + "\n")
    NOTES.write("حجم الحقنة على الجهاز: " + sh(f"adb shell run-as {PKG} stat -c %s files/tasmi_inject.wav 2>&1").strip() + "\n")
sh(f"adb shell am start -W -n {ACT} --es setRiwaya hafs --es tasmiCloud off --ez openReciteWithMe true --ez autoRecite true")
for i, t in enumerate((20, 15, 15)):
    time.sleep(t)
    shot(f"{2 + i}_recite_follow_{20 + 15 * i}s")
crash = [l for l in sh("adb logcat -d -b crash").splitlines() if PKG in l or "FATAL" in l]
NOTES.write("انهيار: " + ("\n".join(crash[-5:]) if crash else "لا") + "\n")
NOTES.close()
