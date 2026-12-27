#!/usr/bin/env python3
"""«سمّع معي» حيّاً على المحاكي بصوتٍ محقون، بلا سحابة: يحفظ سطورَ السجلّ لكلّ جلسة."""
import json, os, re, subprocess, sys, time
P, D, O = "com.mushafak.app", sys.argv[1], sys.argv[2]; os.makedirs(O, exist_ok=True)


def sh(*a, t=90):
    try: return subprocess.run(["adb", *a], capture_output=True, text=True, timeout=t).stdout
    except subprocess.TimeoutExpired: return ""


def put(src, dst):
    sh("push", src, "/data/local/tmp/x", t=240); sh("shell", "run-as", P, "mkdir", "-p", dst.rsplit("/", 1)[0]); sh("shell", "run-as", P, "cp", "/data/local/tmp/x", dst, t=120)


def ui():
    sh("shell", "uiautomator", "dump", "/sdcard/u.xml"); return sh("shell", "cat", "/sdcard/u.xml")


def tap(x, *names):
    for n in names:
        m = re.search(r'text="' + re.escape(n) + r'"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x) or re.search(r'content-desc="' + re.escape(n) + r'"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
        if m: a, b, c, d = map(int, m.groups()); sh("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2)); return True
    return False


sh("shell", "am", "start", "-n", P + "/com.ali.rafiq.MainActivity"); time.sleep(20)
put("m.onnx", "files/models/munsit-1.0/model.int8.onnx"); put("tokens.txt", "files/models/munsit-1.0/tokens.txt"); put("letters.onnx", "files/models/letters-2/tajweed-v2-int8.onnx"); put("tiny.bin", "files/models/whisper-tiny-ar-quran-q8_0.bin")
open(O + "/_env.txt", "w").write(sh("shell", "run-as", P, "ls", "-lR", "files/models") + sh("shell", "pm", "path", P))
for iid, z in json.load(open(D + "/info.json", encoding="utf-8")).items():
    sh("shell", "am", "force-stop", P); put(f"{D}/{iid}.wav", "files/tasmi_inject.wav"); sh("logcat", "-c")
    sh("shell", f"""run-as {P} sed -i -e '/recite_eye/d' -e 's#</map>#<string name="recite_eye">{z.get('eye', 'VISIBLE')}</string></map>#' shared_prefs/rafiq_prefs.xml""")
    sh("shell", "am", "start", "-n", P + "/com.ali.rafiq.MainActivity", "--es", "setRiwaya", z["rw"], "--es", "tasmiCloud", "off", "--ez", "munsitLocal", "true", "--ez", "openTasmi", "true", "--ez", "adsProbe", "true", "--ez", "autoRecite", "true")
    t0 = time.time(); L = lambda: sh("logcat", "-d", "-v", "time", "-s", "recite:D", "RafiqFrontEnd:I", "AndroidRuntime:E")
    while time.time() - t0 < 200 and "audio inject" not in L():
        time.sleep(4); x = ui(); tap(x, "Start reciting", "ابدأ التلاوة", "Recite with me", "سمّع معي", "تخطَّ", "Skip", "Wait"); open(f"{O}/{iid}.start.txt","w").write(" | ".join(re.findall(r'(?:text|content-desc)="([^"]+)"', x)))
    ok = "audio inject" in L(); n = 0; end = time.time() + z["dur"] + 12
    while ok and time.time() < end:   # لقطةٌ لأوّل بطاقتين، ولكلّ درجةٍ من الفتح
        time.sleep(2); l = L(); g = l.count("coach step=") + l.count("notes=[Note") + l.count("Stop(")
        if g > n and (n < 2 or "eye" in z): n = g; time.sleep(1); open(f"{O}/{iid}.{int(time.time() - t0)}.png", "wb").write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout)
    png = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout
    open(f"{O}/{iid}.png", "wb").write(png); tap(ui(), "أنهِ الجلسة", "End session"); time.sleep(12)
    A = lambda n: open(f"{O}/{iid}.{n}.png", "wb").write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout)
    A("done"); sh("shell", "input", "keyevent", "4"); time.sleep(4); A("back1"); sh("shell", "input", "keyevent", "4"); time.sleep(2); A("back2"); time.sleep(5); A("exit5"); time.sleep(5); A("exit10")
    open(f"{O}/{iid}.ads.txt", "w").write(sh("logcat", "-d", "-s", "MushafakAds:*") + sh("shell", "dumpsys", "activity", "activities")[:3000])
    open(f"{O}/{iid}.log", "w").write(L()); print(iid, "بدأ" if ok else "لم يبدأ", flush=True)
