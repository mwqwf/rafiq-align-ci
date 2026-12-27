#!/usr/bin/env python3
"""🔎 زاحفُ واجهة «مصحفك» على المحاكي: يبحث عمّا يبدو معطّلاً للمستخدم.

يفتح التطبيقَ أوّلَ مرّةٍ بلا شبكة، ثمّ بالشبكة، ويمرّ على التبويبات الأربعة ويلمس كلَّ عنصرٍ قابلٍ
للّمس في كلٍّ منها (عمقٌ واحد ثمّ رجوع)، ويفتح الشاشاتِ المعروفة بمفاتيح النيّة. لكلّ خطوةٍ لقطةٌ
مصغّرة ونصوصُ الشاشة، ويُعلَّم: الانهيار · «لا يستجيب» · الخروجُ من التطبيق · نصوصُ الخطأ ·
الشاشةُ شبهُ الفارغة · التحميلُ الذي لا ينتهي.

المخرج: OUT/report.txt (ملخّص) و OUT/steps.jsonl و OUT/shots/*.jpg
"""
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PKG = "com.mushafak.app"
ACT = f"{PKG}/com.ali.rafiq.MainActivity"
OUT = sys.argv[1] if len(sys.argv) > 1 else "ux"
SHOTS = os.path.join(OUT, "shots")
os.makedirs(SHOTS, exist_ok=True)
STEPS = open(os.path.join(OUT, "steps.jsonl"), "w", encoding="utf-8")
FLAGS = []
ERR_RE = re.compile(r"تعذّ?ر|خطأ|فشل|غير متاح|غير متوفر|حاول(?:ْ)? (?:مرة|لاحق)|لا يوجد اتصال|انتهت المهلة|"
                    r"error|failed|unavailable|try again|something went wrong|not available", re.I)
LOAD_RE = re.compile(r"جارٍ|جاري|يُحمَّل|يحمل|تحميل|loading|please wait", re.I)
LOAD_MAX = 45
DANGER_RE = re.compile(r"اشترك|شراء|ادفع|subscribe|buy|purchase|حذف|امسح|delete|erase|إعادة الضبط|reset|"
                       r"تسجيل الخروج|sign out|مشاركة|share|قيّم|rate|تبرّع|donate|إلغاء الاشتراك", re.I)


def sh(cmd, timeout=60):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return ""


def adb(a, timeout=60):
    return sh(f"adb {a}", timeout)


W, H = 1080, 2160


def screen_size():
    global W, H
    m = re.search(r"(\d+)x(\d+)", adb("shell wm size"))
    if m:
        W, H = int(m.group(1)), int(m.group(2))


def dump():
    for _ in range(3):
        x = adb("exec-out uiautomator dump /dev/tty", 40)
        i = x.find("<?xml")
        if i >= 0:
            x = x[i:]
            j = x.rfind("</hierarchy>")
            if j > 0:
                try:
                    return ET.fromstring(x[: j + len("</hierarchy>")])
                except ET.ParseError:
                    pass
        time.sleep(1.5)
    return None


def bounds(n):
    m = re.findall(r"\d+", n.get("bounds", ""))
    return tuple(map(int, m)) if len(m) == 4 else (0, 0, 0, 0)


def texts(root):
    out = []
    if root is None:
        return out
    for n in root.iter("node"):
        if n.get("package") != PKG:
            continue
        for k in ("text", "content-desc"):
            v = (n.get(k) or "").strip()
            if v and v not in out:
                out.append(v)
    return out


def foreground():
    o = adb("shell dumpsys activity activities") or ""
    m = re.search(r"(?:topResumedActivity|mResumedActivity)[^\n]*?\s([\w.]+)/", o)
    return m.group(1) if m else ""


def has_progress(root):
    """دوّارةُ تحميلٍ (مربّعةُ الشكل) لا شريطٌ أفقيّ: «السؤال ١ من ٥» و«أتممت ٠ من ٢٣» شريطا تقدّمٍ وصنفُهما ProgressBar أيضاً، فعُدّا تحميلاً عالقاً (2026-12-24)."""
    if root is None:
        return False
    for n in root.iter("node"):
        if n.get("package") == PKG and "ProgressBar" in (n.get("class") or ""):
            b = [int(x) for x in re.findall(r"\d+", n.get("bounds") or "")]
            w, h = (b[2] - b[0], b[3] - b[1]) if len(b) == 4 else (1, 1)
            if w <= 2 * h:
                return True
    return False


def loading_text(ts):
    """عبارةُ تحميلٍ قصيرة («جارٍ التحميل…»)؛ والجملةُ الطويلة التي فيها «جارٍ» شرحٌ لا تحميل."""
    return any(len(x) <= LOAD_MAX and LOAD_RE.search(x) for x in ts)


def crash_lines():
    o = adb("logcat -d -b crash")
    return [l for l in o.splitlines() if PKG in l or "FATAL" in l]


def anr():
    o = adb("shell dumpsys window windows") or ""
    return "Application Not Responding" in o or "isn't responding" in o or "لا يستجيب" in o


seen_crash = 0


def record(name, note=""):
    global seen_crash
    time.sleep(0.5)
    path = os.path.join(SHOTS, f"{name}.jpg")
    png = path[:-4] + ".png"
    sh(f"adb exec-out screencap -p > '{png}'")
    sh(f"python3 -c \"from PIL import Image;im=Image.open('{png}').convert('RGB');im.thumbnail((360,720));im.save('{path}',quality=70)\"")
    try:
        os.remove(png)
    except OSError:
        pass
    root = dump()
    t = texts(root)
    fg = foreground()
    flags = []
    cr = crash_lines()
    if len(cr) > seen_crash:
        flags.append("CRASH")
        seen_crash = len(cr)
    if anr():
        flags.append("ANR")
    if fg and fg != PKG:
        flags.append(f"LEFT_APP:{fg}")
    if fg == PKG and len(t) <= 2:
        flags.append("NEAR_EMPTY")
    errs = [x for x in t if ERR_RE.search(x)]
    if errs:
        flags.append("ERR_TEXT")
    if has_progress(root):
        flags.append("PROGRESS")
    rec = {"step": name, "note": note, "fg": fg, "flags": flags, "errs": errs[:6], "texts": t[:40]}
    STEPS.write(json.dumps(rec, ensure_ascii=False) + "\n")
    STEPS.flush()
    if [f for f in flags if f != "PROGRESS"]:
        FLAGS.append(rec)
    print(name, flags, (errs or t)[:3], flush=True)
    return root, rec


def tap(x, y):
    adb(f"shell input tap {x} {y}")


def launch(extras="", wait=8):
    adb(f"shell am force-stop {PKG}")
    adb(f"shell am start -W -n {ACT} {extras}", 60)
    time.sleep(wait)


def bottom_tabs(root):
    """عناصرُ شريط التبويبات: قابلةٌ للّمس في أدنى 12٪ من الشاشة، مرتّبةً أفقياً."""
    if root is None:
        return []
    cand = []
    for n in root.iter("node"):
        if n.get("package") != PKG or n.get("clickable") != "true":
            continue
        x1, y1, x2, y2 = bounds(n)
        if y1 > H * 0.86 and (x2 - x1) < W * 0.4:
            cand.append(((x1 + x2) // 2, (y1 + y2) // 2, label(n)))
    cand.sort()
    # أزل المكرّر بالمركز
    out = []
    for c in cand:
        if not any(abs(c[0] - o[0]) < 30 for o in out):
            out.append(c)
    return out


def label(n):
    parts = [(n.get("text") or ""), (n.get("content-desc") or "")]
    for c in n.iter("node"):
        parts += [(c.get("text") or ""), (c.get("content-desc") or "")]
    s = " ".join(p.strip() for p in parts if p.strip())
    return s[:60] or (n.get("resource-id") or "").split("/")[-1] or "?"


def clickables(root, exclude_y=None):
    out = []
    if root is None:
        return out
    for n in root.iter("node"):
        if n.get("package") != PKG or n.get("clickable") != "true" or n.get("enabled") != "true":
            continue
        x1, y1, x2, y2 = bounds(n)
        if x2 - x1 < 20 or y2 - y1 < 20:
            continue
        if exclude_y and y1 > exclude_y:
            continue
        out.append(((x1 + x2) // 2, (y1 + y2) // 2, label(n)))
    return out


def slug(s):
    return re.sub(r"[^\w]+", "_", s, flags=re.U)[:24].strip("_") or "x"


def main():
    screen_size()
    adb(f"shell cmd locale set-app-locales {PKG} --locales ar")
    adb("shell settings put global hide_error_dialogs 0")

    # ① أوّلُ فتحٍ بلا شبكة
    adb("shell svc wifi disable"); adb("shell svc data disable"); time.sleep(3)
    launch(wait=25)
    root, _ = record("00_offline_first_open", "أول فتح بلا شبكة")
    for i, (x, y, lb) in enumerate(bottom_tabs(root)):
        tap(x, y); time.sleep(5)
        record(f"01_offline_tab{i}_{slug(lb)}", f"تبويب بلا شبكة: {lb}")
    adb("shell svc wifi enable"); adb("shell svc data enable")
    for _ in range(30):
        if "1 received" in sh("adb shell ping -c1 -W2 1.1.1.1", 10) or " 0% packet loss" in sh("adb shell ping -c1 -W2 8.8.8.8", 10):
            break
        time.sleep(2)

    # ② بالشبكة: التبويباتُ والعمقُ الأوّل
    launch(wait=20)
    root, _ = record("10_online_open", "فتح بالشبكة")
    tabs = bottom_tabs(root)
    STEPS.write(json.dumps({"tabs": [t[2] for t in tabs]}, ensure_ascii=False) + "\n")
    nav_y = min((t[1] for t in tabs), default=H) - 60
    for ti, (tx, ty, tl) in enumerate(tabs):
        launch(wait=10)
        tap(tx, ty); time.sleep(6)
        root, _ = record(f"2{ti}_tab_{slug(tl)}", f"تبويب: {tl}")
        done = set()
        items = clickables(root, exclude_y=nav_y)
        n = 0
        for (cx, cy, cl) in items:
            if n >= 22:
                break
            key = cl
            if key in done or DANGER_RE.search(cl):
                continue
            done.add(key)
            n += 1
            tap(cx, cy); time.sleep(5)
            r2, rec = record(f"2{ti}_{n:02d}_{slug(cl)}", f"تبويب {tl} ← لمس: {cl}")
            if rec["fg"] and rec["fg"] != PKG:
                adb("shell input keyevent KEYCODE_BACK"); time.sleep(2)
            if foreground() != PKG:
                launch(wait=8); tap(tx, ty); time.sleep(4)
                continue
            # ارجع إلى التبويب: رجوعٌ ثمّ تحقّقٌ من أنّنا على الشاشة نفسها تقريباً
            adb("shell input keyevent KEYCODE_BACK"); time.sleep(2)
            if foreground() != PKG:
                launch(wait=8)
            tap(tx, ty); time.sleep(3)
        # تمريرٌ إلى الأسفل للعثور على ما تحت الطيّة
        adb(f"shell input swipe {W//2} {int(H*0.75)} {W//2} {int(H*0.25)} 400"); time.sleep(2)
        record(f"2{ti}_zz_scrolled", f"تبويب {tl} بعد التمرير")

    # ③ الشاشاتُ المعروفة بمفاتيح النيّة
    screens = [
        ("mushaf", "--es wirdAction read"), ("ask", "--ez openAsk true"), ("hifz", "--ez openHifz true"),
        ("wird", "--ez openWird true"), ("quiz", "--ez openQuiz true"), ("daily", "--ez openDaily true"),
        ("adhkar", "--es openAdhkar morning"), ("compare", "--ez openCompare true"),
        ("tafsir", "--ez openTafsir true"), ("tajweed", "--ez openTajweed true"),
        ("prayer", "--ez openPrayer true"), ("about", "--ez openAbout true"), ("continue", "--ez openContinue true"),
        ("tasmi", "--ez openTasmi true"), ("recite_with_me", "--ez openReciteWithMe true"),
        ("errormap", "--ez openErrorMap true"),
    ]
    for name, ex in screens:
        launch(ex, wait=8)
        record(f"3_{name}_a", f"شاشة {name} بعد 8 ث")
        time.sleep(22)
        _, rec = record(f"3_{name}_b", f"شاشة {name} بعد 30 ث")
        if "PROGRESS" in rec["flags"] or loading_text(rec["texts"]):
            rec2 = dict(rec); rec2["flags"] = rec["flags"] + ["STILL_LOADING_30S"]
            FLAGS.append(rec2)

    # ④ الملخّص
    crash = adb("logcat -d -b crash")
    with open(os.path.join(OUT, "crash.txt"), "w", encoding="utf-8") as f:
        f.write(crash[-20000:])
    errs = adb(f"logcat -d *:E")
    pid_lines = [l for l in errs.splitlines() if "mushafak" in l or "rafiq" in l.lower()]
    with open(os.path.join(OUT, "errors_logcat.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(pid_lines[-400:]))
    with open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8") as f:
        f.write(f"flags: {len(FLAGS)}\n")
        for r in FLAGS:
            f.write(f"- {r['step']} | {r['note']} | {','.join(r['flags'])} | {' / '.join(r['errs'] or r['texts'][:4])[:300]}\n")
        f.write(f"\ncrash_lines: {len([l for l in crash.splitlines() if 'FATAL' in l])}\n")
    print(open(os.path.join(OUT, "report.txt"), encoding="utf-8").read())


if __name__ == "__main__":
    main()
