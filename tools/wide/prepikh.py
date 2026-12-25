"""متعلّمون حقيقيّون (MuazAhmad7/Surah_Ikhlas-Labeled_Dataset · CC BY 4.0): الإخلاص، مَن أصاب ومَن ترك ضمّة «كفوا»."""
import subprocess, urllib.request as R, numpy as np
def ikh(n, t):
    v = R.urlopen(R.Request(f"https://huggingface.co/datasets/MuazAhmad7/Surah_Ikhlas-Labeled_Dataset/resolve/main/data/{n}{t}.wav", headers={"User-Agent": "curl/8"}), timeout=60).read()
    x = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], input=v, check=True, capture_output=True).stdout, np.int16).astype(np.float32) / 32768
    return x * (0.5 / max(1e-3, np.abs(x).max()))
def add(save, gap):
    for i, t in (("35", "TTTF"), ("179", "TTFF"), ("4", "TTTT"), ("21", "TTTT")):
        try: save(("learner-ok-" if t == "TTTT" else "learner-err-") + i, np.concatenate([q for v in range(4) for q in (ikh(f"ID{i}V{v+1}", t[v]), gap(.6))]), kind="learner", labels=t)
        except Exception as e: print("تخطّي", i, str(e)[:80])
