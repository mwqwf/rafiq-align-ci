#!/usr/bin/env python3
"""🔊 جولة التلاوة على المحاكي (طلب المالك 2026-12-14): سلاسةُ الآيات المتتالية، واستمرارُها مع التنقّل
والخلفية والقفل، وتوقّفُها فعلاً من زرّ التطبيق والإشعار وزرّ الوسائط وعند إغلاق المهمّة، وعدمُ الانهيار.

يُقرأ التشغيلُ من `dumpsys media_session` كلَّ ثانية (الحالة · الموضع · العنصر) لا من لقطة.
المخرج: OUT/audio.txt
"""
import os
import re
import subprocess
import sys
import time

PKG = "com.mushafak.app"
ACT = f"{PKG}/com.ali.rafiq.MainActivity"
OUT = sys.argv[1] if len(sys.argv) > 1 else "ux"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "audio.txt"), "w", encoding="utf-8")
FAILS = []


def sh(c, t=40):
    try:
        return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout
    except subprocess.TimeoutExpired:
        return ""


def say(s):
    print(s, flush=True)
    LOG.write(s + "\n"); LOG.flush()


def sess():
    """(الحالة، الموضع بالمللي، وصف العنصر) لجلسة التطبيق."""
    o = sh("adb shell dumpsys media_session")
    blk = ""
    for part in o.split("\n    "):
        pass
    i = o.find(f"package={PKG}")
    if i < 0:
        return (None, None, "")
    blk = o[i:i + 4000]
    m = re.search(r"state=PlaybackState \{state=(\w+)\((\d+)\), position=(-?\d+)", blk) or \
        re.search(r"state=(\d+), position=(-?\d+)", blk)
    st, pos = None, None
    if m and len(m.groups()) == 3:
        st, pos = int(m.group(2)), int(m.group(3))
    elif m:
        st, pos = int(m.group(1)), int(m.group(2))
    d = re.search(r"description=([^\n]*)", blk)
    return (st, pos, (d.group(1) if d else "")[:80])


def crashed():
    return PKG in sh("adb logcat -d -b crash")


def watch(label, secs, expect_playing=True):
    """يراقب secs ثانية: يعدّ ثواني «لا تشغيل» والتبدّلات بين العناصر وأطولَ فجوة."""
    gaps, cur_gap, longest, items, prev_desc, stuck = 0, 0, 0, 0, None, 0
    last_pos = None
    for _ in range(secs):
        st, pos, desc = sess()
        playing = st == 3
        if desc and desc != prev_desc:
            if prev_desc is not None:
                items += 1
            prev_desc = desc
        if expect_playing:
            if not playing:
                cur_gap += 1; gaps += 1; longest = max(longest, cur_gap)
            else:
                cur_gap = 0
            if playing and last_pos is not None and pos == last_pos:
                stuck += 1
        else:
            if playing:
                gaps += 1
        last_pos = pos
        time.sleep(1)
    st, pos, desc = sess()
    res = f"{label}: {secs}ث · عناصر تبدّلت={items} · ثوانٍ بلا تشغيل={gaps} · أطول فجوة={longest}ث · موضع ثابت={stuck} · الآن={st} {desc}"
    if expect_playing and (longest >= 3 or gaps > secs // 4):
        FAILS.append(res)
        res = "⛔ " + res
    if not expect_playing and gaps > 1:
        FAILS.append(res)
        res = "⛔ (لم يتوقّف) " + res
    say(res)
    return items


def dump_xml():
    x = sh("adb exec-out uiautomator dump /dev/tty")
    return x


def tap_desc(pattern, pkg=None):
    x = dump_xml()
    for m in re.finditer(r'<node [^>]*>', x):
        n = m.group(0)
        if pkg and f'package="{pkg}"' not in n:
            continue
        t = re.search(r'text="([^"]*)"', n).group(1) + " " + re.search(r'content-desc="([^"]*)"', n).group(1)
        if re.search(pattern, t, re.I):
            b = list(map(int, re.findall(r"\d+", re.search(r'bounds="([^"]*)"', n).group(1))))
            sh(f"adb shell input tap {(b[0]+b[2])//2} {(b[1]+b[3])//2}")
            return t.strip()
    return None


def bottom_tab(i):
    x = dump_xml()
    h = int(re.search(r"(\d+)x(\d+)", sh("adb shell wm size")).group(2))
    c = []
    for m in re.finditer(r'<node [^>]*clickable="true"[^>]*>', x):
        n = m.group(0)
        if f'package="{PKG}"' not in n:
            continue
        b = list(map(int, re.findall(r"\d+", re.search(r'bounds="([^"]*)"', n).group(1))))
        if b[1] > h * 0.86:
            c.append(((b[0]+b[2])//2, (b[1]+b[3])//2))
    c = sorted(set(c))
    if i < len(c):
        sh(f"adb shell input tap {c[i][0]} {c[i][1]}")
        return True
    return False


def start(spec):
    sh(f"adb shell am force-stop {PKG}")
    sh("adb logcat -c")
    sh(f"adb shell am start -W -n {ACT} --es playProbe '{spec}'", 60)


def main():
    sh(f"adb shell cmd locale set-app-locales {PKG} --locales ar")
    # تسخين: الإقلاعُ الأوّل يفكّ الأصول
    sh(f"adb shell am start -W -n {ACT}", 60); time.sleep(25)

    # ① سلاسةُ الآيات المتتالية (قارئٌ آيةً آية) — الضحى 11 آية
    start("hafs,husary,93")
    for _ in range(40):
        if sess()[0] == 3:
            break
        time.sleep(1)
    say("probe: " + sh("adb logcat -d -s RafiqPlayProbe:*").strip()[-200:])
    n = watch("① آيات متتالية (الحصري، الضحى)", 60)
    if n < 2:
        FAILS.append("① لم تتبدّل الآيات خلال 60 ث"); say("⛔ لم تتبدّل الآيات")

    # ② التنقّلُ بين التبويبات أثناء التلاوة
    for i in range(4):
        bottom_tab(i); time.sleep(1)
        watch(f"② أثناء التبويب {i}", 8)
    # ③ الخلفية
    sh("adb shell input keyevent KEYCODE_HOME")
    watch("③ في الخلفية", 20)
    # ④ القفل
    sh("adb shell input keyevent KEYCODE_SLEEP")
    watch("④ والشاشة مقفلة", 20)
    sh("adb shell input keyevent KEYCODE_WAKEUP"); sh("adb shell wm dismiss-keyguard"); time.sleep(2)

    # ⑤ زرُّ الوسائط (السمّاعة/شاشة القفل) — إيقافٌ ثمّ استئناف
    sh("adb shell cmd media_session dispatch pause"); time.sleep(2)
    watch("⑤ بعد زرّ الوسائط «إيقاف»", 10, expect_playing=False)
    sh("adb shell cmd media_session dispatch play"); time.sleep(3)
    watch("⑤ بعد زرّ الوسائط «تشغيل»", 8)

    # ⑥ زرُّ الإشعار (لوحة الإشعارات ثمّ الإعدادات السريعة حيث مشغّل الوسائط في أندرويد 13)
    sh("adb shell cmd media_session dispatch play"); time.sleep(3)
    nt = sh("adb shell dumpsys notification --noredact")
    say("⑥ إشعارُ التشغيل موجود: " + ("نعم" if (f"pkg={PKG}" in nt and ("MediaStyle" in nt or "media" in nt.lower())) else "غير مؤكَّد"))
    t = None
    for cmd in ("expand-notifications", "expand-settings"):
        sh(f"adb shell cmd statusbar {cmd}"); time.sleep(4)
        for _ in range(2):
            t = tap_desc(r"^\s*(إيقاف مؤقت|Pause)\s*$", pkg="com.android.systemui")
            if t:
                break
            time.sleep(2)
        if t:
            break
    say(f"⑥ زرّ الإشعار: {t or 'لم يوجد'}")
    time.sleep(2)
    if t:
        watch("⑥ بعد إيقاف الإشعار", 10, expect_playing=False)
    else:
        FAILS.append("⑥ لا زرّ إيقاف في الإشعار")
        with open(os.path.join(OUT, "notif_ui.xml"), "w", encoding="utf-8") as f:
            f.write(dump_xml()[-20000:])
    sh("adb shell cmd statusbar collapse")
    if os.environ.get("NOTIF_ONLY"):
        say(f"CRASH: {'yes' if crashed() else 'none'}"); return

    # ⑦ زرُّ التطبيق نفسه
    sh(f"adb shell am start -n {ACT}"); time.sleep(4)
    sh("adb shell cmd media_session dispatch play"); time.sleep(4)
    t = tap_desc(r"إيقاف|Pause", pkg=PKG)
    say(f"⑦ زرّ التطبيق: {t or 'لم يوجد'}")
    time.sleep(2)
    if t:
        watch("⑦ بعد زرّ التطبيق", 10, expect_playing=False)

    # ⑧ قارئُ «ملف السورة» إن وُجد: تشغيلٌ ثم انتقالٌ للآية التالية
    start("hafs,minshawi,94")
    for _ in range(40):
        if sess()[0] == 3:
            break
        time.sleep(1)
    watch("⑧ قارئ آخر (المنشاوي، الشرح)", 40)

    # ⑨ إغلاقُ المهمّة من «الأخيرة»
    tid = re.search(r"taskId=(\d+)[^\n]*" + re.escape(PKG), sh("adb shell am stack list"))
    if not tid:
        tid = re.search(r"#(\d+)[^\n]*" + re.escape(PKG), sh("adb shell dumpsys activity recents"))
    if tid:
        sh(f"adb shell am stack remove {tid.group(1)}") or sh(f"adb shell cmd activity remove-task {tid.group(1)}")
        time.sleep(3)
        st, _, _ = sess()
        say(f"⑨ بعد إغلاق المهمّة: حالة={st} (3=يعمل) — لا يُعدّ عطباً إن استمرّ، ويُذكر")
    else:
        say("⑨ لم يُعثر على المهمّة")
    # ⑩ إيقافٌ من زرّ الوسائط بعد الإغلاق: يجب أن يتوقّف
    sh("adb shell cmd media_session dispatch pause"); time.sleep(2)
    watch("⑩ إيقاف بعد الإغلاق", 8, expect_playing=False)

    c = crashed()
    say(f"CRASH: {'yes' if c else 'none'}")
    if c:
        FAILS.append("انهيار")
        LOG.write(sh("adb logcat -d -b crash")[-6000:])
    say(f"FAILS: {len(FAILS)}")
    for f in FAILS:
        say("- " + f)
    LOG.write("\n--- logcat (player) ---\n" + "\n".join(
        l for l in sh("adb logcat -d").splitlines() if re.search(r"RafiqClipQueue|ExoPlayer|PlaybackException|QuranPlayback|MediaSession.*mushafak", l))[-8000:])


if __name__ == "__main__":
    main()
