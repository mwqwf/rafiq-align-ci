#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""توسيعُ إعلان حجبٍ وسطيٍّ قائمٍ بالسبب نفسه (‏`drop_ayahs --extend-declared` · تدقيق 2026-12-01 · a_binaoun 3:158).

الحارسُ الصريح «ابدأ من فهرسها قبل الإعلان» غايتُه ألّا يمحو إعلانٌ جديدٌ سجلَّ إعلانٍ قائمٍ بصمت. والتوسيعُ
يحفظ السجلَّ القديم **حرفاً** (‏آياتُه ودليلُ كلّ آيةٍ ورمزُه ونصُّه للمستخدم) ويضيف إليه آياتٍ جديدةً بدليلها،
وبلا الوسيط يبقى الردُّ كما كان حرفاً.

    python -m unittest tools/index_qa/test_drop_ayahs_extend_declared.py
"""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "alignment_v3"))

import drop_ayahs                                                # noqa: E402
import promote                                                   # noqa: E402
from test_drop_ayahs import S, N, _idx, _ev                      # noqa: E402

RU = "تسجيلُ هذه السورة ينقصه بعضُ آياتها."
ARGS = dict(reason="قياس CTC", reason_user=RU, reason_code="SOURCE_TRUNCATED",
            from_sha="a" * 64, from_key="timings/hafs/x.jz")
TUR_RU = "توقيت هذه الآية لهذا القارئ قيد الإصلاح"


def _heard(absent):
    return {f"{S}:{a}": {"method": "whisper", "detail": f"شاهد على مدخل {a}",
                         "heard": {"witness": "whisper_witness.yml medium", "runId": 100 + a, "text": "نصٌّ مسموع"}}
            for a in absent}


def _base(absent=(15, 17), tur=False):
    if tur:
        return drop_ayahs.drop_ayahs(_idx(), {S: list(absent)}, _heard(absent),
                                     **{**ARGS, "reason_code": "TIMING_UNDER_REPAIR", "reason_user": TUR_RU})
    return drop_ayahs.drop_ayahs(_idx(), {S: list(absent)}, _ev(absent), **ARGS)


def _ext(base, new, ev=None, **kw):
    args = {**ARGS, **kw}
    return drop_ayahs.drop_ayahs(base, {S: list(new)}, ev if ev is not None else _ev(new),
                                 extend_declared=True, **args)


class Extend(unittest.TestCase):
    def test_extend_keeps_old_record_verbatim(self):
        base = _base()
        old = copy.deepcopy(base["transform"]["truncatedGaps"][str(S)])
        out = _ext(base, (30,))
        rec = out["transform"]["truncatedGaps"][str(S)]
        self.assertEqual(rec["absent"], [15, 17, 30])
        self.assertEqual(rec["reason"], old["reason"])
        for k, v in old["evidence"].items():
            self.assertEqual(rec["evidence"][k], v)          # السجلُّ القديمُ حرفاً
        self.assertIn(f"{S}:30", rec["evidence"])
        ok, why = promote.declared_truncated_gaps(out, S)
        self.assertTrue(ok, why)
        src = {e["ayahId"]: e for e in base["entries"]}
        self.assertEqual(len(out["entries"]), len(base["entries"]) - 1)
        for e in out["entries"]:
            self.assertEqual(e, src[e["ayahId"]])            # لا يُمسّ مدخلٌ باقٍ
        self.assertEqual(out["missing"]["byReason"]["source_truncated"], 3)
        self.assertEqual(len(out["entries"]) + out["missing"]["count"], 6236)

    def test_tur_extend_requires_heard(self):
        base = _base(tur=True)
        out = _ext(base, (30,), ev=_heard((30,)), reason_code="TIMING_UNDER_REPAIR", reason_user=TUR_RU)
        self.assertEqual(out["transform"]["truncatedGaps"][str(S)]["absent"], [15, 17, 30])
        self.assertTrue(promote.declared_truncated_gaps(out, S)[0])
        with self.assertRaises(SystemExit):
            _ext(base, (31,), ev=_ev((31,)), reason_code="TIMING_UNDER_REPAIR", reason_user=TUR_RU)

    def test_declarations_carried_verbatim(self):
        base = _base()
        decl = {str(S): {"op": "declare_gap", "reasonCode": "SOURCE_TRUNCATED", "reasonUser": RU, "reason": "قديم"}}
        base["transform"]["declarations"] = copy.deepcopy(decl)
        out = _ext(base, (30,))
        self.assertEqual(out["transform"]["declarations"], decl)


class GuardKept(unittest.TestCase):
    def test_without_flag_still_refused(self):
        base = _base()
        with self.assertRaises(SystemExit):
            drop_ayahs.drop_ayahs(base, {S: [30]}, _ev((30,)), **ARGS)

    def test_other_reason_code_refused(self):
        with self.assertRaises(SystemExit):
            _ext(_base(), (30,), ev=_heard((30,)), reason_code="TIMING_UNDER_REPAIR", reason_user=RU)

    def test_other_reason_user_refused(self):
        with self.assertRaises(SystemExit):
            _ext(_base(), (30,), reason_user="نصٌّ آخر للمستخدم")

    def test_redeclare_old_ayah_refused(self):
        with self.assertRaises(SystemExit):
            _ext(_base(), (15, 30))

    def test_union_over_quarter_refused(self):
        base = _base(absent=tuple(range(2, 13)))          # 11 = ربع 46
        with self.assertRaises(SystemExit):
            _ext(base, (30,))

    def test_union_last_ayah_refused(self):
        with self.assertRaises(SystemExit):
            _ext(_base(), (N,))

    def test_flag_without_old_record_refused(self):
        with self.assertRaises(SystemExit):
            _ext(_idx(), (30,))

    def test_inconsistent_parent_refused(self):
        base = _base()
        e = dict(base["entries"][0]); e["ayahId"] = f"{S}:15"; e["startMs"], e["endMs"] = 15000, 15900
        base["entries"].append(e)                           # آيةٌ معلنةٌ غائبةً حاضرةٌ في الأصل
        with self.assertRaises(SystemExit):
            _ext(base, (30,))

    def test_tampered_old_record_refused(self):
        base = _base()
        del base["transform"]["truncatedGaps"][str(S)]["evidence"][f"{S}:15"]   # سجلٌّ قديمٌ لا يجتاز حارسه
        with self.assertRaises(SystemExit):
            _ext(base, (30,))


if __name__ == "__main__":
    unittest.main()
