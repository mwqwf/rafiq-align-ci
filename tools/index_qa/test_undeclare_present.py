#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبارُ undeclare_present: يُزال إعلانُ السورة الحاضرة وحدَها ويُرفض كلُّ ما عداه.   python -m pytest tools/index_qa/test_undeclare_present.py"""
import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import undeclare_present as U                                    # noqa: E402
from declarations import declared_absent, prior_declarations     # noqa: E402
from drop_surah import SURAH_AYAHS                               # noqa: E402

KEY, SHA = "timings/qalun/akri_qalun.jz", "ab" * 32
CODE, USER = "TIMING_UNDER_REPAIR", "قيد الإصلاح"


def rec(op="drop_surah", code=CODE):
    return {"op": op, "reasonCode": code, "reasonUser": USER, "reason": "r"}


def make(present=(10,)):
    ents = [{"ayahId": f"{s}:{i}", "startMs": i * 10, "endMs": i * 10 + 9} for s in present
            for i in range(1, SURAH_AYAHS[s - 1] + 1)]
    tr = {"op": "drop_surah:10,26,37,56|declare_gap:4,24", "dropSurah": [10, 26, 37, 56], "fromKey": "k", "fromSha256": "cd" * 32,
          "reasonCode": CODE, "reasonUser": USER, "reason": "r",
          "declarations": {"10": rec(), "26": rec(code="SOURCE_TRUNCATED"), "37": rec(), "56": rec(), "4": rec("declare_gap"), "24": rec("declare_gap")},
          "timingRepair": {"10": {"w": 1}, "26": {"w": 2}, "37": {"w": 3}}, "truncatedTail": {"24": {"published": 30}}}
    return {"riwaya": "qalun", "reciterId": "akri_qalun", "ayahCounting": "KUFI", "entries": ents, "transform": tr}


class T(unittest.TestCase):
    def test_removes_only_named(self):
        idx = make()
        out = U.undeclare(idx, SHA, KEY, [10])
        t = out["transform"]
        self.assertEqual(t["dropSurah"], [26, 37, 56])
        self.assertEqual(t["op"], "drop_surah:26,37,56|declare_gap:4,24")
        self.assertNotIn("10", t["declarations"])
        self.assertEqual(sorted(t["timingRepair"]), ["26", "37"])
        self.assertIs(out["entries"], idx["entries"])
        self.assertEqual(declared_absent(out), [26, 37, 56])
        a = prior_declarations(idx); b = prior_declarations(out)
        self.assertEqual({k: v for k, v in a.items() if k != "10"}, b)
        self.assertEqual(t["truncatedTail"], idx["transform"]["truncatedTail"])
        with self.assertRaises(SystemExit):                     # الأصلُ كان يرفع، والمخرَج لا
            declared_absent(idx)

    def test_rejects_not_full(self):
        idx = make(); idx["entries"].pop()
        with self.assertRaises(SystemExit) as c:
            U.undeclare(idx, SHA, KEY, [10])
        self.assertIn("not_full", str(c.exception))

    def test_rejects_absent_surah(self):
        with self.assertRaises(SystemExit) as c:
            U.undeclare(make(present=()), SHA, KEY, [10])
        self.assertIn("not_full", str(c.exception))

    def test_rejects_non_drop_and_unknown(self):
        idx = make(present=(10, 4)); 
        with self.assertRaises(SystemExit):
            U.undeclare(idx, SHA, KEY, [24])
        with self.assertRaises(SystemExit):
            U.undeclare(make(), SHA, KEY, [99])

    def test_rejects_key_and_sha(self):
        with self.assertRaises(SystemExit):
            U.undeclare(make(), SHA, "timings-staging/qalun/akri_qalun.ab.jz", [10])
        with self.assertRaises(SystemExit):
            U.undeclare(make(), "short", KEY, [10])

    def test_no_mutation_of_input(self):
        idx = make(); snap = copy.deepcopy(idx)
        U.undeclare(idx, SHA, KEY, [10])
        self.assertEqual(idx, snap)

    def test_remaining_reasons_untouched(self):
        out = U.undeclare(make(), SHA, KEY, [10])
        d = out["transform"]["declarations"]
        self.assertEqual(d["26"]["reasonCode"], "SOURCE_TRUNCATED")
        self.assertEqual(out["transform"]["fromSha256"], "cd" * 32)


if __name__ == "__main__":
    unittest.main()
