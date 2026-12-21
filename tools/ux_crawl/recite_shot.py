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

import re
def rewards_flow(tag):
    """يفتح 🎁 من «يومي» ثم صفّ الإعلانات، وينتظر 14ث، ويسجّل ما ظهر."""
    tap_text("يومي"); time.sleep(4); tap_text("ليس الآن"); time.sleep(1)
    ok = tap_desc("المكافآت"); time.sleep(3)
    NOTES.write(f"[{tag}] فُتح 🎁: {ok}\n"); shot(f"{tag}_hub")
    x = dump(); row = None
    for m in re.finditer(r'text="([^"]*)"[^>]*bounds', x):
        if "⏱" in m.group(1): row = m.group(1)
    NOTES.write(f"[{tag}] صفّ الإعلانات: {row}\n")
    if row: tap_text(row)
    time.sleep(3); shot(f"{tag}_ads_3s")
    time.sleep(12); x = dump(); shot(f"{tag}_ads_15s")
    texts = [t for t in re.findall(r'text="([^"]+)"', x) if t.strip()]
    NOTES.write(f"[{tag}] النصوص بعد 15ث: {texts[:25]}\n")
    NOTES.write(f"[{tag}] غير متاحة: {any('غير متاحة' in t for t in texts)} · أعد المحاولة: {any('أعد المحاولة' in t for t in texts)} · زر المشاهدة: {any('(+' in t or 'شاهد' in t for t in texts)}\n")
    log = sh("adb logcat -d -s MushafakAds:I RafiqBilling:*")
    NOTES.write(f"[{tag}] سجل:\n{log[-2500:]}\n")
    return texts

try:
    sh("adb shell wm size 720x1612"); sh("adb shell wm density 320")
    # (أ) جوابُ Play محفوظٌ قبل ساعة ⇒ يجب أن يُحسم الاستحقاق من المحفوظ ويظهر زرّ المشاهدة (بلا adsProbe).
    sh(f"adb shell am force-stop {PKG}"); sh(f"adb shell am start -W -n {ACT}"); time.sleep(12); sh(f"adb shell am force-stop {PKG}")
    now = int(time.time() * 1000) - 3_600_000
    open("/tmp/billing_meta.xml", "w").write("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n"
        f'    <long name="last_ok_ms" value="{now}" />\n    <boolean name="pending_seen" value="false" />\n</map>\n')
    sh("adb push /tmp/billing_meta.xml /data/local/tmp/billing_meta.xml"); sh("adb shell chmod 644 /data/local/tmp/billing_meta.xml")
    sh(f"adb shell run-as {PKG} cp /data/local/tmp/billing_meta.xml shared_prefs/billing_meta.xml")
    NOTES.write("billing_meta: " + sh(f"adb shell run-as {PKG} cat shared_prefs/billing_meta.xml") + "\n")
    sh("adb logcat -c"); sh(f"adb shell am start -W -n {ACT}"); time.sleep(14)
    rewards_flow("A_cached")
    # (ب) لا جوابَ محفوظاً والمحاكي بلا Play ⇒ لا حسم؛ يجب مؤشّرٌ ثم «غير متاحة» مع «أعد المحاولة» (لا طريق مسدود).
    sh(f"adb shell am force-stop {PKG}"); sh(f"adb shell run-as {PKG} rm -f shared_prefs/billing_meta.xml")
    sh("adb logcat -c"); sh(f"adb shell am start -W -n {ACT}"); time.sleep(14)
    t = rewards_flow("B_noplay")
    if any('أعد المحاولة' in s for s in t):
        tap_text("أعد المحاولة"); time.sleep(2); shot("B_retry_2s")
    crash = sh("adb logcat -d -b crash")
    NOTES.write(f"انهيار: {crash[-800:] if crash.strip() else 'لا'}\n")
except Exception as e:
    NOTES.write(f"خطأ: {e}\n")
NOTES.close()
