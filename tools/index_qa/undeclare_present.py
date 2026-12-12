#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""إزالةُ إعلانِ إسقاطٍ **كاذبٍ** عن سورةٍ صارت حاضرةً بكلّ مداخلها (‏akri_qalun · س10 · 2026-12-12).

يُنتج مرشّحاً مرحلياً مداخلُه الأصلُ حرفاً، ويُزال فيه إعلانُ السور المسمّاة وحدَها (‏`dropSurah` · مقطعُ `drop_surah:` في `op` ·
`declarations` · `priorOp` · `timingRepair[س]`). يُشدّد ولا يُرخي: لا يمسّ مدخلاً، ولا يُعلن جديداً، ولا يغيّر إعلانَ سورةٍ باقية.

    python tools/index_qa/undeclare_present.py --src live.jz --sha <64hex> --surah 10 --out timings-staging/qalun/akri_qalun.<sha8>.jz

ويلي ذلك المسارُ المعتاد (‏`--struct-only` ثمّ الملوحُ ثمّ الترقية) — هذه الأداةُ لا ترقّي ولا ترفع.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from declarations import declared_absent, merged_op, op_surahs, prior_declarations   # noqa: E402
from drop_surah import SURAH_AYAHS_OF                                                 # noqa: E402
from rename_reciter import entries_sha                                                # noqa: E402


def _reject(tag, msg):
    raise SystemExit(f"⛔ [undeclare:{tag}] {msg}")


def _full(idx, s):
    n = SURAH_AYAHS_OF(idx)[s - 1]
    have = sorted(int(e["ayahId"].split(":")[1]) for e in idx.get("entries") or []
                  if e["ayahId"].startswith(f"{s}:"))
    return have == list(range(1, n + 1))


def _strip_op(op, gone):
    """يحذف أرقام `gone` من مقاطع `drop_surah:` وحدَها؛ وكلُّ مقطعٍ آخر حرفاً."""
    segs = []
    for seg in str(op).split("|"):
        if seg.strip().startswith("drop_surah:"):
            nums = re.findall(r"\d+", seg.split(":", 1)[1])
            keep = [n for n in nums if int(n) not in gone]
            if not keep:
                continue
            seg = "drop_surah:" + ",".join(keep)
        segs.append(seg)
    return "|".join(segs)


def undeclare(idx, live_sha, key, surahs):
    if not re.fullmatch(r"[0-9a-f]{64}", str(live_sha or "")):
        _reject("sha", "بصمةٌ كاملةٌ 64 خانة إلزاميّة")
    want = f"timings/{idx.get('riwaya')}/{idx.get('reciterId')}.jz"
    if key != want:
        _reject("key_live", f"للحيّ المنشور وحده ({want}) لا {key}")
    tr = idx.get("transform")
    if not isinstance(tr, dict) or not tr:
        _reject("not_declared", "الأصلُ بلا transform")
    gone = set(surahs)
    if not gone or len(gone) != len(surahs) or any(not 1 <= s <= 114 for s in gone):
        _reject("surahs", f"قائمةُ السور غير سويّة: {surahs}")
    prior = prior_declarations(idx)
    for s in gone:
        rec = prior.get(str(s))
        if not rec or rec.get("op") != "drop_surah":
            _reject("not_drop", f"س{s} ليس لها سجلُّ drop_surah — لا يُزال غيرُه")
        if not _full(idx, s):
            _reject("not_full", f"س{s} ليس لها كلُّ مداخلها 1..{SURAH_AYAHS_OF(idx)[s - 1]} — لا يُزال إعلانُها")
    left = {k: dict(v) for k, v in prior.items() if int(k) not in gone}

    out = dict(idx)                                         # المداخلُ نفسُ الكائن: لا نسخةَ تُمسّ
    t = copy.deepcopy(tr)
    if t.get("dropSurah") is not None:
        rest = [x for x in t["dropSurah"] if int(x) not in gone]
        if rest:
            t["dropSurah"] = rest
        else:
            t.pop("dropSurah")
    if isinstance(t.get("declarations"), dict):
        t["declarations"] = {k: v for k, v in t["declarations"].items() if int(k) not in gone}
    for f in ("op", "priorOp"):
        if isinstance(t.get(f), str):
            t[f] = _strip_op(t[f], gone)
    if isinstance(t.get("timingRepair"), dict):
        kept = {k: v for k, v in t["timingRepair"].items() if not (str(k).isdigit() and int(k) in gone)}
        if kept:
            t["timingRepair"] = kept
        else:
            t.pop("timingRepair")
    t["stagedFromKey"], t["stagedFromSha256"] = key, live_sha
    t["undeclaredPresent"] = {"surahs": sorted(gone), "replacedOp": tr.get("op"),
                              "by": "undeclare_present", "at": int(time.time() * 1000)}
    out["transform"] = t

    # ⛔ تحقّقٌ بعديّ على المخرَج: لا يُكتب ما يخالف الوعد.
    if out["entries"] is not idx["entries"] or entries_sha(out["entries"]) != entries_sha(idx["entries"]):
        _reject("post", "المداخلُ تبدّلت")
    if {k: v for k, v in out.items() if k != "transform"} != {k: v for k, v in idx.items() if k != "transform"}:
        _reject("post", "حقلٌ خارج transform تبدّل")
    if prior_declarations(out) != left:
        _reject("post", "إعلاناتُ السور الباقية تبدّلت (‏رمزٌ أو نصٌّ أو إضافةٌ أو حذف)")
    for k in ("reasonCode", "reasonUser", "reason", "fromKey", "fromSha256", "truncatedTail", "truncatedGaps"):
        if t.get(k) != tr.get(k):
            _reject("post", f"{k} تبدّل")
    for s in gone:
        if str(s) in (t.get("declarations") or {}) or s in {int(x) for x in t.get("dropSurah") or []} \
                or s in op_surahs(t.get("op"), "drop_surah") or s in op_surahs(t.get("priorOp"), "drop_surah"):
            _reject("post", f"س{s} بقي لها أثرُ إعلانٍ")
    if str(t.get("op") or "") and t.get("declarations") and isinstance(tr.get("op"), str) \
            and tr["op"] == merged_op(prior) and t["op"] != merged_op(left):
        _reject("post", "op لا يطابق السجلّات الباقية")
    if declared_absent(out) != sorted(int(k) for k, v in left.items() if v.get("op") == "drop_surah") \
            and (tr.get("dropSurah") is not None):
        _reject("post", "السورُ المعلَنة بعد الإزالة ليست الباقيةَ وحدَها")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True, help="ملفُّ الحيّ المنشور (‏.jz) محلّياً")
    ap.add_argument("--sha", required=True, help="بصمةُ بايتات الملف الكاملةُ المتوقَّعة")
    ap.add_argument("--surah", required=True, help="السورُ المراد إزالةُ إعلانها، مفصولةً بفاصلة")
    ap.add_argument("--out", required=True, help="مسارٌ تحت timings-staging/ فقط")
    a = ap.parse_args()
    raw = Path(a.src).read_bytes()
    if hashlib.sha256(raw).hexdigest() != a.sha:
        _reject("sha", "بصمةُ الملف لا تطابق --sha")
    if "timings-staging/" not in a.out.replace("\\", "/"):
        _reject("out", "الكتابةُ للمرحلة فقط (timings-staging/)")
    idx = json.loads(gzip.decompress(raw))
    key = f"timings/{idx.get('riwaya')}/{idx.get('reciterId')}.jz"
    out = undeclare(idx, a.sha, key, [int(x) for x in a.surah.split(",")])
    blob = gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_bytes(blob)
    print(f"✓ {a.out} sha256={hashlib.sha256(blob).hexdigest()} op={out['transform'].get('op')!r}")


if __name__ == "__main__":
    main()
