#!/usr/bin/env python3
"""ادّعاءاتُ السماع (disputedAnchors/ownTextAnchors) تُورَّث لسورٍ لم يمسّها التحويل (‏تدقيق 2026-11-30 · shamrani eff0f78d:
drop_ayahs على س79 محا ادّعاءَ 2:156 المقبول فردّ السماعُ آيةً صحيحة). والبوّابةُ تعيد الحكمَ عليها كما هي."""
import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "alignment_v3"))

import drop_ayahs                                                # noqa: E402
import heard_gate                                                # noqa: E402
import promote                                                   # noqa: E402
import test_drop_ayahs as T                                      # noqa: E402

CLAIM2 = {"112": {"3": {"otherAyah": 2, "witnesses": {"1": {"w": "x"}, "2": {"w": "y"}}}}}
OWN = {"79": {"30": {"witnesses": {"1": {"w": "x"}, "2": {"w": "y"}}}}}


def _idx2():
    idx = T._idx()
    extra = [{"ayahId": f"112:{a}", "startMs": 900000 + a * 1000, "endMs": 900000 + a * 1000 + 900,
              "fileRef": "g", "confBand": "HIGH"} for a in range(1, 5)]
    idx["entries"] = idx["entries"] + extra
    idx["missing"]["ids"] = [i for i in idx["missing"]["ids"] if not i.startswith("112:")]
    idx["missing"]["count"] = len(idx["missing"]["ids"])
    idx["missing"]["byReason"] = {"unknown": idx["missing"]["count"]}
    idx["transform"] = {"op": "heard_pin:112", "disputedAnchors": copy.deepcopy(CLAIM2),
                        heard_gate.OWNTEXT_KEY: copy.deepcopy(OWN)}
    return idx


class Helper(unittest.TestCase):
    def test_untouched_identical_surah_carried_touched_not(self):
        p = _idx2()
        out = copy.deepcopy(p)
        out["transform"] = {"op": "x"}
        out["entries"] = [dict(e, startMs=e["startMs"] + 1) if e["ayahId"].startswith("79:") else e
                          for e in out["entries"]]
        got = heard_gate.carry_heard_claims(p, out, {79})
        self.assertEqual(out["transform"]["disputedAnchors"], CLAIM2)
        self.assertNotIn(heard_gate.OWNTEXT_KEY, out["transform"])
        self.assertEqual(got, [("disputedAnchors", 112)])

    def test_changed_entries_in_untouched_surah_not_carried(self):
        p = _idx2()
        out = copy.deepcopy(p)
        out["transform"] = {"op": "x"}
        out["entries"] = [dict(e, startMs=e["startMs"] + 5) if e["ayahId"] == "112:3" else e for e in out["entries"]]
        heard_gate.carry_heard_claims(p, out, set())
        self.assertNotIn("disputedAnchors", out["transform"])

    def test_new_claim_for_same_surah_wins(self):
        p = _idx2()
        out = copy.deepcopy(p)
        new = {"112": {"4": {"otherAyah": 3, "witnesses": {}}}}
        out["transform"] = {"op": "x", "disputedAnchors": copy.deepcopy(new)}
        heard_gate.carry_heard_claims(p, out, set())
        self.assertEqual(out["transform"]["disputedAnchors"], new)


class DropAyahsKeepsClaims(unittest.TestCase):
    def test_drop_on_other_surah_keeps_claim(self):
        args = dict(reason="قياس CTC", reason_user="تسجيلُ هذه السورة ينقصه بعضُ آياتها.",
                    reason_code="SOURCE_TRUNCATED", from_sha="a" * 64, from_key="timings/hafs/x.jz")
        out = drop_ayahs.drop_ayahs(_idx2(), {T.S: [15, 17, 18]}, T._ev((15, 17, 18)), **args)
        self.assertEqual(out["transform"].get("disputedAnchors"), CLAIM2)
        self.assertNotIn(heard_gate.OWNTEXT_KEY, out["transform"])      # س79 مُسّت ⇒ ادّعاؤها لا يُنقل
        ok, why = promote.declared_truncated_gaps(out, T.S)
        self.assertTrue(ok, why)


if __name__ == "__main__":
    unittest.main()
