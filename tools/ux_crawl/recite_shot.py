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

# 🎁 تجربة مصحفي+ (بلاغ المالك 2026-12-19): هل يظهر الزرّ ولماذا؟ عدّادات الخادم العامة (بلا بيانات شخصية) وسطور RafiqGift.
def tap_text(t):
    import re as _re
    sh("adb shell uiautomator dump /sdcard/u.xml"); x = sh("adb shell cat /sdcard/u.xml")
    for m in _re.finditer(r'text="([^"]*)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x):
        if t in m.group(1):
            a, b, c, d = map(int, m.groups()[1:]); sh(f"adb shell input tap {(a + c) // 2} {(b + d) // 2}"); return True
    return False
def tap_exact(t):
    import re as _re
    sh("adb shell uiautomator dump /sdcard/u.xml"); x = sh("adb shell cat /sdcard/u.xml")
    hits = [m for m in _re.finditer(r'text="([^"]*)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x) if m.group(1).strip() == t]
    if not hits: return False
    m = hits[-1]; a, b, c, d = map(int, m.groups()[1:]); sh(f"adb shell input tap {(a + c) // 2} {(b + d) // 2}"); return True
def dump():
    return sh("adb shell uiautomator dump /sdcard/u.xml && adb shell cat /sdcard/u.xml")
def tap_desc(t):
    import re as _re
    x = dump()
    for m in _re.finditer(r'content-desc="([^"]*)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x):
        if t in m.group(1):
            a, b, c, d = map(int, m.groups()[1:]); sh(f"adb shell input tap {(a + c) // 2} {(b + d) // 2}"); return True
    return False
try:
    for u in ("/v1/ads/ssv/stats", "/v1/rewards/integrity/probe"):
        r = subprocess.run(f"curl -s -m 20 https://mushafak-api.mushafak.workers.dev{u}", shell=True, capture_output=True, text=True)
        NOTES.write(f"الخادم {u}: {r.stdout[:1500]}\n")
    sh(f"adb shell am force-stop {PKG}"); sh("adb logcat -c")
    # 🧪 adsProbe (تنقيحٌ فقط): المحاكي بلا متجر Play لا يحسم الاستحقاق؛ المنفذُ يعدّه مجّانياً ويستعمل الوحدات الاختبارية.
    sh(f"adb shell am start -W -n {ACT} --ez adsProbe true"); time.sleep(10)
    sh("adb shell wm size 720x1612"); sh("adb shell wm density 320")
    NOTES.write(f"تبويب يومي: {tap_text('يومي')}\n"); time.sleep(8)
    tap_text("ليس الآن"); time.sleep(1)
    # 🎁 (أمر المالك 2026-12-20) «يومي» بلا بطاقتي «قراءتك اليوم» و«المكافآت»؛ زرّ 🎁 صغير في الشريط العلوي؛ بلاطة «وِردي».
    x = dump()
    NOTES.write(f"يومي: قراءتك اليوم ظاهرة={'قراءتك اليوم' in x} · بطاقة المكافآت ظاهرة={'دقائق مقابل إعلان' in x} · زر 🎁={'المكافآت' in x}\n")
    shot("10_daily_top")
    def crash(tag):
        cr = sh("adb logcat -d -b crash")
        ar = [l for l in sh("adb logcat -d").splitlines() if "AndroidRuntime" in l or "ANR in" in l or "FATAL" in l]
        if cr.strip() or ar:
            NOTES.write(f"انهيار عند {tag}:\n" + "\n".join((cr.splitlines() or ar)[-60:]) + "\n")
            sh("adb logcat -c -b crash")
    def front():
        sh(f"adb shell am start -n {ACT}"); time.sleep(4); tap_text("يومي"); time.sleep(3)
    def hub():
        ok = tap_desc("المكافآت"); time.sleep(4); crash("فتح المركز"); return ok
    NOTES.write(f"فتح المركز من الشريط: {hub()}\n"); shot("10_hub")
    x = dump(); NOTES.write(f"صفوف المركز: إعلان={'دقائق مقابل إعلان' in x} تجربة={'مصحفي+ مجان' in x or 'فعّالة' in x} دعوة={'ادعُ صديق' in x}\n")
    for lab, nm in (("دقائق مقابل إعلان", "10_hub_ads"), ("ادعُ صديق", "10_hub_invite")):
        if tap_text(lab):
            time.sleep(10); shot(nm)
            cr = sh("adb logcat -d -b crash")
            if cr.strip(): NOTES.write("انهيار بعد " + nm + ":\n" + "\n".join(cr.splitlines()[-45:]) + "\n"); sh("adb logcat -c -b crash")
            if nm == "10_hub_ads":
                w = tap_text("(+")
                NOTES.write(f"زر مشاهدة إعلان المكافأة: {w}\n")
                if w:
                    time.sleep(12); shot("10_rewarded_showing"); time.sleep(25); shot("10_rewarded_end")
                    sh("adb shell input keyevent 4"); time.sleep(3); shot("10_rewarded_after")
            sh("adb shell input keyevent 4"); time.sleep(2); hub()
        else:
            NOTES.write(f"لم يوجد صف {lab}\n")
    if tap_text("مصحفي+ مجان") or tap_text("فعّالة"):
        time.sleep(8); shot("10_trial_dialog")
        if tap_text("ابدأ"):
            time.sleep(12); shot("10_trial_after_start")
        sh("adb shell input keyevent 4"); time.sleep(2)
    else:
        sh("adb shell input keyevent 4"); time.sleep(2)
    x = dump(); NOTES.write(f"عدّاد التجربة ظاهر: {'بقي من تجربتك' in x}\n")
    if tap_desc("بقي من تجربتك"):
        time.sleep(5); shot("10_countdown_to_plans"); sh("adb shell input keyevent 4"); time.sleep(2)
    # ☰ القائمة: صفّ «المكافآت» واحد، ولا صفّي التجربة والدعوة.
    front()
    tap_desc("القائمة") or tap_desc("افتح القائمة"); time.sleep(3)
    for _ in range(4):
        x = dump()
        if "ادعم" in x: break
        sh("adb shell input swipe 300 1300 300 600 500"); time.sleep(1.5)
    NOTES.write(f"الدرج: جرّب مصحفي+ ظاهر={'جرّب مصحفي' in x} · ادعُ صديقًا ظاهر={'ادعُ صديق' in x} · المكافآت ظاهر={'المكافآت' in x}\n")
    shot("10_drawer")
    if tap_text("المكافآت"):
        time.sleep(4); shot("10_drawer_hub"); sh("adb shell input keyevent 4"); time.sleep(2)
    sh("adb shell input keyevent 4"); time.sleep(2)
    # 📖 بلاطة «وِردي» تفتح الورد والرجوع يعيد إلى «يومي» (بلا منفذ الإعلانات).
    sh(f"adb shell am force-stop {PKG}"); sh(f"adb shell am start -W -n {ACT}"); time.sleep(10); tap_text("يومي"); time.sleep(3)
    for _ in range(4):
        if tap_text("وِردي"): break
        sh("adb shell input swipe 360 1150 360 650 500"); time.sleep(1.5)
    time.sleep(5); shot("10_wird_tile"); sh("adb shell input keyevent 4"); time.sleep(3)
    NOTES.write(f"الرجوع من وِردي إلى يومي: {'القبلة' in dump()}\n")
    # 📺 الإعلان البيني (التصفّح): تنقّلٌ بين الشاشات بمنفذ الاختبار ثم لقطة؛ والسببُ في سجلّ MushafakAds.
    front()
    for i, lab in enumerate(("القبلة", "الأذكار", "المواقيت")):
        tap_text(lab); time.sleep(6); shot(f"10_inter_{i}")
        sh("adb shell input keyevent 4"); time.sleep(6)
    shot("10_inter_back")
    # 🎙️ «سمّع» بزرّين و«اسأل» بلا حشو تحت الخانة — بلا منفذ الإعلانات كي لا يغطّي البينيُّ الشاشة.
    sh(f"adb shell am force-stop {PKG}"); sh(f"adb shell am start -W -n {ACT}"); time.sleep(10)
    tap_exact("سمّع"); time.sleep(6); shot("10_tasmi_hub")
    x = dump(); NOTES.write(f"سمّع: معي={'سمّع معي' in x} حفظك={'سمّع من حفظك' in x} تغيير={'تغيير' in x} تحسين={'تحسين التسميع' in x} السطر الصادق={'قد يفوته' in x} ما التالي={'راجع حفظك' in x}\n")
    if tap_text("المساعد الذكي"):
        time.sleep(6); x = dump(); shot("10_ask")
        NOTES.write(f"اسأل: ليس شيخاً={'ليس شيخ' in x} إفصاح الإملاء={'عند الإملاء' in x}\n")
        sh("adb shell input keyevent 4"); time.sleep(3)
    # 📤 «شارك الصفحة» أيقونة بلا كتابة (يظهر في المصوَّر).
    tap_exact("المصحف"); time.sleep(6)
    x = dump(); t1 = 'text="شارك الصفحة' in x; t2 = 'content-desc="شارك الصفحة' in x
    NOTES.write(f"المصحف: نصّ «شارك الصفحة» ظاهر={t1} · وصفها لقارئ الشاشة={t2}\n")
    shot("10_mushaf_chips")
    # ⏳ عدّاد التجربة الدائري ورسالة «فعّالة» بتجربةٍ مصطنعة (trialProbeHours، تنقيحٌ فقط).
    sh(f"adb shell am force-stop {PKG}")
    sh(f"adb shell am start -W -n {ACT} --ez adsProbe true --ei trialProbeHours 23"); time.sleep(12)
    tap_text("يومي"); time.sleep(4); shot("11_badge_top")
    x = dump(); NOTES.write(f"عدّاد التجربة مع تجربةٍ سارية: {'بقي من تجربتك' in x}\n")
    if hub():
        shot("11_hub_active"); x = dump(); NOTES.write(f"صفّ التجربة الفعّالة: {'فعّالة' in x}\n")
        if tap_text("فعّالة"):
            time.sleep(6); shot("11_trial_active_dialog"); x = dump()
            NOTES.write(f"حوار التجربة: «فعّالة»={'فعّالة' in x} «الزر أدناه»={'الزر أدناه' in x}\n")
        front()
    if tap_desc("بقي من تجربتك"):
        time.sleep(6); shot("11_badge_to_plans"); NOTES.write("الضغط على العدّاد فتح: " + ("الاشتراك" if "مصحفي+" in dump() else "؟") + "\n")
    NOTES.write("أسباب خروج التطبيق:\n" + "\n".join(sh(f"adb shell dumpsys activity exit-info {PKG}").splitlines()[:40]) + "\n")
    for l in [l for l in sh("adb logcat -d").splitlines() if "RafiqGift" in l or "MushafakAds" in l][-30:]:
        NOTES.write("   " + l.split(": ", 1)[-1][:200] + "\n")
except Exception as e:
    NOTES.write(f"تعذّرت تجربة الهدية: {e}\n")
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
for tag, cloud in ():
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
# 📉 الالتقاطُ الضعيف (أمر المالك 2026-12-19): البقرة 1–5 بصوت الحصري بظروف هاتفٍ محاكاة، على المحرّك المحلّيّ.
#    يُسجَّل آخرُ موضعٍ بلغه المتابِع وعددُ الأخطاء المؤكّدة (والتلاوةُ صحيحةٌ كلُّها ⇒ كلُّ خطأٍ اتّهامٌ كاذب).
# الذراعُ «auto»: بصمةُ ضجيج الجلسة حين تهبط SNR دون 16.5 (‏NoiseGate.liveSessionProfileAuto) — تجربةُ الحلّ للظروف الأربعة مجتمعة.
CONDS = (
    ("clean", "", ""),
    ("combo", "COMBO", ""),
        ("combo_snr10", "COMBO10", ""),
)
try:
    base = b"".join(pcm(f"0020{a:02d}") for a in range(1, 6))
    import wave
    with wave.open("/tmp/b_clean.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(base)
    dur = len(base) // 32000
    for tag, af, ex in CONDS:
        out = f"/tmp/b_{tag}.wav"
        if af == "":
            out = "/tmp/b_clean.wav"
        elif af == "NOISE":
            sh(f"{ff or 'ffmpeg'} -y -loglevel error -i /tmp/b_clean.wav -f lavfi -i anoisesrc=c=pink:a=0.06:r=16000 -filter_complex '[0][1]amix=inputs=2:duration=first:normalize=0' -ar 16000 -ac 1 -c:a pcm_s16le {out}", 120)
        elif af == "COMBO10":
            sh(f"{ff or 'ffmpeg'} -y -loglevel error -i /tmp/b_clean.wav -f lavfi -i anoisesrc=c=pink:a=0.006:r=16000 -filter_complex '[0]aecho=0.8:0.6:45|90:0.4|0.25,highpass=f=300,lowpass=f=3400,volume=-18dB[s];[s][1]amix=inputs=2:duration=first:normalize=0' -ar 16000 -ac 1 -c:a pcm_s16le {out}", 120)
        elif af == "COMBO":
            sh(f"{ff or 'ffmpeg'} -y -loglevel error -i /tmp/b_clean.wav -f lavfi -i anoisesrc=c=pink:a=0.03:r=16000 -filter_complex '[0]aecho=0.8:0.6:45|90:0.4|0.25,highpass=f=300,lowpass=f=3400,volume=-18dB[s];[s][1]amix=inputs=2:duration=first:normalize=0' -ar 16000 -ac 1 -c:a pcm_s16le {out}", 120)
        else:
            sh(f"{ff or 'ffmpeg'} -y -loglevel error -i /tmp/b_clean.wav -af '{af}' -ar 16000 -ac 1 -c:a pcm_s16le {out}", 120)
        sh(f"adb shell am force-stop {PKG}")
        subprocess.run(f"adb shell run-as {PKG} sh -c \"'cat > files/tasmi_inject.wav'\" < {out}", shell=True, timeout=120)
        sh("adb logcat -c")
        sh(f"adb shell am start -W -n {ACT} --es setRiwaya hafs --es tasmiCloud off --ez openReciteWithMe true --ez autoRecite true {ex}")
        time.sleep(dur + 15)
        shot(f"9_capture_{tag}")
        lines = [l for l in sh("adb logcat -d").splitlines() if " recite" in l]
        adv = [l.split("advance", 1)[1].split("hits")[0].strip() for l in lines if " advance " in l]
        errs = sum(1 for l in lines if "wordError" in l)
        diag = [l.split(": ", 1)[-1][:160] for l in sh("adb logcat -d").splitlines() if any(k in l for k in ("RafiqSnr", "live noise", "RafiqFrontEnd", "quality", "stop-gate", "locat", "heard"))][-10:]
        for d in diag: NOTES.write(f"   {tag} · {d}\n")
        NOTES.write(f"التقاط {tag}: آخر تقدّم {adv[-1] if adv else 'لا شيء'} · تقدّمات {len(adv)} · أخطاء مؤكّدة {errs}\n")
except Exception as e:
    NOTES.write(f"تعذّر قياس الالتقاط: {e}\n")
# 🖨️ المطبوعة في «سمّع» (أمر المالك 2026-12-19): تُختار المطبوعة من المصحف ثم تُسمَّع الحقنةُ الأخيرة (الكهف 22) على الجهاز
try:
    sh("adb shell wm size 720x1612"); sh("adb shell wm density 320")
    sh(f"adb shell am force-stop {PKG}")
    sh(f"adb shell am start -W -n {ACT} --es openMushaf 2,print"); time.sleep(8)
    import wave
    bb = b"".join(pcm(f"0020{a:02d}") for a in range(1, 6))
    with wave.open("/tmp/b_print.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(bb)
    subprocess.run(f"adb shell run-as {PKG} sh -c \"'cat > files/tasmi_inject.wav'\" < /tmp/b_print.wav", shell=True, timeout=120)
    shot("8_print_mushaf")
    sh(f"adb shell am force-stop {PKG}")
    sh(f"adb shell am start -W -n {ACT} --es setRiwaya hafs --es tasmiCloud off --ez openReciteWithMe true --ez autoRecite true")
    t0 = time.time()
    for t in (30, 45):
        time.sleep(max(0, t - (time.time() - t0)))
        shot(f"8_print_recite_{t}s")
    sh(f"adb shell am start -W -n {ACT} --es openMushaf 18,images"); time.sleep(4)
except Exception as e:
    NOTES.write(f"تعذّرت تجربة المطبوعة: {e}\n")
# ⏱️ زمنُ ظهور المحتوى في «اختبرني» و«الأذكار» (بارداً بعد إيقاف التطبيق، ثم دافئاً): يُستطلع شجرُ الواجهة حتى تظهر علامةُ المحتوى
def until_text(marks, limit=25):
    t0 = time.time()
    while time.time() - t0 < limit:
        sh("adb shell uiautomator dump /sdcard/u.xml")
        x = sh("adb shell cat /sdcard/u.xml")
        if any(m in x for m in marks):
            return round(time.time() - t0, 1)
        time.sleep(0.3)
    return None
sh("adb shell wm size 720x1612"); sh("adb shell wm density 320")
for name, ex, marks in (("quiz", "--ez openQuiz true", ("السؤال",)), ("adhkar", "--es openAdhkar morning", ("أتممت", "أذكار الصباح"))):
    for mode in ("cold", "warm"):
        try:
            if mode == "cold":
                sh(f"adb shell am force-stop {PKG}")
            sh(f"adb shell am start -n {ACT} {ex}")
            t = until_text(marks)
            NOTES.write(f"زمن {name} {mode}: {t} ث\n")
            shot(f"7_{name}_{mode}")
        except Exception as e:
            NOTES.write(f"تعذّر قياس {name} {mode}: {e}\n")
crash = [l for l in sh("adb logcat -d -b crash").splitlines() if PKG in l or "FATAL" in l]
NOTES.write("انهيار: " + ("\n".join(crash[-5:]) if crash else "لا") + "\n")
NOTES.close()
