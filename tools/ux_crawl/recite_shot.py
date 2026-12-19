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
ff = ""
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
# 🛑 «أبدِل ثم صحّح» (صحّح الكلمة): الكهف 22 حتى «بعدتهم» ثم «يومئذ» من الحاقّة 16 بصوت القارئ نفسه، سكتةٌ 1.5ث،
#    ثم الصحيحة وتتمّة الآية ثم 23. الحدود (ث) مقيسةٌ لـHusary_128kbps. بالسحابة (يُحسب على الحصّة العامّة بإذن المالك 2026-12-15).
def pcm(name, a=None, b=None):
    mp3 = f"/tmp/{name}.mp3"
    if not os.path.exists(mp3):
        sh(f"curl -fsSL -A 'Mozilla/5.0' -o {mp3} https://everyayah.com/data/Husary_128kbps/{name}.mp3", 120)
    tr = (f"-ss {a} " if a is not None else "") + (f"-to {b} " if b is not None else "")
    r = subprocess.run(f"{ff or 'ffmpeg'} -loglevel error -i {mp3} {tr}-ac 1 -ar 16000 -f s16le -", shell=True, capture_output=True, timeout=120)
    return r.stdout
# جولة ثانية: إبدالٌ بلا تصحيح ثم يواصل القارئ («يومئذ» مكان «بعدتهم» ثم «ما يعلمهم…» والآية 23)، على الجهاز فقط (السحابة موقوفة: كلفة مدفوعة).
for tag, cloud in (("local", "off"), ("local2", "off"), ("local3", "off"), ("clean", "off")):
    try:
        raw = (pcm("018022") if tag == "clean" else pcm("018022", None, 38.73) + pcm("069016", 5.05, 6.23) + pcm("018022", 41.13)) + pcm("018023")
        import wave
        with wave.open("/tmp/sc.wav", "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(raw)
        NOTES.write(f"حقنة الإبدال {tag}: {len(raw) // 32000} ث\n")
        sh(f"adb shell am force-stop {PKG}")
        subprocess.run(f"adb shell run-as {PKG} sh -c \"'cat > files/tasmi_inject.wav'\" < /tmp/sc.wav", shell=True, timeout=120)
        sh("adb logcat -c")
        sh(f"adb shell am start -W -n {ACT} --es setRiwaya hafs --es tasmiCloud {cloud} --ez openReciteWithMe true --ez autoRecite true")
        t0 = time.time()
        for t in (44, 50, 70):
            time.sleep(max(0, t - (time.time() - t0)))
            shot(f"5_subst_{tag}_{t}s")
        lines = [l for l in sh("adb logcat -d").splitlines() if " recite" in l or "stop-gate" in l]
        open(os.path.join(OUT, f"subst_log_{tag}.txt"), "w", encoding="utf-8").write("\n".join(lines[-600:]))
        NOTES.write(f"إيقافات {tag}: {sum(1 for l in lines if 'stop-gate' in l and 'outs=1' in l)} · دخيل: {sum(1 for l in lines if 'leftIntruder flat' in l)}\n")
    except Exception as e:  # لا يُسقط الزحف
        NOTES.write(f"تعذّرت حقنة الإبدال {tag}: {e}\n")
# 📖 المصحف المصوّر: الفاتحة وأوّل البقرة (الصفحتان الافتتاحيّتان) بمقاس Infinix ثم بمقاس هاتفٍ كبير (1080x2340 · 450 كهاتف المالك)
for size, dens, tag in (("720x1612", 320, "small"), ("1080x2340", 450, "big")):
    try:
        sh(f"adb shell wm size {size}"); sh(f"adb shell wm density {dens}")
        for s_ in (1, 2):
            sh(f"adb shell am force-stop {PKG}")
            sh(f"adb shell am start -W -n {ACT} --es openMushaf {s_},images")
            time.sleep(12)
            shot(f"6_mushaf_s{s_}_{tag}")
    except Exception as e:
        NOTES.write(f"تعذّرت لقطة المصحف {tag}: {e}\n")
crash = [l for l in sh("adb logcat -d -b crash").splitlines() if PKG in l or "FATAL" in l]
NOTES.write("انهيار: " + ("\n".join(crash[-5:]) if crash else "لا") + "\n")
NOTES.close()
