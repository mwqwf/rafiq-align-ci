#!/usr/bin/env python3
"""🖼️ فحصُ البينيّ بسقفٍ زمنيّ على المحاكي (مصحفي، 2026-12-19) — بناءُ تنقيحٍ بنيّة adsProbe (يُسقط الإحماءَ والفاصل ويستعمل وحدةَ Google الاختبارية).
يتنقّل بين التبويبات: المصحف ⇐ سمّع (المتوقّع: لا إعلان)، ثم سمّع ⇐ حفظي ⇐ يومي ⇐ سمّع (المتوقّع: إشعارٌ ثم إعلانٌ اختباريّ يُغلق).
ثم يعود إلى المصحف ويتنقّل منه (المتوقّع: لا إعلان). المخرج: OUT/report.txt و OUT/shots/*.jpg و OUT/steps.jsonl
"""
import json
import os
import sys
import time

sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else "ux"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl as c  # noqa: E402

AD_MARKS = ("Test Ad", "إعلان تجريبي", "Close", "إغلاق الإعلان", "Ad ·", "AdChoices")
NOTICE = ("سنواصل بعد قليل",)
PROMO = ("مصحفي+ بلا إعلانات",)
lines = []


def top_activity():
    import re
    o = c.adb("shell dumpsys activity activities") or ""
    m = re.search(r"(?:topResumedActivity|mResumedActivity)[^\n]*?\s([\w.]+/[\w.$]+)", o)
    return m.group(1) if m else ""


def state(texts, act):
    t = " | ".join(texts)
    if any(m in t for m in NOTICE):
        return "NOTICE"
    if any(m in t for m in PROMO):
        return "PROMO"
    if "AdActivity" in act or any(m in t for m in AD_MARKS):
        return "AD"
    return "APP"


def snap(name, note):
    root, rec = c.record(name, note)
    act = top_activity()
    st = state(rec.get("texts", []), act)
    lines.append(f"{name}: {st} — {note} — act={act[:90]}")
    return root, st


def tabs_now(root=None):
    for _ in range(3):
        t = c.bottom_tabs(root if root is not None else c.dump())
        if len(t) >= 4:
            return t
        root = None
        time.sleep(2)
    # احتياط: أربعةُ تبويباتٍ متساويةٌ أسفلَ الشاشة (اللغةُ إنجليزية في المحاكي ⇒ المصحفُ يساراً)
    y = int(c.H * 0.93)
    return [(int(c.W * f), y, n) for f, n in ((0.125, "Mushaf"), (0.375, "Recite"), (0.625, "Memorise"), (0.875, "Daily"))]


def screen_size():
    import re
    o = c.adb("shell wm size") or ""
    m = re.search(r"Override size:\s*(\d+)x(\d+)", o) or re.search(r"(\d+)x(\d+)", o)
    if m:
        c.W, c.H = int(m.group(1)), int(m.group(2))


def main():
    screen_size()
    lines.append(f"screen={c.W}x{c.H}")
    c.adb("logcat -c")
    c.launch("--ez adsProbe true", wait=12)
    time.sleep(8)  # التحميلُ المسبق + الموافقة
    root, _ = snap("00_start", "الإقلاع على تبويب المصحف")
    tabs = tabs_now(root)
    lines.append("tabs: " + " / ".join(t[2] for t in tabs))
    if len(tabs) < 4:
        lines.append("FAIL: لم تُعثر على 4 تبويبات")
        return
    order = [1, 2, 3, 1, 0, 1]  # سمّع حفظي يومي سمّع المصحف سمّع
    for k, ti in enumerate(order):
        x, y, lb = tabs[ti]
        c.tap(x, y)
        time.sleep(0.6)
        _, st1 = snap(f"{k+1:02d}a_to_{ti}", f"بعد لمس {lb} مباشرة")
        time.sleep(3.5)
        _, st2 = snap(f"{k+1:02d}b_to_{ti}", f"بعد لمس {lb} بـ4 ث")
        if "AD" in (st1, st2) or st1 == "NOTICE":
            time.sleep(6)
            snap(f"{k+1:02d}c_ad", "الإعلانُ بعد 10 ث")
            c.adb("shell input keyevent 4")
            time.sleep(2)
            snap(f"{k+1:02d}d_closed", "بعد الرجوع")
        if st2 == "PROMO":
            c.adb("shell input keyevent 4")
            time.sleep(1.5)
            snap(f"{k+1:02d}d_promo_closed", "بعد إغلاق بطاقة مصحفي+")
        time.sleep(2)
    crash = c.crash_lines()
    lines.append(f"crash_lines={len(crash)} anr={c.anr()}")
    ads_log = [l for l in c.adb("logcat -d -s MushafakAds:* Ads:* ").splitlines()][-60:]
    lines.append("--- logcat MushafakAds/Ads ---")
    lines.extend(ads_log)


try:
    main()
finally:
    with open(os.path.join(c.OUT, "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
