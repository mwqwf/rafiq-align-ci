#!/usr/bin/env python3
"""قراءةٌ فقط: مطلعُ سورةٍ في فهرسٍ منشور وخريطة سماعه وشواهد Whisper — لدراسة مطلع الحروف قبل أيّ تثبيت.
python tools/index_qa/peek_opener.py --key timings/qalun/akri_qalun.jz --surah 31 --runs 49333148542 [--ayahs 1,2,3]
لا يكتب شيئاً ولا يرفع شيئاً."""
import argparse, gzip, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import heard_gate  # noqa: E402
import pin_heard as PH  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("--surah", type=int, required=True)
    ap.add_argument("--runs", default="")
    ap.add_argument("--ayahs", default="1,2,3")
    ap.add_argument("--until-ms", type=int, default=40000)
    a = ap.parse_args()
    import promote
    cl, bucket = promote.s3()
    body = cl.get_object(Bucket=bucket, Key=a.key)["Body"].read()
    idx = json.loads(gzip.decompress(body).decode("utf-8"))
    ays = {int(x) for x in a.ayahs.split(",") if x}
    print("riwaya", idx.get("riwaya"), "sha", __import__("hashlib").sha256(body).hexdigest()[:12])
    for e in idx["entries"]:
        s, ay = PH._key(e["ayahId"])
        if s == a.surah and ay in ays:
            print("entry", ay, e.get("startMs"), e.get("endMs"), e.get("fileRef"))
    rep = json.loads(cl.get_object(Bucket=bucket, Key=heard_gate.state_key(a.key))["Body"].read())
    hm = PH.map_from_state_report(rep, a.surah)
    print("map", hm.get("fileRef"), str(hm.get("sha256"))[:12], "run", rep.get("run"))
    for ay in sorted(ays):
        print("anchor", ay, (hm.get("anchors") or {}).get(str(ay)))
    print("ref2", heard_gate.disputed_ref_words(idx.get("riwaya") or "hafs", a.surah, 2))
    print("letters_opener_surahs", a.surah in PH.letters_opener_surahs(idx.get("riwaya") or "hafs"))
    for r in [x for x in a.runs.split(",") if x]:
        w = PH.load_witness(r, a.surah)
        print("witness", r, w.get("model"), w.get("computeType"), w.get("fileRef"), str(w.get("sha256"))[:12])
        for k, rec in sorted((w.get("ayahs") or {}).items(), key=lambda kv: int(kv[0])):
            words = [(x["w"], x["s"], x.get("e"), round(float(x["p"]), 2)) for x in rec.get("words") or []
                     if int(x["s"]) <= a.until_ms]
            if words:
                print(" win", k, rec.get("windowMs"), words[:40])


if __name__ == "__main__":
    main()
