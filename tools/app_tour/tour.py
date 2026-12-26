#!/usr/bin/env python3
"""جولةُ التفتيش: تفتح كلَّ مسارٍ بمدخل openRoute، وتفحص الشاشةَ آليّاً، وتلمس أزرارَها بحثاً عن زرٍّ بلا أثر.
الاستعمال: tour.py <job> <out>   (job من JOBS). المخرج: steps.jsonl · flags.txt · shots/*.jpg · logcat.txt"""
import json, os, re, subprocess, sys, time, hashlib
import xml.etree.ElementTree as ET
PKG = "com.mushafak.app"; ACT = PKG + "/com.ali.rafiq.MainActivity"
JOB, OUT = sys.argv[1], sys.argv[2]
SH = os.path.join(OUT, "shots"); os.makedirs(SH, exist_ok=True)
STEPS = open(os.path.join(OUT, "steps.jsonl"), "w", encoding="utf-8")
FL = open(os.path.join(OUT, "flags.txt"), "w", encoding="utf-8")
T0 = time.time(); BUDGET = int(os.environ.get("TOUR_BUDGET", "3000"))
W, H, D = 720, 1612, 320
LANG = "ar"

ROUTES = ["Quran", "QuranIndex", "QuranSurah|2|255", "QuranSurah|1|", "QuranSurah|114|", "ReciterPick", "Tasmi", "ReciteWithMe", "ReciteFromMushaf|10",
          "LongTasmi|0|6|false|-|-|الفاتحة", "Hifz", "HifzTool|HOME", "HifzTool|MAP", "HifzTool|MISTAKES", "HifzTool|CAR", "HifzTool|PATH", "HifzTool|QUIZ",
          "ErrorMap", "Daily", "Prayer", "Qibla", "Adhkar", "Wird", "Ulum", "Tafsir", "Tajweed", "Compare", "LearnRead", "Settings", "Storage", "Premium",
          "Minutes", "Donate", "About", "Privacy", "Ask|", "More"]
ERR = re.compile(r"تعذّ?ر|خطأ|فشل|غير متاح|غير متوفر|لا يوجد اتصال|انتهت المهلة|error|failed|unavailable|something went wrong|null\b|NaN|%\d?\$?[sd]", re.I)
SKIP = re.compile(r"اشتر|شراء|ادفع|تبرّ|تبرع|subscribe|buy|donat|Test Ad|إرسال|أرسل|send|حذف كل|امسح", re.I)


def sh(c, t=60):
    try: return subprocess.run(c, shell=True, capture_output=True, timeout=t).stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired: return ""


def adb(a, t=60): return sh("adb " + a, t)
def left(): return BUDGET - (time.time() - T0)


def dump():
    for _ in range(3):
        x = adb("exec-out uiautomator dump /dev/tty", 30); i = x.find("<?xml"); j = x.rfind("</hierarchy>")
        if 0 <= i < j:
            try: return ET.fromstring(x[i:j + 12])
            except ET.ParseError: pass
        time.sleep(1)
    return None


def b(n):
    m = re.findall(r"-?\d+", n.get("bounds", "")); return tuple(map(int, m)) if len(m) == 4 else (0, 0, 0, 0)


def nodes(r): return [] if r is None else [n for n in r.iter("node") if n.get("package") == PKG]


def texts(r):
    o = []
    for n in nodes(r):
        for k in ("text", "content-desc"):
            v = (n.get(k) or "").strip()
            if v: o.append(v)
    return o


def label(n):
    p = []
    for c in n.iter("node"):
        for k in ("text", "content-desc"):
            v = (c.get(k) or "").strip()
            if v and v not in p: p.append(v)
    rid = (n.get("resource-id") or "").split("/")[-1]
    return (" ".join(p)[:70], rid)


def fg():
    m = re.search(r"(?:topResumedActivity|mResumedActivity)[^\n]*?\s([\w.]+)/([\w.$]+)", adb("shell dumpsys activity activities"))
    return (m.group(1), m.group(2)) if m else ("", "")


crashes = 0


def crash():
    global crashes
    c = [l for l in adb("logcat -d -b crash").splitlines() if "FATAL EXCEPTION" in l]
    new = len(c) - crashes; crashes = len(c); return new > 0


def sig(r):
    return hashlib.md5("|".join(sorted(set(re.sub(r"[\d٠-٩:]+", "#", t) for t in texts(r)))).encode()).hexdigest()[:10]


def fullsig(r):
    return hashlib.md5("|".join(f"{n.get('text')}{n.get('content-desc')}{n.get('checked')}{n.get('selected')}{n.get('focused')}{n.get('bounds')}" for n in nodes(r)).encode()).hexdigest()[:10]


def flag(name, kind, detail):
    FL.write(f"{JOB}\t{LANG}\t{name}\t{kind}\t{detail[:400]}\n"); FL.flush(); print(name, kind, detail[:140], flush=True)


AR = re.compile(r"[\u0600-\u06ff]"); LAT = re.compile(r"[A-Za-z]{3,}")


def checks(name, r):
    ns = nodes(r); px = D / 160
    if len(ns) < 4: flag(name, "EMPTY", str(texts(r))[:200])
    for t in texts(r):
        if ERR.search(t): flag(name, "ERRTEXT", t)
        if LANG == "ar" and LAT.search(t) and not AR.search(t): flag(name, "LATIN_IN_AR", t)
        if LANG in ("en", "fr", "tr", "id", "ru") and AR.search(t) and len(t) < 160: flag(name, "ARABIC_IN_" + LANG, t)
    cl = [(b(n), label(n)) for n in ns if n.get("clickable") == "true"]
    tv = [(b(n), n.get("text")) for n in ns if (n.get("text") or "").strip()]
    seen = set()
    for (x1, y1, x2, y2), (l, rid) in cl:
        w, h = x2 - x1, y2 - y1
        if w <= 0 or h <= 0: continue
        if not l and not rid: flag(name, "UNLABELED", f"{x1},{y1},{x2},{y2}")
        elif not l: flag(name, "NO_A11Y_LABEL", f"{rid} {x1},{y1},{x2},{y2}")
        # المقصوصُ بحافّة الشاشة لا يُحسب
        if min(w, h) < 40 * px and y1 > 60 and y2 < H - 100 and x1 > 2 and x2 < W - 2: flag(name, "SMALL_TARGET", f"{l or rid} {w/px:.0f}x{h/px:.0f}dp")
    for i in range(len(tv)):
        (a1, a2, a3, a4), ta = tv[i]
        if a3 - a1 < 4 or a4 - a2 < 4: flag(name, "ZERO_TEXT", ta); continue
        if a1 < 0 or a3 > W: flag(name, "OFFSCREEN_X", f"{ta} {a1}-{a3}")
        for j in range(i + 1, len(tv)):
            (c1, c2, c3, c4), tb = tv[j]
            ix, iy = min(a3, c3) - max(a1, c1), min(a4, c4) - max(a2, c2)
            if ix > 6 * px and iy > 6 * px and ta != tb and not (a1 <= c1 and a2 <= c2 and a3 >= c3 and a4 >= c4) and not (c1 <= a1 and c2 <= a2 and c3 >= a3 and c4 >= a4):
                k = (ta[:20], tb[:20])
                if k not in seen: seen.add(k); flag(name, "TEXT_OVERLAP", f"«{ta[:50]}» × «{tb[:50]}» {ix/px:.0f}x{iy/px:.0f}dp")


n_shot = 0; CR = None; CONTRAST = ("light", "night", "drive")


def shot(name):
    global n_shot
    n_shot += 1; nm = f"{n_shot:03d}_" + re.sub(r"[^\w]+", "_", name)[:60]
    p = os.path.join(SH, nm)
    sh(f"adb exec-out screencap -p > '{p}.png'")
    try:
        from PIL import Image
        if CR is not None and JOB in CONTRAST: contrast(name, CR, p + ".png")
        im = Image.open(p + ".png").convert("RGB"); im.thumbnail((400, 900)); im.save(p + ".jpg", quality=62); os.remove(p + ".png")
    except Exception as e: print("shot", e)
    return nm


def _lum(c):
    f = [(v / 255) / 12.92 if v <= 10.3 else (((v / 255) + .055) / 1.055) ** 2.4 for v in c[:3]]
    return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]


def contrast(name, r, png):
    """تباينُ كلِّ نصٍّ مع خلفيّته من اللقطة نفسها (WCAG): أقلُّ من ٣ للنصّ ⇒ إشارة."""
    from PIL import Image
    im = Image.open(png).convert("RGB"); sx, sy = im.width / W, im.height / H; done = set()
    for n in nodes(r):
        tx = (n.get("text") or "").strip(); x1, y1, x2, y2 = b(n)
        if len(tx) < 2 or x2 - x1 < 12 or y2 - y1 < 12 or y1 < 0 or y2 > H or x1 < 0 or x2 > W or n.get("enabled") == "false": continue
        c = im.crop((int(x1 * sx), int(y1 * sy), int(x2 * sx), int(y2 * sy)))
        q = c.quantize(8).convert("RGB").getcolors(100000) or []
        q.sort(reverse=True); bg = q[0][1]; tot = sum(k for k, _ in q)
        best = max((max(_lum(bg), _lum(co)) + .05) / (min(_lum(bg), _lum(co)) + .05) for k, co in q if k > tot * .004) if len(q) > 1 else 1
        if best < 3 and tx[:30] not in done: done.add(tx[:30]); flag(name, "LOW_CONTRAST", f"{best:.1f} «{tx[:60]}» {x1},{y1},{x2},{y2} bg={bg}")


def rec(name, r, extra=None):
    ns = nodes(r)
    d = {"name": name, "t": round(time.time() - T0), "texts": texts(r)[:60], "n": len(ns), "prog": any("ProgressBar" in (n.get("class") or "") for n in ns),
         "clicks": [list(label(n)) + [n.get("bounds")] for n in ns if n.get("clickable") == "true"][:60]}
    if extra: d.update(extra)
    globals()["CR"] = r; d["shot"] = shot(name); globals()["CR"] = None
    STEPS.write(json.dumps(d, ensure_ascii=False) + "\n"); STEPS.flush()
    if crash(): flag(name, "CRASH", adb("logcat -d -b crash")[-1500:].replace("\n", " ⏎ "))
    p, a = fg()
    if p and p != PKG: flag(name, "LEFT_APP", p + "/" + a)
    if "Application Not Responding" in adb("shell dumpsys window windows"): flag(name, "ANR", "")
    checks(name, r)
    return d


def launch(route=None, extra="", wait=5, stop=True):
    globals()["START"] = 0
    if stop: adb(f"shell am force-stop {PKG}")
    e = f"--es openRoute \"'{route}'\"" if route else ""
    adb(f"shell \"am start -W -n {ACT} {e.replace(chr(34), '')} --es tasmiCloud off {extra}\"", 40); time.sleep(wait)


def setup(size="720x1612", dens=320, font="1.0", lang="ar", dark=False):
    global W, H, D, LANG
    W, H = map(int, size.split("x")); D = dens; LANG = lang
    adb(f"shell wm size {size}"); adb(f"shell wm density {dens}"); adb(f"shell settings put system font_scale {font}")
    adb(f"shell cmd uimode night {'yes' if dark else 'no'}"); adb(f"shell cmd locale set-app-locales {PKG} --locales {lang}")
    adb("shell settings put global window_animation_scale 0"); time.sleep(1)


def swipe(up=True):
    a, c = int(H * .72), int(H * .3)
    if not up: a, c = c, a
    adb(f"shell input swipe {W//2} {a} {W//2} {c} 350"); time.sleep(1.1)


def tour(routes, scrolls=3, tag="", wait=5):
    for rt in routes:
        if left() < 60: flag(rt, "BUDGET", "انتهى الوقت"); break
        launch(rt, wait=wait); r = dump(); nm = f"{tag}{rt}"; d = rec(nm, r)
        if d["prog"]:
            time.sleep(12); r = dump(); d = rec(nm + "_later", r)
            if d["prog"]: flag(nm, "STILL_LOADING_17S", "")
        last = fullsig(r)
        for k in range(scrolls):
            swipe(); r = dump(); s = fullsig(r)
            if s == last: break
            last = s; rec(f"{nm}_s{k+1}", r)


def crawl(routes, maxper=26):
    """يلمس كلَّ عنصرٍ قابلٍ للّمس مرّةً: بلا تغيّرٍ في الشاشة ⇒ DEAD؛ وما فتح شاشةً جديدةً يُفحص ويُصوَّر؛ ثم الرجوع."""
    seen_keys, seen_sig = set(), set()
    for rt in routes:
        launch(rt); base = dump(); bs = sig(base); rec("crawl:" + rt, base); done = 0
        for page in range(3):
            r = dump(); items = []
            for n in nodes(r):
                if n.get("clickable") != "true" or n.get("enabled") != "true": continue
                x1, y1, x2, y2 = b(n); l, rid = label(n)
                if x2 - x1 < 16 or y2 - y1 < 16 or SKIP.search(l) or y2 > H * .985: continue
                key = (rt if not rid else "", rid, re.sub(r"[\d٠-٩]+", "#", l)[:40])
                if key in seen_keys: continue
                items.append((key, (x1 + x2) // 2, (y1 + y2) // 2, l or rid))
            for key, x, y, l in items:
                if done >= maxper or left() < 60: break
                seen_keys.add(key); done += 1
                before = dump(); fb, sb = fullsig(before), sig(before)
                adb("logcat -c -b main"); adb(f"shell input tap {x} {y}"); time.sleep(2)
                p, a = fg(); after = dump(); nm = f"{rt}>{l[:30]}"
                if p != PKG:
                    flag(nm, "OPENS_EXTERNAL", f"{p}/{a}"); adb("shell input keyevent 4"); time.sleep(1.2)
                    if fg()[0] != PKG: launch(rt)
                    continue
                if fullsig(after) == fb:
                    time.sleep(1.5); after = dump()
                    if fullsig(after) == fb:
                        toast = "Toast" in adb("logcat -d -b main -s NotificationService Toast"); flag(nm, "NO_EFFECT", f"{key[1]} toast={toast} @{x},{y}")
                        continue
                sa = sig(after)
                if sa != sb and sa not in seen_sig:
                    seen_sig.add(sa); rec(nm, after)
                    if crashes: pass
                adb("shell input keyevent 4"); time.sleep(1.2)
                if fg()[0] != PKG or sig(dump()) != sb:
                    launch(rt)
                    for _ in range(page): swipe()
            if done >= maxper or left() < 60: break
            f0 = fullsig(dump()); swipe()
            if fullsig(dump()) == f0: break
        if left() < 60: flag(rt, "BUDGET", ""); break


MAIN = ROUTES
def j_ar(): setup(); tour(MAIN, 3)
def j_big(): setup("720x1280", 360, "1.3", "ar", True); tour([r for r in MAIN if r != "QuranSurah|114|"], 2)
def j_big2(): setup("720x1280", 360, "2.0", "ar", False); tour(["Quran", "QuranIndex", "Tasmi", "Hifz", "Daily", "Prayer", "Adhkar", "Wird", "Settings", "Premium", "Ask|", "More", "LearnRead", "HifzTool|HOME", "Ulum"], 1)
def j_langs():
    for lg in ("en", "fr", "tr", "ur", "in", "ru"):
        setup(lang=lg); tour(["Quran", "QuranIndex", "Tasmi", "ReciteWithMe", "Hifz", "HifzTool|HOME", "Daily", "Prayer", "Adhkar", "Wird", "Ulum", "LearnRead", "Settings", "Storage", "Premium", "Minutes", "Donate", "About", "Ask|", "More"], 0, lg + ":", 4)
def j_crawl1(): setup(); crawl(["Quran", "QuranSurah|2|255", "QuranIndex", "ReciterPick", "Tasmi", "ReciteWithMe", "Hifz", "HifzTool|HOME", "HifzTool|QUIZ", "HifzTool|MISTAKES", "ErrorMap"])
def j_crawl2(): setup(); crawl(["Daily", "Prayer", "Qibla", "Adhkar", "Wird", "More", "Ulum", "Tafsir", "Tajweed", "Compare", "LearnRead"])
def j_crawl3(): setup(); crawl(["Settings", "Storage", "Premium", "Minutes", "Donate", "About", "Privacy", "Ask|", "LongTasmi|0|6|false|-|-|الفاتحة"])


def tapt(t, exact=False, res=False):
    for n in nodes(dump()):
        l, rid = label(n)
        own = [(n.get("text") or "").strip(), (n.get("content-desc") or "").strip()]
        if (res and rid == t and n.get("resource-id")) or (not res and any((o == t) if exact else (t in o) for o in own if o)):
            x1, y1, x2, y2 = b(n); adb(f"shell input tap {(x1+x2)//2} {(y1+y2)//2}"); return True
    return False


def j_states():
    # (١) أوّل فتحٍ بلا شبكة ثم الشاشات بلا شبكة
    adb(f"shell pm clear {PKG}"); setup()
    adb("shell svc wifi disable"); adb("shell svc data disable"); time.sleep(2)
    launch(wait=14); rec("offline:first", dump())
    tour([r for r in MAIN if r not in ("QuranSurah|1|", "QuranSurah|114|", "About", "Privacy")], 0, "offline:", 5)
    adb("shell svc wifi enable"); adb("shell svc data enable"); time.sleep(8)
    # (٢) الروايات
    for rw in ("warsh", "qalun"):
        for rt in ("Quran", "QuranIndex", "QuranSurah|2|255", "Tasmi", "ReciteWithMe", "Hifz", "Compare", "ReciterPick"):
            launch(rt, f"--es setRiwaya {rw}", 6); rec(f"{rw}:{rt}", dump())
    launch("Quran", "--es setRiwaya hafs", 4)
    # (٣) لوحٌ عريض وأفقي
    setup("1280x800", 213); tour(["Quran", "Tasmi", "Hifz", "Daily", "Settings", "Ulum", "Premium", "Ask|", "Adhkar"], 0, "tablet:", 5)
    setup("1612x720", 320); tour(["Quran", "Tasmi", "ReciteWithMe", "Hifz", "Daily", "Prayer", "Settings", "Premium", "Ask|", "LearnRead"], 1, "land:", 5)
    setup()
    # (٤) موتُ العملية في الخلفية ثم العودة
    for rt in ("QuranSurah|18|50", "Adhkar", "Settings", "HifzTool|QUIZ", "Ulum", "Ask|", "Wird"):
        launch(rt); a = dump(); adb("shell input keyevent 3"); time.sleep(2); adb(f"shell am kill {PKG}"); time.sleep(1)
        adb(f"shell monkey -p {PKG} -c android.intent.category.LAUNCHER 1"); time.sleep(6); c = dump(); rec("killed:" + rt, c)
        ta, tc = set(texts(a)), set(texts(c)); 
        if len(ta & tc) < .5 * max(1, len(ta)): flag("killed:" + rt, "STATE_LOST", f"before={list(ta)[:6]} after={list(tc)[:6]}")
    # (٥) تدوير
    for rt in ("Quran", "Hifz", "Adhkar", "Wird", "HifzTool|QUIZ"):
        launch(rt); a = dump(); adb("shell settings put system accelerometer_rotation 0"); adb("shell settings put system user_rotation 1"); time.sleep(3); rec("rot:" + rt, dump())
        adb("shell settings put system user_rotation 0"); time.sleep(3); c = dump()
        if len(set(texts(a)) & set(texts(c))) < .5 * max(1, len(set(texts(a)))): flag("rot:" + rt, "STATE_LOST", str(texts(c))[:200])


def j_deny():
    """كلُّ الأذون مرفوضةٌ نهائياً: لا سقوط، ولا زرٌّ صامت."""
    setup()
    for p in ("RECORD_AUDIO", "POST_NOTIFICATIONS", "ACCESS_COARSE_LOCATION"):
        adb(f"shell pm revoke {PKG} android.permission.{p}"); adb(f"shell pm set-permission-flags {PKG} android.permission.{p} user-set user-fixed")
    adb(f"shell appops set {PKG} SCHEDULE_EXACT_ALARM deny")
    crawl(["ReciteWithMe", "Tasmi", "LongTasmi", "HifzFlow", "Ask|", "Qibla", "Prayer", "Daily", "Adhkar"], 12)


def adstate():
    p, a = fg(); t = " | ".join(texts(dump()))
    if "AdActivity" in a: return "AD"
    if "سنواصل بعد قليل" in t: return "NOTICE"
    if "بلا إعلانات" in t and "إغلاق" in t: return "PROMO"
    return "APP"


def put(name, xml):
    open("/tmp/p.xml", "w").write("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n" + xml + "\n</map>\n")
    adb("push /tmp/p.xml /data/local/tmp/p.xml"); adb("shell chmod 644 /data/local/tmp/p.xml"); adb(f"shell run-as {PKG} cp /data/local/tmp/p.xml shared_prefs/{name}.xml")


TAGS = {0: "المصحف", 1: "سمّع", 2: "حفظي", 3: "يومي"}


NAVX = {0: 618, 1: 445, 2: 273, 3: 100}


def nav(t):
    adb(f"shell input tap {NAVX[t]} 1455"); return True


START = 0


def walk(order, tag, gap=3.0):
    global START
    """يتنقّل بين التبويبات ويسجّل ما ظهر بعد كلّ انتقال، ويغلق ما ظهر."""
    prev = START; res = []
    for k, t in enumerate(order):
        ok = nav(t); st = []
        for _ in range(3): time.sleep(gap / 3); st.append(adstate())
        s = "AD" if "AD" in st else "PROMO" if "PROMO" in st else "NOTICE" if "NOTICE" in st else "APP"
        res.append(f"{TAGS[prev]}→{TAGS[t]}:{s}{'' if ok else '(لم يُلمس)'}")
        if s != "APP": shot(f"{tag}_{k}_{s}")
        if s in ("AD", "NOTICE"):
            time.sleep(6); shot(f"{tag}_{k}_after6s"); adb("shell input keyevent 4"); time.sleep(2)
            if adstate() == "AD": flag(tag, "AD_NOT_CLOSED_BY_BACK", ""); adb("shell input keyevent 4"); time.sleep(2)
        if s == "PROMO": adb("shell input keyevent 4"); time.sleep(1)
        if 0 in (prev, t) and s != "APP": flag(tag, "AD_IN_MUSHAF", res[-1])
        prev = START = t
    FL.write(f"{JOB}\t{LANG}\t{tag}\tWALK\t{' · '.join(res)}\n"); FL.flush()
    FL.write(f"{JOB}\t{LANG}\t{tag}\tADLOG\t" + adb("logcat -d -s MushafakAds:* RafiqBilling:* RafiqGift:*")[-3500:].replace("\n", " ⏎ ") + "\n"); FL.flush()


def cached_play():
    now = int(time.time() * 1000) - 3_600_000
    put("billing_meta", f'<long name="last_ok_ms" value="{now}" />\n<boolean name="pending_seen" value="false" />')


def j_ads():
    setup(); launch(wait=12); O = [1, 2, 3, 2, 1, 0, 1, 0, 3, 0]
    # (أ) بالمنفذ
    adb("logcat -c"); launch(extra="--ez adsProbe true", wait=16); walk(O, "A_probe")
    # (ب) بلا منفذٍ مع جواب Play محفوظ: قبل ٣ دقائق ثم بعدها
    adb(f"shell am force-stop {PKG}"); cached_play(); adb(f"shell run-as {PKG} rm -f shared_prefs/ads_interstitial.xml")
    adb("logcat -c"); launch(wait=14); walk([1, 2, 3], "B_noprobe_before3min"); t = time.time()
    while time.time() - t < 175: time.sleep(10); adb("shell input swipe 360 900 360 800 200")
    walk([2, 3, 1, 2, 0, 1, 0], "B_noprobe_after3min")
    walk([2, 3], "B_second_within5min")
    # (ج) الترويج: الخانةُ الخامسة
    adb(f"shell am force-stop {PKG}"); put("ads_interstitial", '<int name="slots" value="4" />'); adb("logcat -c"); launch(extra="--ez adsProbe true", wait=14); walk([1, 2, 3], "C_promo")
    # (د) تجربةٌ سارية: محفوظةٌ محلياً كما تُحفظ بعد التفعيل ثم إعادةُ فتح التطبيق
    adb(f"shell am force-stop {PKG}"); exp = int(time.time()) + 20 * 3600
    adb("logcat -c"); launch(extra="--ez adsProbe true --ei trialProbeHours 20", wait=16); shot("D_trial"); walk([1, 2, 3, 1], "D_trial_active")
    # (هـ) مشترك
    adb(f"shell am force-stop {PKG}"); adb(f"shell run-as {PKG} rm -f shared_prefs/rewards_210.xml"); put("monetization", '<boolean name="premium" value="true" />')
    adb("logcat -c"); launch(extra="--ez adsProbe true", wait=14); walk([1, 2, 3, 1], "E_subscriber")
    launch("Ulum", "--ez adsProbe true", 10); rec("E_sub_ulum", dump())
    adb(f"shell am force-stop {PKG}"); adb(f"shell run-as {PKG} rm -f shared_prefs/monetization.xml")
    # (و) تغيّرُ حجم الخطّ أثناء «سنواصل بعد قليل» (إعادةُ إنشاء النشاط): هل يعلق الإشعار؟
    adb(f"shell run-as {PKG} rm -f shared_prefs/ads_interstitial.xml")
    launch(extra="--ez adsProbe true", wait=16); nav(1); time.sleep(4)
    if True:
        adb(f"shell \"input tap {NAVX[2]} 1455; sleep 0.4; settings put system font_scale 1.15\""); time.sleep(8)
        s = adstate(); shot("F_recreate_" + s); time.sleep(8); s2 = adstate(); shot("F_recreate_later_" + s2)
        adb("shell input keyevent 4"); time.sleep(1.5); s3 = adstate(); shot("F_after_back_" + s3); FL.write(f"{JOB}\t{LANG}\tF_recreate\tRESULT\t{s}/{s2}/{s3}\n"); FL.flush()
    adb("shell settings put system font_scale 1.0")
    # (ز) رفُّ الكتب: بالمنفذ وبدونه
    adb(f"shell am force-stop {PKG}"); cached_play(); adb("logcat -c"); launch("Ulum", wait=10); r = dump(); rec("G_ulum", r)
    for ex, tg in (("", "G_noprobe"), ("--ez adsProbe true", "G_probe")):
        launch("Ulum", ex, 8); tapt("الحديث", True); time.sleep(14); rec(tg + "_shelf", dump())
        for k in range(10):
            swipe(); time.sleep(1)
            if "أبلغ عن الإعلان" in " ".join(texts(dump())): break
        time.sleep(2); rec(tg + "_scrolled", dump())
    FL.write(f"{JOB}\t{LANG}\tG\tADLOG\t" + adb("logcat -d -s MushafakAds:* Ads:*")[-3000:].replace("\n", " ⏎ ") + "\n")
    # (ح) دقائق المكافأة: بالمنفذ وبدونه
    for ex, tg in (("", "H_noprobe"), ("--ez adsProbe true", "H_probe")):
        launch("Daily", ex, 10); tapt("rewards_top", res=True); time.sleep(3); rec(tg + "_hub", dump()); tapt("دقائق مقابل إعلان"); time.sleep(16); rec(tg + "_ads", dump())
        if tapt("شاهد إعلاناً ("):
            time.sleep(12); rec(tg + "_watch", dump()); time.sleep(30); shot(tg + "_watch30"); adb("shell input keyevent 4"); time.sleep(3); rec(tg + "_after", dump())
    # (ط) تسميعٌ وإذاعةٌ بلا إعلان
    launch("ReciteWithMe", "--ez adsProbe true", 14); shot("I_recite")
    adb("shell svc wifi disable"); adb("shell svc data disable"); launch(extra="--ez adsProbe true", wait=12); walk([1, 2, 3], "J_offline"); adb("shell svc wifi enable"); adb("shell svc data enable")


def j_perf():
    """قياسٌ للمقارنة بين حزمتين على المحاكي نفسه: الفتحُ البارد، والذاكرةُ والشبكةُ بعد 40 ث في المصحف، وتقليبُ الصفحات."""
    setup(); launch(wait=20); adb(f"shell am force-stop {PKG}"); cached_play()
    def net(): 
        t = adb("shell cat /proc/net/dev"); return sum(int(l.split(":")[1].split()[0]) + int(l.split(":")[1].split()[8]) for l in t.splitlines() if re.match(r"\s*(eth0|wlan0|radio0):", l))
    uid = (re.search(r"userId=(\d+)", adb(f"shell dumpsys package {PKG}")) or [0, "0"])[1]
    adb("root"); time.sleep(4)
    def appnet():
        t = adb("shell dumpsys connectivity trafficcontroller"); m = re.search(r"mAppUidStatsMap[^\n]*\n(?:.*\n)*?\s*" + uid + r" (\d+) \d+ (\d+)", t); return int(m[1]) + int(m[2]) if m else -1
    a0 = appnet()
    for k in range(8):
        adb(f"shell am force-stop {PKG}"); time.sleep(3); n0 = net()
        o = adb(f"shell am start -W -n {ACT}", 60); tt = re.search(r"TotalTime: (\d+)", o); time.sleep(40)
        n1 = net(); m = adb(f"shell dumpsys meminfo {PKG}"); pss = re.search(r"TOTAL PSS:\s+(\d+)", m) or re.search(r"TOTAL\s+(\d+)", m)
        pid = adb(f"shell pidof {PKG}").split(); th = adb(f"shell ls /proc/{pid[0]}/task").split() if pid else []
        cpu = adb(f"shell cat /proc/{pid[0]}/stat").split() if pid else []
        FL.write(f"{JOB}\t{LANG}\trun{k}\tPERF\tstart={tt and tt.group(1)} pss_kb={pss and pss.group(1)} net_b={n1-n0} app_net={appnet()-a0} threads={len(th)} cpu_ticks={int(cpu[13])+int(cpu[14]) if len(cpu)>15 else ''}\n"); FL.flush()
    adb(f"shell dumpsys gfxinfo {PKG} reset")
    for k in range(25): adb("shell input swipe 150 800 600 800 180"); time.sleep(.6)
    g = adb(f"shell dumpsys gfxinfo {PKG}"); shot("perf_end")
    FL.write(f"{JOB}\t{LANG}\tpages\tPERF\t" + " | ".join(l.strip() for l in g.splitlines() if re.search(r"Total frames|Janky frames:|percentile", l))[:600] + "\n")


def info(name, kind, d): FL.write(f"{JOB}\t{LANG}\t{name}\t{kind}\t{d[:900]}\n"); FL.flush()


RW = {"hafs": "حفص", "warsh": "ورش", "qalun": "قالون", "shuba": "شعبة", "douri": "الدوري", "sousi": "السوسي"}


def riw(ids):
    """كلُّ روايةٍ بشاشاتها: الصفحات والنصّ والخطّ والترقيم والبحث والصوت والتنزيل، ثم ما بعد التبديل (إعلانات · إعدادات · بقاء الاختيار · بلا شبكة)."""
    setup(); launch(wait=10)
    R2 = "https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev"
    for r in RW: info("remote:" + r, "HTTP", sh(f"curl -s -o /dev/null -w '%{{http_code}} %{{size_download}}' {R2}/mapping/{r}.jz"))
    for r in ids:
        ex = f"--es setRiwaya {r}"; adb("logcat -c")
        launch("Quran", ex, 14); d = rec(f"{r}:Quran", dump())
        if tapt("اقرأ المكتوب"): time.sleep(9); rec(f"{r}:Quran_written", dump())
        for rt in ("QuranSurah|1|1", "QuranSurah|2|255", "QuranSurah|18|1", "QuranIndex", "ReciterPick", "Tasmi", "ReciteWithMe", "Hifz", "HifzTool|QUIZ", "Tafsir", "Tajweed", "Compare", "Settings", "Storage", "Wird"):
            launch(rt, wait=7); rec(f"{r}:{rt}", dump())
        # ورقةُ الآية وفروق الروايات
        launch("QuranSurah|2|255", wait=8); adb("shell input swipe 360 760 360 760 900"); time.sleep(2.5); rec(f"{r}:sheet", dump())
        if tapt("فروق"): time.sleep(3); rec(f"{r}:farsh", dump())
        # البحث برقمٍ بعدّ الرواية
        launch("Quran", wait=6); tapt("usearch_topbar", res=True); time.sleep(2); adb("shell input text 2:255"); time.sleep(5); rec(f"{r}:search", dump())
        # الصوت
        launch("QuranSurah|36|1", wait=8); tapt("تشغيل", True); time.sleep(12); ms = adb("shell dumpsys media_session")
        info(f"{r}:audio", "AUDIO", " | ".join(l.strip() for l in ms.splitlines() if re.search(r"state=PlaybackState|description=", l))[:400]); rec(f"{r}:audio", dump())
        # التنزيل
        launch("QuranIndex", wait=6)
        if tapt("نزّل"): time.sleep(6); rec(f"{r}:download", dump())
        # التبديل من الواجهة
        launch("Quran", wait=6)
        if tapt("تُعرض لك رواية") or tapt("غيّرها"): time.sleep(3); rec(f"{r}:switch_sheet", dump())
        # إعلاناتٌ بعد التبديل
        launch(extra=ex + " --ez adsProbe true", wait=14); walk([1, 2, 0, 3, 0], f"{r}:ads")
        # الاختيار يبقى بعد إغلاق التطبيق، وبلا شبكة
        adb("shell svc wifi disable"); adb("shell svc data disable"); launch("QuranSurah|2|255", wait=9); rec(f"{r}:offline", dump()); adb("shell svc wifi enable"); adb("shell svc data enable"); time.sleep(6)
        info(f"{r}:files", "FILES", adb(f"shell run-as {PKG} find files -name '*{r}*' -o -name '*.ttf' -o -path '*mapping*' -type f").replace("\n", " "))
        info(f"{r}:log", "LOG", " ⏎ ".join(l[-220:] for l in adb("logcat -d *:W").splitlines() if re.search(r"RiwayaQuranFont|mapping|RemoteJz|Mushaf", l))[-900:])


def j_peek():
    for r in ("warsh", "qalun", "douri", "sousi"):
        sh(f"curl -s -A 'QuranRafiq/1 (Android; mushafak)' -o {OUT}/{r}.jz https://pub-2c2e1dcd92e84a2898820dd38d3e09e6.r2.dev/mapping/{r}.jz")


def j_audio():
    """سماعُ أوّل قارئين لكلّ رواية: هل يعمل الصوتُ فعلاً ويتقدّم الموضع؟"""
    setup(); launch(wait=10)
    def pos():
        t = adb("shell dumpsys media_session"); i = t.find(PKG); m = re.search(r"state=PlaybackState \{state=(\w+)[^,]*, position=(\d+)", t[i:]) if i >= 0 else None
        d = re.search(r"description=([^\n]*)", t[i:]) if i >= 0 else None
        return (m and m[1], m and int(m[2]), d and d[1][:120])
    for r in RW:
        for k in (0, 1):
            launch("ReciterPick", f"--es setRiwaya {r}", 8)
            bs = [b(n) for n in nodes(dump()) if (n.get("content-desc") or "") == "استماع"]
            if len(bs) <= k: info(f"{r}:audio{k}", "PLAY", f"لا قارئ {k}"); continue
            x1, y1, x2, y2 = bs[k]; adb("logcat -c"); adb(f"shell input tap {(x1+x2)//2} {(y1+y2)//2}"); time.sleep(12); a = pos(); time.sleep(5); c = pos()
            info(f"{r}:audio{k}", "PLAY", f"{a} -> {c} err=" + " ⏎ ".join(l[-160:] for l in adb("logcat -d *:W").splitlines() if re.search(r"ExoPlayer|PlaybackException|RafiqNet", l))[:300]); rec(f"{r}:audio{k}", dump())


def j_pick():
    """«سمّع معي» ▸ اختر موضع البدء لكلّ رواية: هل يُقبل الموضع؟"""
    setup(); launch(wait=10)
    for r in RW:
        launch("ReciteWithMe", f"--es setRiwaya {r}", 9); tapt("اختر موضع البدء"); time.sleep(5); rec(f"{r}:pick", dump())
        info(f"{r}:pick", "PICK", " ¦ ".join(texts(dump()))[-500:] + " ENABLED=" + str([(label(n)[0], n.get("enabled")) for n in nodes(dump()) if "اعتمد" in label(n)[0]]))
        launch("Quran", wait=5); tapt("usearch_topbar", res=True); time.sleep(2); adb("shell input text 2:255"); time.sleep(4); info(f"{r}:search", "SEARCH", " ¦ ".join(texts(dump()))[:400])
        launch("QuranIndex", wait=6)
        if tapt("نزّل"): time.sleep(4); info(f"{r}:dl", "DL", " ¦ ".join(texts(dump()))[:500])


def j_riwa(): riw(["hafs", "warsh"])
def j_riwb(): riw(["qalun", "shuba"])
def j_riwc(): riw(["douri", "sousi"])


def j_light(): setup(); tour(MAIN, 2, "L:")
def j_night(): setup(dark=True); tour(MAIN, 2, "N:")


LSCR = ["Quran", "Tasmi", "ReciteWithMe", "Hifz", "Daily", "Prayer", "Settings", "Premium", "Minutes", "LearnRead", "Ulum", "More"]
def lng(ls):
    for lg in ls: setup("720x1440", 340, "1.15", lg); tour(LSCR, 0, lg + ":", 4)
def j_lga(): lng(["am", "az", "bn", "bs", "ckb", "de", "es"])
def j_lgb(): lng(["fa", "ha", "hi", "kk", "ml", "ms", "ps"])
def j_lgc(): lng(["so", "sq", "sw", "ta", "uz", "yo", "ur"])


def mk(seed, routes, n=2500, **k):
    setup(**k)
    for i, rt in enumerate(routes):
        if left() < 200: break
        launch(rt, wait=4)
        o = adb(f"shell monkey -p {PKG} -s {seed + i} --throttle 120 --pct-syskeys 0 --pct-anyevent 0 --pct-appswitch 3 --pct-rotation 3 --ignore-security-exceptions {n}", 900)
        m = re.search(r"// CRASH[\s\S]{0,1800}|NOT RESPONDING[\s\S]{0,1200}", o)
        if m: flag(f"monkey:{rt}", "CRASH", m[0].replace("\n", " ⏎ ")[:2000])
        info(f"monkey:{rt}", "END", o[-160:].replace("\n", " ")); 
        if crash(): flag(f"monkey:{rt}", "CRASHLOG", adb("logcat -d -b crash")[-1800:].replace("\n", " ⏎ "))
        adb("shell settings put system user_rotation 0")


def j_mka(): mk(101, ["Quran", "QuranSurah|2|255", "Tasmi", "ReciteWithMe", "Hifz", "HifzTool|QUIZ"])
def j_mkb(): mk(211, ["Daily", "Adhkar", "Wird", "Prayer", "Settings", "More"], dark=True)
def j_mkc(): mk(307, ["Ulum", "Tafsir", "Tajweed", "Compare", "LearnRead", "Ask|", "Storage"], lang="fr")


def j_dnk():
    """«لا تُبقِ الأنشطة»: كلُّ خروجٍ يدمّر النشاط، والعودةُ تستعيد الشاشة."""
    setup(); adb("shell settings put global always_finish_activities 1")
    for rt in MAIN:
        if left() < 60: break
        launch(rt); a = dump(); adb("shell input keyevent 3"); time.sleep(2); adb(f"shell monkey -p {PKG} -c android.intent.category.LAUNCHER 1"); time.sleep(5); c = dump(); rec("dnk:" + rt, c)
        ta, tc = set(texts(a)), set(texts(c))
        if len(ta & tc) < .5 * max(1, len(ta)): flag("dnk:" + rt, "STATE_LOST", f"before={list(ta)[:6]} after={list(tc)[:6]}")
    adb("shell settings put global always_finish_activities 0")


def j_boot():
    """قفلُ الشاشة ثم إعادةُ التشغيل: لا سقوطَ قبل أوّل فتحٍ ولا بعده."""
    setup(); launch(wait=10); adb("shell locksettings set-pin 1234"); adb("reboot"); time.sleep(5); sh("adb wait-for-device", 180)
    for _ in range(60):
        if adb("shell getprop sys.boot_completed").strip() == "1": break
        time.sleep(3)
    time.sleep(60); info("boot", "LOCKED", adb("logcat -d -b crash")[-1500:].replace("\n", " ⏎ "))
    adb("shell input keyevent 224"); time.sleep(1); adb("shell input swipe 360 1200 360 300 300"); time.sleep(2); adb("shell input text 1234"); adb("shell input keyevent 66"); time.sleep(40)
    info("boot", "UNLOCKED", adb("logcat -d -b crash")[-1500:].replace("\n", " ⏎ ")); info("boot", "ALARMS", adb(f"shell dumpsys alarm | grep -A3 {PKG}")[:900].replace("\n", " ⏎ ")); launch(wait=8); rec("boot:open", dump()); adb("shell locksettings clear --old 1234")


def rootlang(lang):
    adb("root"); time.sleep(3); adb(f"shell setprop persist.sys.locale {lang}"); adb("shell stop"); time.sleep(2); adb("shell start"); time.sleep(5)
    for _ in range(60):
        if "mCurrentFocus" in adb("shell dumpsys window windows") and adb("shell getprop sys.boot_completed").strip() == "1": break
        time.sleep(3)
    time.sleep(20)


def j_a24(): rootlang("ar-DZ"); setup("480x854", 240); launch(wait=20); tour(MAIN, 1, "a24:", 8)
def j_a24c(): rootlang("ar-DZ"); setup("480x854", 240); launch(wait=20); crawl(["Quran", "Tasmi", "ReciteWithMe", "Hifz", "Daily", "Prayer", "Adhkar", "Settings", "Ulum", "Ask|", "Premium"], 14)
def j_a35(): setup(); tour(MAIN, 1, "a35:")


def j_a24l():
    """أندرويد 7: اختيارُ لغةٍ من مدخل ورقة اللغة — لا سقوطَ، والواجهةُ تتبدّل."""
    setup("480x854", 240); launch(wait=20)
    for lg in ("fr", "ar", "tr"):
        launch(extra=f"--es langProbe {lg}", wait=15); c = crash(); rec("a24l:" + lg, dump()); info("a24l:" + lg, "CRASH" if c else "OK", adb("logcat -d -s RafiqLangPack")[-300:].replace("\n", " ") + (adb("logcat -d -b crash")[-900:].replace("\n", " ⏎ ") if c else ""))


def j_nocfg():
    """تهيئةٌ لم تصل عند الإقلاع: هل تعود الإعلاناتُ بعد عودة الشبكة بلا إغلاق التطبيق؟ عبر 🎁 في «يومي»."""
    def st(n):
        r = dump(); rec(n, r); info(n, "ADS", " | ".join(texts(r))[:420] + " ## " + adb("logcat -d -s MushafakAds").replace("\n", " ")[-430:])
    def hub(n):
        for _ in range(3):
            if tapt("rewards_top", res=True): break
            adb("shell input keyevent 4"); time.sleep(3)
        time.sleep(4); st(n + ":hub"); tapt("دقائق مقابل إعلان"); time.sleep(16); st(n + ":ads")
    adb(f"shell pm clear {PKG}"); setup(); adb("logcat -c")
    adb("shell svc wifi disable"); adb("shell svc data disable"); time.sleep(2)
    launch("Daily", "--ez adsProbe true", 20); hub("1offline")
    adb("shell svc wifi enable"); adb("shell svc data enable"); time.sleep(15); st("2online")
    for i in range(2): tapt("أعد المحاولة"); time.sleep(18); st(f"3retry{i}")
    adb("shell input keyevent 3"); time.sleep(3); adb(f"shell monkey -p {PKG} -c android.intent.category.LAUNCHER 1"); time.sleep(20); st("4resume")
    adb("logcat -c"); launch("Daily", "--ez adsProbe true", 20); hub("5restart")


def j_upd():
    """شارةُ التحديث: الخادمُ أعلن رقماً أعلى. بلا متجرٍ تظهر، ومن ثبّت من Play لا تظهر ما لم يقل Play إنّه متاح."""
    def one(n, inst):
        adb(f"uninstall {PKG}"); info(n, "INSTALL", adb(f"install -t -g {inst} app.apk", 240)[-300:].replace("\n", " ")); launch(wait=22)
        adb(f"shell am force-stop {PKG}")
        now = int(time.time() * 1000)
        put("rafiq_update", f"<int name=\"latest_version_code\" value=\"999\" /><long name=\"checked_at_ms\" value=\"{now}\" />")
        launch("Quran", wait=25); r = dump(); rec(n, r)
        seen = any(x.get("resource-id", "").endswith("update_badge") for x in nodes(r))
        info(n, "BADGE", f"{seen} installer=" + adb(f"shell pm list packages -i {PKG}").strip() + " " + adb(f"shell run-as {PKG} cat shared_prefs/rafiq_update.xml").replace("\n", " ")[:400] + (" CRASH" if crash() else ""))
    setup(); one("upd:sideload", ""); one("upd:play", "-i com.android.vending")


def prefs():
    o = {}
    for f in adb(f"shell run-as {PKG} ls shared_prefs databases files").split(): 
        if f.endswith(".xml"):
            x = adb(f"exec-out run-as {PKG} cat shared_prefs/{f}")
            try: o[f] = {n.get("name"): (n.get("value") or n.text or "|".join(sorted((s.text or "") for s in n))) for n in ET.fromstring(x)}
            except ET.ParseError: pass
    return o, adb(f"shell run-as {PKG} find databases files -type f -size +0").split()


def j_upg():
    """ترقيةٌ من نسخةٍ قديمة فوق بياناتها: تُستعمل القديمةُ حقّاً ثم تُثبَّت الجديدةُ فوقها، ويُقارن ما حُفظ."""
    setup(); launch(wait=25)
    for e in ("--es setRiwaya warsh", "--es openMushaf 18,text", "--ez openHifz true", "--ez openQuiz true", "--ez openDaily true", "--ez openWird true", "--ez openPrayer true"):
        launch(extra=e, wait=6); rec("old:" + e.split()[1], dump())
        adb(f"shell monkey -p {PKG} -s 77 --throttle 150 --pct-syskeys 0 --pct-anyevent 0 --pct-appswitch 0 --ignore-security-exceptions --ignore-crashes 350", 300)
    adb(f"shell am force-stop {PKG}"); p0, f0 = prefs(); crash()
    info("upg", "INSTALL", adb("install -r -t -g app.apk", 240)); info("upg", "VER", adb(f"shell dumpsys package {PKG} | grep versionCode"))
    adb("logcat -c"); launch(wait=25); rec("upg:first", dump()); launch(wait=10); rec("upg:second", dump())
    p1, f1 = prefs()
    for f in p0:
        lost = [k for k in p0[f] if k not in p1.get(f, {})]; ch = [f"{k}: {str(p0[f][k])[:40]} => {str(p1[f][k])[:40]}" for k in p0[f] if k in p1.get(f, {}) and p0[f][k] != p1[f][k]]
        if lost: info("upg:" + f, "PREF_LOST", str(lost))
        if ch: info("upg:" + f, "PREF_CHANGED", str(ch))
    info("upg", "FILES_GONE", str([x for x in f0 if x not in f1])); tour(MAIN, 1, "upg:")


def j_perfab():
    """قبل/بعد على المحاكي نفسه بالتناوب: حزمتان app.apk (الجديدة) وbase.apk (الأصل)."""
    res = {"base": [], "new": []}
    for rnd in range(3):
        for tag, apk in (("base", "base.apk"), ("new", "app.apk")) if rnd % 2 == 0 else (("new", "app.apk"), ("base", "base.apk")):
            adb(f"uninstall {PKG}"); adb(f"install -t -g {apk}", 180); adb(f"shell cmd package compile -m speed-profile -f {PKG}", 180)
            setup(); launch(wait=30); adb(f"shell am force-stop {PKG}"); cached_play()
            for k in range(4):
                adb(f"shell am force-stop {PKG}"); time.sleep(4)
                o = adb(f"shell am start -W -n {ACT}", 60); tt = re.search(r"TotalTime: (\d+)", o); time.sleep(30)
                m = adb(f"shell dumpsys meminfo {PKG}"); p = re.search(r"TOTAL PSS:\s+(\d+)", m)
                pid = adb(f"shell pidof {PKG}").split(); th = adb(f"shell ls /proc/{pid[0]}/task").split() if pid else []; cpu = adb(f"shell cat /proc/{pid[0]}/stat").split() if pid else []
                row = [int(tt[1]) if tt else 0, int(p[1]) if p else 0, len(th), int(cpu[13]) + int(cpu[14]) if len(cpu) > 15 else 0]; res[tag].append(row); info(f"r{rnd}{tag}{k}", "PERF", str(row))
    for t in res: info(t, "MEDIAN", str([sorted(c)[len(c) // 2] for c in zip(*res[t])]))


JOBS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("j_")}
try: JOBS[JOB]()
except Exception as e:
    import traceback; flag("runner", "EXC", traceback.format_exc()[-1500:].replace("\n", " ⏎ "))
finally:
    open(os.path.join(OUT, "logcat_err.txt"), "w").write("\n".join(l for l in adb("logcat -d *:W").splitlines() if re.search(r"rafiq|mushafak|StrictMode|FATAL|AndroidRuntime", l, re.I))[-60000:])
    open(os.path.join(OUT, "crash.txt"), "w").write(adb("logcat -d -b crash")[-40000:])
    FL.write(f"{JOB}\t-\tend\tTIME\t{time.time()-T0:.0f}s shots={n_shot}\n"); FL.close(); STEPS.close()
