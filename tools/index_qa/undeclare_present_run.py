#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""وصلُ `undeclare_present` بالدلو (2026-12-13): ينزّل الحيَّ المنشورَ بالبصمة المثبَّتة، ويُنتج المرشّحَ بالأداة نفسها
(لا منطقَ جديد)، ويرفعه إلى `timings-staging/<riwaya>/<reciter>.<sha8>.jz` فقط. لا يكتب في `timings/` ولا يرقّي.
بلا `--expect-sha` يكون عرضاً: يطبع بصمةَ الحيّ ولا يكتب شيئاً. بلا `--yes` لا يرفع."""
from __future__ import annotations
import argparse, gzip, hashlib, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from undeclare_present import undeclare  # noqa: E402

KEY_RE = re.compile(r"timings/([A-Za-z0-9_-]+)/([A-Za-z0-9_-]+)\.jz")


def build(raw, expect_sha, key, surahs):
    if hashlib.sha256(raw).hexdigest() != expect_sha:
        raise SystemExit("⛔ بصمةُ الحيّ لا تطابق --expect-sha")
    idx = json.loads(gzip.decompress(raw))
    out = undeclare(idx, expect_sha, key, surahs)
    blob = gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    return out, blob


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--key", required=True)
    ap.add_argument("--surah", required=True)
    ap.add_argument("--expect-sha")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    m = KEY_RE.fullmatch(a.key)
    if not m:
        raise SystemExit("⛔ مفتاحُ حيٍّ منشورٍ واحد مطلوب")
    surahs = [int(x) for x in a.surah.split(",")]
    from run import s3
    cl, bucket = s3()
    raw = cl.get_object(Bucket=bucket, Key=a.key)["Body"].read()
    live = hashlib.sha256(raw).hexdigest()
    print(f"LIVE key={a.key} sha256={live} bytes={len(raw)}")
    if not a.expect_sha:
        print("(عرضٌ فقط — مرّر --expect-sha)")
        return
    out, blob = build(raw, a.expect_sha, a.key, surahs)
    new = hashlib.sha256(blob).hexdigest()
    target = f"timings-staging/{m[1]}/{m[2]}.{new[:8]}.jz"
    print(f"CANDIDATE {target} sha256={new} op={out['transform'].get('op')!r}")
    if not a.yes:
        print("(عرضٌ فقط — أضف --yes للرفع)")
        return
    cl.put_object(Bucket=bucket, Key=target, Body=blob, ContentType="application/gzip",
                  Metadata={"source": "undeclare-present", "parent": a.expect_sha[:8], "sha256-8": new[:8]})
    back = cl.get_object(Bucket=bucket, Key=target)["Body"].read()
    if back != blob:
        raise SystemExit("⛔ القراءةُ الراجعة لا تطابق المرفوع")
    print(f"STAGED {target} sha256={new} productionChanged=False")


if __name__ == "__main__":
    main()
