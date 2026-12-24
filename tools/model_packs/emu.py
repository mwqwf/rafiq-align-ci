#!/usr/bin/env python3
"""نماذجُ «مصحفي» من Play على المحاكي (bundletool --local-testing): التسليمُ بلا شبكة · البدءُ وحدَه على الواي-فاي · السقوطُ إلى الرابط المباشر."""
import re, subprocess, sys, time
P = "com.mushafak.app"; BT, LOCAL, PLAIN, O = sys.argv[1:5]; A = P + "/com.ali.rafiq.MainActivity"; log = open(O, "w")


def sh(*a, t=120):
    try: return subprocess.run(["adb", *a], capture_output=True, text=True, timeout=t).stdout
    except subprocess.TimeoutExpired: return ""


def say(*x): print(*x, file=log, flush=True)
def net(on): [sh("shell", "svc", k, "enable" if on else "disable") for k in ("wifi", "data")]; time.sleep(10 if on else 4)
def files(): return sh("shell", "run-as", P, "ls", "-lR", "files/models")
def forget(): sh("shell", "run-as", P, "mv", "files/models", "files/old%d" % int(time.time()))
def logs(): return sh("logcat", "-d", "-v", "time", "-s", "RafiqPackProbe:I", "RafiqModelPack:I", "RafiqPrefetch:I", "munsit:W", "AndroidRuntime:E")
def ui(): sh("shell", "uiautomator", "dump", "/sdcard/u.xml"); return sh("shell", "cat", "/sdcard/u.xml")


def tap(x, *names):
    for n in names:
        m = re.search(r'(?:text|content-desc)="' + re.escape(n) + r'"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
        if m: a, b, c, d = map(int, m.groups()); sh("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); return True


def install(apks):
    sh("uninstall", P)
    r = subprocess.run(["java", "-jar", BT, "install-apks", "--apks=" + apks], capture_output=True, text=True); say("install", r.returncode, r.stderr[-300:])
    for p in ("RECORD_AUDIO", "POST_NOTIFICATIONS"): sh("shell", "pm", "grant", P, "android.permission." + p)
    say(sh("shell", "pm", "path", P)); sh("shell", "am", "start", "-n", A); time.sleep(20)


def probe(which, wait=240):
    sh("shell", "am", "force-stop", P); sh("logcat", "-c"); sh("shell", "am", "start", "-n", A, "--es", "packProbe", which); t = time.time()
    while time.time() - t < wait and not re.search(which + " (OK|FAIL)", logs()): time.sleep(3)
    say(f"--- {which} {time.time() - t:.0f}s\n" + logs())


say("## أ) من Play بلا شبكة"); install(LOCAL); net(False)
for w in ("tiny", "base", "munsit", "hudhud"): probe(w)
say(files())
say("## ب) «سمّع معي» على الواي-فاي: يبدأ وحدَه بلا نقرة"); net(True); sh("shell", "am", "force-stop", P); forget(); sh("logcat", "-c")
sh("shell", "am", "start", "-n", A, "--es", "setRiwaya", "warsh", "--ez", "munsitLocal", "true", "--ez", "openReciteWithMe", "true"); t = time.time(); seen = []
while time.time() - t < 150:
    x = ui(); tap(x, "تخطَّ", "Skip", "Wait")
    c = " | ".join(m for m in re.findall(r'text="([^"]*)"', x) if "نصِت" in m)
    if c and c not in seen: seen.append(c); say(f"{time.time() - t:.0f}s {c}")
    if "model.int8.onnx\n" in files(): break
time.sleep(3); say(f"{time.time() - t:.0f}s\n" + files() + logs() + ui()[:200])
def recite(wait, tag):
    sh("shell", "am", "force-stop", P); forget(); sh("logcat", "-c"); sh("shell", "am", "start", "-n", A, "--es", "setRiwaya", "warsh", "--ez", "munsitLocal", "true", "--ez", "openReciteWithMe", "true")
    t = time.time(); card = set()
    while time.time() - t < wait:
        x = ui(); tap(x, "تخطَّ", "Skip", "Wait"); card |= {m for m in re.findall(r'text="([^"]*)"', x) if "نصِت" in m or "Munsit" in m or "MB" in m}
    say(f"{tag}: card={sorted(card)}\n" + files() + logs())


say("## ب٢) بيانات الجوّال: لا يبدأ وحدَه والبطاقةُ ظاهرة"); sh("shell", "svc", "wifi", "disable"); time.sleep(8)
recite(45, "metered"); say("\n".join(l for l in sh("shell", "dumpsys", "jobscheduler").splitlines() if P in l and "JOB" in l)[:900])
say("## ب٣) رفضه المستخدم: لا يعود وحدَه على الواي-فاي"); net(True); sh("shell", "am", "force-stop", P)
f = "shared_prefs/rafiq_prefs.xml"
sh("shell", f"run-as {P} sed -i 's#</map>#<boolean name=\"munsit_declined\" value=\"true\" /></map>#' {f}"); say(sh("shell", "run-as", P, "grep", "munsit", f))
recite(45, "declined")
say("## ج) بلا متجر: الرابط المباشر"); install(PLAIN); probe("munsit"); probe("tiny"); say(files())
say("## د) بلا متجر ولا شبكة: إخفاقٌ مهذّب"); forget(); net(False); probe("munsit"); say(files()); net(True)
