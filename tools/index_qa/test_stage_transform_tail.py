#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""توريثُ إعلان الذيل المبتور في `stage_transform` (‏akri_qalun.6c348488 · 2026-12-13).

    python -m unittest tools/index_qa/test_stage_transform_tail.py
"""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "alignment_v3"))

import promote                                                   # noqa: E402
import stage_transform                                           # noqa: E402

S, N = 24, 30                      # النور: 64 آية، المنشور 1..30
C = promote._AYAH_COUNTS[S - 1]
DECL = {"op": "declare_gap", "reasonCode": "SOURCE_TRUNCATED",
        "reasonUser": "تسجيلُ هذه السورة ينقصه آخرُها."}


def _parent():
    ents = [{"ayahId": f"{S}:{a}", "startMs": a * 1000, "endMs": a * 1000 + 900}
            for a in range(1, N + 1)]
    ents += [{"ayahId": f"106:{a}", "startMs": a, "endMs": a + 1} for a in range(1, 5)]
    tail = [f"{S}:{a}" for a in range(N + 1, C + 1)]
    return {"riwaya": "qalun", "reciterId": "x", "entries": ents,
            "missing": {"ids": tail, "byReason": {"source_truncated": len(tail)}},
            "transform": {"op": "drop_surah:10|declare_gap:24",
                          "truncatedTail": {str(S): {"published": N, "absentFrom": N + 1, "absentTo": C,
                                                     "reason": "source_truncated"}},
                          "declarations": {str(S): dict(DECL)}}}


def _out(parent):
    out = copy.deepcopy(parent)
    out["transform"] = {"op": "realign_surah:106,107,108|declare_gap:4",
                        "truncatedTail": copy.deepcopy(parent["transform"]["truncatedTail"])}
    return out


class Tail(unittest.TestCase):
    def test_parent_passes(self):
        self.assertTrue(promote.declared_truncated_tail(_parent(), S)[0])

    def test_lost_declare_gap_restored(self):
        p = _parent()
        out = _out(p)
        self.assertFalse(promote.declared_truncated_tail(out, S)[0])
        self.assertEqual(stage_transform.inherit_truncated_tail(p, out, [106, 107, 108]), [S])
        ok, why = promote.declared_truncated_tail(out, S)
        self.assertTrue(ok, why)
        self.assertEqual(out["transform"]["op"], "realign_surah:106,107,108|declare_gap:4,24")
        self.assertEqual(out["transform"]["declarations"][str(S)], DECL)

    def test_realigned_surah_not_inherited(self):
        p = _parent()
        out = _out(p)
        self.assertEqual(stage_transform.inherit_truncated_tail(p, out, [S]), [])
        self.assertNotIn("24", out["transform"]["op"].split("declare_gap:")[-1].split(","))

    def test_undeclared_parent_not_carried(self):
        p = _parent()
        p["transform"]["op"] = "drop_surah:10"           # الأصل لا يعلنه للمستخدم
        out = _out(p)
        self.assertEqual(stage_transform.inherit_truncated_tail(p, out, []), [])
        self.assertFalse(promote.declared_truncated_tail(out, S)[0])

    def test_output_with_extra_tail_entry_rejected(self):
        p = _parent()
        out = _out(p)
        out["entries"].append({"ayahId": f"{S}:{N + 1}", "startMs": 1, "endMs": 2})
        with self.assertRaises(SystemExit):
            stage_transform.inherit_truncated_tail(p, out, [106])

    def test_idempotent(self):
        p = _parent()
        out = _out(p)
        stage_transform.inherit_truncated_tail(p, out, [])
        op = out["transform"]["op"]
        self.assertEqual(stage_transform.inherit_truncated_tail(p, out, []), [])
        self.assertEqual(out["transform"]["op"], op)


if __name__ == "__main__":
    unittest.main()
