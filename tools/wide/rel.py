#!/usr/bin/env python3
"""تجربةُ بناء المتجر (غيرِ القابل للتنقيح) على المحاكي. الاستعمال: rel.py <job> <out>؛ يلزمه old.apks وnew.apks وbt.jar في المجلد الحاليّ.
المحاكي google_apis يقبل adb root، فتُقرأ بياناتُ التطبيق وتُقارن قبل التحديث وبعده بلا بناءٍ خاصّ."""
import glob, hashlib, json, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET
PKG = "com.mushafak.app"; ACT = PKG + "/com.ali.rafiq.MainActivity"; DATA = f"/data/data/{PKG}"
JOB, OUT = sys.argv[1], sys.argv[2]; SH = OUT + "/shots"; os.makedirs(SH, exist_ok=True)
F = open(OUT + "/flags.txt", "w", encoding="utf-8"); ST = open(OUT + "/screens.txt", "w", encoding="utf-8"); T0 = time.time()
if JOB == "trial": PKG = "com.mushafak.app.trial"; ACT = PKG + "/com.ali.rafiq.MainActivity"; DATA = f"/data/data/{PKG}"
RW = {"hafs": "حفص", "warsh": "ورش", "qalun": "قالون", "shuba": "شعبة", "douri": "الدوري", "sousi": "السوسي"}
W, H = 720, 1612


def sh(c, t=90):
    try: return subprocess.run(c, shell=True, capture_output=True, timeout=t).stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired: return "TIMEOUT"


def adb(a, t=90): return sh("adb " + a, t)
def say(name, kind, d=""): F.write(f"{JOB}\t{time.time()-T0:.0f}\t{name}\t{kind}\t{str(d)[:1800]}\n"); F.flush(); print(name, kind, str(d)[:160], flush=True)


def dump():
    for _ in range(3):
        x = adb("exec-out uiautomator dump /dev/tty", 40); i, j = x.find("<?xml"), x.rfind("</hierarchy>")
        if 0 <= i < j:
            try: return ET.fromstring(x[i:j + 12])
            except ET.ParseError: pass
        time.sleep(1.5)
    return None


def b(n): m = re.findall(r"-?\d+", n.get("bounds", "")); return tuple(map(int, m)) if len(m) == 4 else (0, 0, 0, 0)
def nodes(r): return [] if r is None else [n for n in r.iter("node") if n.get("package") == PKG]
def texts(r): return [v for n in nodes(r) for k in ("text", "content-desc") for v in [(n.get(k) or "").strip()] if v]


n_shot = 0
def shot(name):
    global n_shot
    n_shot += 1; p = f"{SH}/{n_shot:03d}_" + re.sub(r"[^\w]+", "_", name)[:50]; sh(f"adb exec-out screencap -p > '{p}.png'")
    try:
        from PIL import Image
        im = Image.open(p + ".png").convert("RGB"); im.thumbnail((400, 900)); im.save(p + ".jpg", quality=60); os.remove(p + ".png")
    except Exception as e: print("shot", e)


def fg():
    m = re.search(r"(?:topResumedActivity|mResumedActivity)[^\n]*?\s([\w.]+)/([\w.$]+)", adb("shell dumpsys activity activities")); return m.group(1) if m else ""


ncr = 0
def crash(name):
    global ncr
    c = adb("logcat -d -b crash"); k = c.count("FATAL EXCEPTION") + c.count("Fatal signal")
    if k > ncr: say(name, "CRASH", c[-1700:].replace("\n", " ⏎ ")); ncr = k
    a = adb("logcat -d -b events -s am_anr:I am_anr:E")
    if PKG in a and "am_anr" in a: say(name, "ANR", a[-300:].replace("\n", " ")); adb("logcat -c -b events")


def rec(name):
    r = dump(); t = texts(r); shot(name); ST.write(f"## {name}\n" + " ¦ ".join(t[:80]) + "\n"); ST.flush(); crash(name)
    if fg() != PKG: say(name, "NOT_IN_APP", fg())
    if len(t) < 3: say(name, "EMPTY", t)
    return r


def tapt(*ts, exact=False, res=False, r=None):
    r = r if r is not None else dump()
    for t in ts:
        for n in (reversed(nodes(r)) if exact else nodes(r)):
            own = [(n.get("text") or "").strip(), (n.get("content-desc") or "").strip()]
            if (res and (n.get("resource-id") or "").split("/")[-1] == t) or (not res and any((o == t) if exact else (t in o) for o in own if o)):
                x1, y1, x2, y2 = b(n); adb(f"shell input tap {(x1+x2)//2} {(y1+y2)//2}"); return True
    return False


def swipe(): adb(f"shell input swipe {W//2} {int(H*.7)} {W//2} {int(H*.3)} 350"); time.sleep(1.2)


def install(w, upgrade=False):
    t = time.time(); o = sh(f"java -jar bt.jar install-apks --apks={w}.apks 2>&1", 400)
    v = re.search(r"versionCode=(\d+)[\s\S]*?versionName=(\S+)", adb(f"shell dumpsys package {PKG}"))
    say("install:" + w, "INSTALL", f"{time.time()-t:.0f}s v={v and v.groups()} {o.strip()[-300:]}")
    for p in ("RECORD_AUDIO", "POST_NOTIFICATIONS"): adb(f"shell pm grant {PKG} android.permission.{p}")
    return v and v.group(1)


def setup(size="720x1612", dens=320):
    global W, H
    W, H = map(int, size.split("x")); adb("root"); time.sleep(4); adb("wait-for-device")
    adb(f"shell wm size {size}"); adb(f"shell wm density {dens}"); adb("shell settings put global window_animation_scale 0")
    api = int(adb("shell getprop ro.build.version.sdk").strip() or 0)
    adb("shell \"setprop persist.sys.locale ar-EG; stop; sleep 3; start\"", 60); time.sleep(15)
    for _ in range(40):
        if "1" in adb("shell getprop sys.boot_completed") and "package:" in adb("shell pm path android"): break
        time.sleep(3)
    time.sleep(12); adb("root"); time.sleep(3); adb(f"shell wm size {size}"); adb(f"shell wm density {dens}"); adb("shell svc power stayon true"); adb("shell input keyevent 82")
    globals()["LOC"] = api >= 33; say("locale", "LOCALE", adb("shell getprop persist.sys.locale").strip())
    say("device", "DEVICE", f"api={api} " + adb("shell cat /proc/meminfo | head -1").strip() + " cores=" + adb("shell nproc").strip() + " lowram=" + adb("shell getprop ro.config.low_ram").strip())
LOC = False


def launch(extra="", wait=6, stop=True):
    if stop: adb(f"shell am force-stop {PKG}")
    if LOC: adb(f"shell cmd locale set-app-locales {PKG} --locales ar")
    o = adb(f"shell am start -W -n {ACT} {extra}", 90); time.sleep(wait); m = re.search(r"TotalTime: (\d+)", o); return int(m[1]) if m else None


def pref(name, key, val):
    """يكتب قيمةً نصّيةً في ملفّ تفضيلات والتطبيقُ متوقّف (root) مع بقاء المالك والسياق."""
    f = f"{DATA}/shared_prefs/{name}.xml"; x = adb(f"shell cat {f}")
    x = re.sub(r'\s*<string name="' + key + r'">[^<]*</string>', "", x); x = x.replace("</map>", f'    <string name="{key}">{val}</string>\n</map>')
    if "<map" not in x: return False
    open("/tmp/p.xml", "w").write(x); adb("push /tmp/p.xml /data/local/tmp/p.xml"); adb(f"shell \"cat /data/local/tmp/p.xml > {f}\""); return val in adb(f"shell cat {f}")


def riwaya(r): adb(f"shell am force-stop {PKG}"); ok = pref("rafiq_prefs", "quran_riwaya", r); say("riwaya:" + r, "SET", ok)


def snap():
    p = {}
    for f in adb(f"shell ls {DATA}/shared_prefs").split():
        try: p[f] = {e.get("name"): (e.get("value") if e.get("value") is not None else (e.text or "") + "|".join(sorted((c.text or "") for c in e))) for e in ET.fromstring(adb(f"shell cat {DATA}/shared_prefs/{f}"))}
        except ET.ParseError: p[f] = {"!": "parse"}
    fl = {}
    for l in adb(f"shell \"find {DATA}/files {DATA}/databases -type f -size -3000k 2>/dev/null | xargs md5sum\"", 120).splitlines():
        m = re.match(r"(\w{32})\s+(\S+)", l)
        if m: fl[m[2].replace(DATA + "/", "")] = m[1]
    return p, fl


def tabs(tag):
    for t in ("سمّع", "حفظي", "يومي", "المصحف"):
        if not tapt(t, exact=True): say(tag + ":" + t, "TAB_NOT_FOUND")
        time.sleep(4); rec(f"{tag}:{t}")


EXTRAS = {"حفظي": "--ez openHifz true", "الورد": "--ez openWird true", "المواقيت": "--ez openPrayer true", "سمّع": "--ez openTasmi true", "التجويد": "--ez openTajweed true", "المقارنة": "--ez openCompare true", "خريطة": "--ez openErrorMap true", "حول": "--ez openAbout true"}


def use(tag):
    """استعمالٌ حقيقيّ يترك بيانات: صفحاتٌ وعلامةٌ وأذكارٌ وخطّةُ حفظ."""
    launch(wait=8); rec(tag + ":mushaf")
    for _ in range(4): adb(f"shell input swipe {int(W*.2)} {H//2} {int(W*.8)} {H//2} 200"); time.sleep(1)
    adb(f"shell input swipe {W//2} {H//2} {W//2} {H//2} 900"); time.sleep(2.5); r = rec(tag + ":sheet")
    if tapt("علامة", "احفظ الموضع", r=r): time.sleep(1.5); rec(tag + ":bookmark")
    launch(EXTRAS["حفظي"], 6); r = rec(tag + ":hifz")
    for s in ("ابدأ", "ابدأ الحفظ", "أنشئ", "التالي", "التالي", "ابدأ", "تم"):
        if tapt(s): time.sleep(2.5); rec(f"{tag}:hifz>{s}")
    launch("", 5); tapt("يومي", exact=True); time.sleep(3); tapt("الأذكار"); time.sleep(3); rec(tag + ":adhkar")
    for _ in range(3): adb(f"shell input tap {W//2} {H//2}"); time.sleep(.6)
    rec(tag + ":adhkar2"); adb("shell input keyevent 3"); time.sleep(3)


def j_upgrade():
    setup(); install("old"); launch(wait=20); rec("old:first"); adb("shell input keyevent 3"); time.sleep(2)
    for rw in ("warsh", "douri"):
        riwaya(rw); use("old-" + rw)
    adb(f"shell am force-stop {PKG}"); time.sleep(1); p0, f0 = snap(); old_hifz = None
    launch(EXTRAS["حفظي"], 6); h0 = texts(dump()); launch("", 6); m0 = texts(dump()); adb(f"shell am force-stop {PKG}"); p0, f0 = snap()
    launch("", 4); say("process", "OLD_RUNNING", adb(f"shell pidof {PKG}").strip())   # التحديثُ والتطبيقُ مفتوح
    install("new", True); crash("new:installed"); t = launch(wait=8); say("first_open_after_update", "START_MS", t); rec("new:first"); time.sleep(6)
    m1 = texts(dump()); launch(EXTRAS["حفظي"], 7); h1 = texts(dump()); rec("new:hifz"); adb(f"shell am force-stop {PKG}"); p1, f1 = snap()
    lost = [(f, k, v) for f, d in p0.items() for k, v in d.items() if k not in p1.get(f, {})]; ch = [(f, k, v[:60], p1[f][k][:60]) for f, d in p0.items() for k, v in d.items() if k in p1.get(f, {}) and p1[f][k] != v]
    say("prefs", "LOST", json.dumps(lost, ensure_ascii=False)); say("prefs", "CHANGED", json.dumps(ch, ensure_ascii=False)); say("prefs", "NEW", json.dumps([(f, k) for f, d in p1.items() for k in d if k not in p0.get(f, {})], ensure_ascii=False))
    say("files", "LOST", [f for f in f0 if f not in f1]); say("files", "CHANGED", [f for f in f0 if f in f1 and f1[f] != f0[f]]); say("files", "KEPT", len([f for f in f0 if f1.get(f) == f0[f]]))
    say("hifz", "SAME_TEXTS", f"{len(set(h0) & set(h1))}/{len(set(h0))} before={h0[:14]} after={h1[:14]}"); say("mushaf", "SAME_TEXTS", f"{len(set(m0) & set(m1))}/{len(set(m0))} before={m0[:10]} after={m1[:10]}")
    launch(wait=6); tabs("new"); use("new")
    adb("shell svc wifi disable"); adb("shell svc data disable"); launch(wait=8); rec("new:offline")


def recite(tag, wait=70):
    adb("logcat -c"); launch(EXTRAS["سمّع"], 6); tapt("سمّع معي"); time.sleep(5); r = rec(tag + ":rwm")
    if not tapt("ابدأ", r=r): say(tag, "NO_START", texts(r)[:20])
    time.sleep(8); r = rec(tag + ":started"); tapt("تخطَّ", "ليس الآن", r=r); time.sleep(wait); rec(tag + ":running")
    say(tag, "MODELS", adb(f"shell \"find {DATA}/files/models -type f -size +100k -exec ls -l {{}} +\"").replace("\n", " ⏎ "))
    say(tag, "MEM", " | ".join(l.strip() for l in adb(f"shell dumpsys meminfo {PKG}").splitlines() if re.search(r"TOTAL|Native Heap|Graphics|Dalvik Heap", l))[:600])
    L = [l for l in adb("logcat -d *:I").splitlines() if re.search(r"NoSuchMethod|NoClassDef|ClassNotFound|UnsatisfiedLink|onnx|ORT|whisper|SplitInstall|VerifyError|hudhud|recite", l, re.I)]
    say(tag, "LOG", " ⏎ ".join(l[-170:] for l in L[-14:]))


def menu(tag):
    for w in ("الإعدادات", "المكتبة", "مصحفي+", "التخزين", "حول التطبيق", "الخصوصية"):
        launch(wait=5); tapt("القائمة"); time.sleep(2); r = dump()
        if tapt(w, r=r): time.sleep(5); rec(f"{tag}:{w}")
        else: say(f"{tag}:{w}", "NOT_FOUND", texts(r)[:30])


def j_fresh():
    setup(); install("new"); ts = [launch(wait=15)]; rec("first"); ts += [launch(wait=3) for _ in range(5)]; say("cold", "START_MS", ts); tabs("t")
    for n, e in EXTRAS.items(): launch(e, 6); rec("x:" + n); swipe(); rec(f"x:{n}_s")
    menu("m"); launch(wait=5); tapt("usearch_topbar", "بحث", res=False); time.sleep(2); rec("search"); recite("recite"); adb("shell input keyevent 4")
    say("bg", "SERVICES", " | ".join(re.findall(r"ServiceRecord\{\S+ \S+ (\S+)", adb(f"shell dumpsys activity services {PKG}"))))


def j_riw():
    setup(); install("new"); launch(wait=14); adb("shell input keyevent 3")
    for rw in RW:
        riwaya(rw); launch(wait=9); rec(rw + ":mushaf"); tapt("اقرأ المكتوب"); time.sleep(7); rec(rw + ":written")
        for n in ("حفظي", "سمّع", "المقارنة", "التجويد"): launch(EXTRAS[n], 6); rec(f"{rw}:{n}")
        launch(EXTRAS["سمّع"], 5); tapt("سمّع معي"); time.sleep(5); r = rec(rw + ":rwm"); tapt("اختر موضع البدء", r=r); time.sleep(4); r = rec(rw + ":pick")
        say(rw, "PICK", [t for t in texts(r) if "تعذّر" in t or "اعتمد" in t or "ترقيم" in t]); recite(rw + ":recite", 12)


def net(speed, delay): adb(f"emu network speed {speed}"); adb(f"emu network delay {delay}")


def j_slow():
    setup(); install("new"); net("edge", "edge"); t = launch(wait=10); say("edge", "START_MS", t); rec("edge:first"); time.sleep(20); rec("edge:first_30s"); tabs("edge")
    for n, e in EXTRAS.items(): launch(e, 6); rec("edge:" + n)
    recite("edge:recite", 30); net("gsm", "gprs"); launch(wait=8); rec("gsm:mushaf"); tabs("gsm"); net("full", "none")


def j_offline():
    """أوّلُ فتحٍ بلا شبكةٍ إطلاقاً: لا تهيئةَ من الخادم، والميزاتُ كلُّها ظاهرة."""
    setup(); adb("shell svc wifi disable"); adb("shell svc data disable"); time.sleep(3); install("new"); launch(wait=14); rec("off:first"); tabs("off")
    for n, e in EXTRAS.items(): launch(e, 6); rec("off:" + n)
    menu("off"); recite("off:recite", 40); adb("shell svc wifi enable"); adb("shell svc data enable"); time.sleep(15); launch(wait=15); rec("on:mushaf"); tabs("on")


def j_weak():
    setup("720x1280", 320); install("new"); ts = [launch(wait=20)]; rec("weak:first"); ts += [launch(wait=6) for _ in range(5)]; say("cold", "START_MS", ts); tabs("weak")
    for n, e in EXTRAS.items(): launch(e, 8); rec("weak:" + n)
    recite("weak:recite", 60); say("mem", "MEM", " | ".join(l.strip() for l in adb(f"shell dumpsys meminfo {PKG}").splitlines() if re.search(r"TOTAL|Native Heap|Dalvik Heap", l))[:400])
    install("old"); say("downgrade", "NOTE", "المتجر لا يُنزل رقماً أقلّ؛ الرفضُ متوقَّع")


def j_old24(): j_weak()
def j_new35(): j_fresh()


def j_trial():
    """نسخةُ التجربة على الهاتف: تُثبَّت بجانب المنشورة، والنماذجُ من الرابط المباشر."""
    setup(); PK = "com.mushafak.app"; sh("java -jar bt.jar install-apks --apks=old.apks", 400); say("install", "INSTALL", adb("install -r -g trial.apk", 300).strip()[-200:])
    say("both", "PACKAGES", adb("shell pm list packages mushafak").replace("\n", " ")); launch(wait=20); rec("first"); tabs("t"); recite("recite", 150); menu("m")


def j_why35():
    """هل يبدأ المُنصِتُ وحدَه على أندرويد 15؟ الشبكةُ والمساحةُ والذاكرةُ عند القرار."""
    setup(); install("new"); launch(wait=12); launch(EXTRAS["سمّع"], 6); tapt("سمّع معي"); time.sleep(4); rec("rwm")
    say("net", "NET", " | ".join(l.strip()[:600] for l in adb("shell dumpsys connectivity").splitlines() if "NetworkAgentInfo{" in l)[:1700]); say("df", "DF", adb("shell df -h /data").replace("\n", " ")); say("mem", "MEM", adb("shell cat /proc/meminfo").replace("\n", " ")[:200])
    for i in range(6): time.sleep(15); say(f"models{i}", "MODELS", adb(f"shell ls -lR {DATA}/files/models").replace("\n", " ⏎ "))
    rec("rwm2"); say("jobs", "JOBS", " | ".join(l.strip() for l in adb(f"shell dumpsys jobscheduler {PKG}").splitlines() if re.search("onstraint|Satisf|JOB #", l))[:1500])


def j_mic():
    """تلاوةٌ حيّةٌ عبر ميكروفون المحاكي على بناء المتجر: نماذجُ الهاتف، والوقوفُ عند الخطأ."""
    setup(); install("new"); launch(wait=15); adb("shell input keyevent 3"); info = json.load(open("wavs/info.json", encoding="utf-8")); recite("warm", 150)
    say("mic", "ITEMS", {k: v["rw"] for k, v in info.items()})
    pick = [k for k in info if "coach" not in k and "ikh" not in k and not k.startswith("n5") and not k.startswith("n10")]; last = None
    for k in pick:
        if time.time() - T0 > 4300: break
        z = info[k]
        if z["rw"] != last: riwaya(z["rw"]); last = z["rw"]
        adb("logcat -c"); launch(EXTRAS["سمّع"], 5); tapt("سمّع معي"); time.sleep(5); tapt("ابدأ"); time.sleep(9)
        pl = subprocess.Popen(f"paplay --device=mic wavs/{k}.wav", shell=True); end = time.time() + z["dur"] + 6; seen = ""
        while time.time() < end:
            t = texts(dump()); hit = [x for x in t if re.search(r"صحّح|راجع هذه|أعد|تخطّيت|انتبه|سورة أخرى", x)]
            if hit and str(hit) != seen: seen = str(hit); say(k, "ALERT", f"+{z['dur']-(end-6-time.time()):.0f}s {hit[:4]}"); shot(k)
        pl.wait(); rec(k + ":end"); tapt("أنهِ الجلسة"); time.sleep(5); rec(k + ":summary"); say(k, "MARKS", json.dumps(z.get("marks"), ensure_ascii=False)[:300])


def mic_ok(k):
    v = sh("pactl list short source-outputs"); print("source-outputs", k, v, flush=True)


def mic_rw():
    """قارئٌ يجرّب بصوته: يفتح «سمّع معي» ويقرأ عبر الميكروفون، وتُسجَّل كلُّ عبارةٍ تظهر على الشاشة بزمنها."""
    setup(); install("new"); rw = JOB.split("_")[1]; launch(wait=15); adb("shell input keyevent 3"); riwaya(rw); info = json.load(open("wavs/info.json", encoding="utf-8")); recite("warm", 100); tapt("أنهِ الجلسة"); time.sleep(4)
    say("host", "MIC_ON", sh("adb emu avd hostmicon") + " | " + sh("pactl list short source-outputs; pactl list short sources"))
    if JOB.startswith("mic2"):   # ضوضاءُ غرفةٍ خافتةٌ دائمة كميكروفون الهاتف الحقيقيّ (‏لا صفرَ رقميّ)
        import numpy as np, wave
        w = wave.open("noise.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((np.random.default_rng(3).normal(0, 0.0012, 16000 * 60) * 32767).astype("<i2").tobytes()); w.close()
        subprocess.Popen("while true; do paplay --device=mic noise.wav; done", shell=True)
    TL = open(OUT + "/timeline.jsonl", "w", encoding="utf-8")
    for k, z in info.items():
        if time.time() - T0 > 4300: say(k, "SKIPPED_TIME"); continue
        launch(EXTRAS["سمّع"], 5); tapt("سمّع معي"); time.sleep(4); r = dump(); base = set(texts(r))
        ok = tapt("ابدأ القراءة", r=r); time.sleep(7); tapt("تخطَّ", "ليس الآن"); base |= set(texts(dump())); mic_ok(k); pl = subprocess.Popen(f"paplay --device=mic wavs/{k}.wav", shell=True); t0 = time.time(); seen = set(base); ns = 0
        while time.time() - t0 < z["dur"] + 7:
            t = texts(dump()); new = [x for x in t if x not in seen]; seen |= set(new)
            if new: TL.write(json.dumps({"id": k, "t": round(time.time() - t0, 1), "new": new}, ensure_ascii=False) + "\n"); TL.flush()
            if any(re.search(r"صحّح|راجع|أعد |تخطّيت|تركت|انتبه|سورة أخرى|هنا", x) for x in new) and ns < 4: ns += 1; shot(f"{k}_{int(time.time()-t0)}")
        pl.wait(); e = texts(dump()); shot(k + "_end"); tapt("أنهِ الجلسة"); time.sleep(6); f = texts(dump()); shot(k + "_summary"); swipe(); f += [x for x in texts(dump()) if x not in f]; crash(k)
        TL.write(json.dumps({"id": k, "kind": z.get("kind"), "started": ok, "end": e, "summary": f, "z": {a: b for a, b in z.items()}}, ensure_ascii=False) + "\n"); TL.flush(); say(k, "DONE", f"started={ok} summary={f[:12]}")


try: (mic_rw if re.match(r"mic\d?_", JOB) else globals()["j_" + JOB])()
except Exception:
    import traceback; say("runner", "EXC", traceback.format_exc()[-1500:].replace("\n", " ⏎ "))
finally:
    open(OUT + "/logcat.txt", "w").write("\n".join(l for l in adb("logcat -d *:W").splitlines() if re.search(r"rafiq|mushafak|FATAL|AndroidRuntime|onnx", l, re.I))[-80000:]); open(OUT + "/crash.txt", "w").write(adb("logcat -d -b crash")[-40000:])
    say("end", "TIME", f"{time.time()-T0:.0f}s shots={n_shot}"); F.close(); ST.close()
