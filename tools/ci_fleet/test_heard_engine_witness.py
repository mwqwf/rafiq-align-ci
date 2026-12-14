# -*- coding: utf-8 -*-
"""اختباراتُ مرحلة شاهد Whisper في محرّك إصلاح السماع: اختيارُ الآيات، والنوافذ، والإطلاقُ تحت حارس الأسطول،
وانتظارُ التشغيلات، وإعادةُ التخطيط بالآيات المشهودة، والإحياءُ مرّةً واحدة — بلا شبكةٍ ولا دلو."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_heard_engine import E, URL, Fake, ago, cmap, item, starts   # noqa: E402

FAIL = "failed: ⛔ س42: الآيات 5 لا تزال منحرفة"


class Targets(unittest.TestCase):
    def test_skip_and_named_ayahs_with_predecessors(self):
        it = item("failed", skipPins={"9": [83]}, surahResults={"42": FAIL, "2": "ok"})
        self.assertEqual(E.witness_targets(it), {"9": [82, 83, 84], "42": [4, 5, 6]})

    def test_nothing_named_means_no_witness(self):
        it = item("failed", reason="كلُّ السور ردّها pin_heard: س42: غامض", surahResults={"42": "failed: غامض"})
        self.assertFalse(E.to_witness(it))
        self.assertEqual(it["stage"], "failed")

    def test_only_once_per_item(self):
        it = item("failed", surahResults={"42": FAIL})
        self.assertTrue(E.to_witness(it))
        self.assertEqual((it["stage"], it["witnessAyahs"]), ("witness_launch", {"42": [4, 5, 6]}))
        it.update(stage="failed", witnessRuns={"42": "7"})
        self.assertFalse(E.to_witness(it))                          # لا آيةَ جديدة
        it["surahResults"] = {"42": "failed: ⛔ الآيات 9"}
        self.assertTrue(E.to_witness(it))                           # جولةٌ ثانية بآياتٍ جديدة
        self.assertEqual(it["witnessAyahs"], {"42": [4, 5, 6, 8, 9, 10]})
        it.update(stage="failed", surahResults={"42": "failed: ⛔ الآيات 20"})
        self.assertFalse(E.to_witness(it))                          # بلغ حدَّ الجولات


class Windows(unittest.TestCase):
    def test_window_spans_published_and_anchor_padded_and_capped(self):
        m = cmap(None)
        w = E.witness_windows({5: (45000, 52000, URL)}, m, [5], total_ms=58000)
        self.assertEqual(w, ["5:42000-58000"])

    def test_far_apart_uses_anchor_only(self):
        m = cmap(None)
        w = E.witness_windows({5: (400000, 410000, URL)}, m, [5])
        self.assertEqual(w, ["5:47000-62000"])

    def test_never_over_120s(self):
        m = cmap(None)
        m["anchors"]["5"][0] = [50000, 168000]                      # 118ث: تُقبل بلا حشو
        self.assertEqual(E.witness_windows({5: (40000, 170000, URL)}, m, [5]), ["5:50000-168000"])
        m["anchors"]["5"][0] = [50000, 200000]
        self.assertEqual(E.witness_windows({5: (40000, 210000, URL)}, m, [5]), [])


class Plan(unittest.TestCase):
    def test_witnessed_weak_ayah_joins_pins_and_leaves_skip(self):
        m = cmap(None)
        m["anchors"]["4"][1] = 0.2                                   # الرابعةُ ضعيفةُ المرساة
        st = starts({4: 12000, 5: 15000})
        self.assertNotIn("4", E.plan_surah(st, m, 6, skip=[5])["pins"] if E.plan_surah(st, m, 6, skip=[5]) else {})
        pl = E.plan_surah(st, m, 6, skip=[5], wit_ayahs=[4, 5])
        self.assertEqual(pl["pins"], {"4": 40000, "5": 50000})

    def test_unwitnessed_weak_stays_out(self):
        m = cmap(None)
        m["anchors"]["4"][1] = 0.2
        self.assertIsNone(E.plan_surah(starts({4: 12000}), m, 6))


class Stages(unittest.TestCase):
    def ops(self, fleet=0):
        ops = Fake(fleet)
        idx = {"entries": [{"ayahId": f"42:{a}", "startMs": a * 10000, "endMs": a * 10000 + 9000, "fileRef": URL}
                           for a in range(1, 7)]}
        ops.live = lambda key: (idx, "a" * 64)
        m = dict(cmap(None), totalMs=70000)
        ops.state_report = lambda key: {"maps": {"42": m}}
        return ops

    def test_launch_respects_fleet_guard(self):
        ops, it = self.ops(fleet=E.FLEET_MAX), item("witness_launch", witnessAyahs={"42": [4, 5]})
        E.witness_launch(ops, it)
        self.assertEqual((ops.dispatched, it["stage"]), ([], "witness_launch"))

    def test_launch_dispatches_one_run_per_surah(self):
        ops, it = self.ops(), item("witness_launch", witnessAyahs={"42": [4, 5]})
        E.witness_launch(ops, it)
        self.assertEqual(it["stage"], "witnessing")
        wf, kw = ops.dispatched[0]
        self.assertEqual((wf, kw["surah"], kw["url"], kw["riwaya"], kw["model"]),
                         (E.WITNESS_WF, "42", URL, "qalun", "small"))
        self.assertEqual(kw["ayahs"], "4:37000-52000,5:47000-62000")
        self.assertTrue(kw["reason"].startswith("heard-engine timings/qalun/x.jz "))

    def test_witnessing_waits_then_requeues_with_run(self):
        ops = Fake()
        tag = "heard-engine timings/qalun/x.jz T1"
        it = item("witnessing", witnessSent={"42": tag}, witnessAt=ago(60))
        title = f"whisper-witness س42 · {tag}"
        ops.run_list[E.WITNESS_WF] = [{"id": 7, "status": "in_progress", "conclusion": None, "title": title,
                                       "at": ago(30)}]
        E.witnessing(ops, it)
        self.assertEqual(it["stage"], "witnessing")
        ops.run_list[E.WITNESS_WF][0].update(status="completed", conclusion="success")
        E.witnessing(ops, it)
        self.assertEqual((it["stage"], it["witnessRuns"]), ("queued", {"42": "7"}))
        self.assertNotIn("cand", it)

    def test_witness_failure_keeps_item_failed(self):
        ops = Fake()
        tag = "heard-engine timings/qalun/x.jz T1"
        it = item("witnessing", witnessSent={"42": tag}, witnessAt=ago(60), reason="r")
        ops.run_list[E.WITNESS_WF] = [{"id": 7, "status": "completed", "conclusion": "failure",
                                       "title": f"whisper-witness س42 · {tag}", "at": ago(30)}]
        E.witnessing(ops, it)
        self.assertEqual(it["stage"], "failed")
        self.assertIn("شاهدُ Whisper", it["reason"])


class Revive(unittest.TestCase):
    def test_old_pin_failures_revived_once_and_stats_restored(self):
        it = item("failed", reason="كلُّ السور ردّها pin_heard: س42: …", surahResults={"42": FAIL}, _counted=True)
        st = {"items": {"k": it}, "stats": {"failedSurahs": 5}}
        E.revive_witness(st)
        self.assertEqual((it["stage"], st["stats"]["failedSurahs"]), ("witness_launch", 4))
        self.assertTrue(it["noStreak"])
        it.update(stage="failed", witnessRuns={"42": "7"})
        E.revive_witness(st)
        self.assertEqual(it["stage"], "failed")                     # لا آيةَ جديدة


if __name__ == "__main__":
    unittest.main()
