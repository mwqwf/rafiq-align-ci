# -*- coding: utf-8 -*-
"""اختباراتُ محرّك إصلاح السماع: الخطّةُ من خريطةٍ مقيسة، والطابورُ الأشدُّ أوّلاً، وحارسُ الأسطول، والإيقافُ بعد الإخفاقات،
وانتقالُ المراحل بمحاكٍ للعمليّات — بلا شبكةٍ ولا دلو."""
from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "ci_fleet"))
sys.path.insert(0, str(ROOT / "tools" / "index_qa"))

import heard_engine as E                                         # noqa: E402

URL = "https://h.example/r/042.mp3"


def cmap(devs):
    """خريطةٌ مضغوطةٌ لسورةٍ من 6 آيات: مراسيها كلُّها 10ث×آية، والمنشور مضغوطٌ في `devs` {آية: انحراف م.ث}."""
    return {"surah": 1, "sha256": "a" * 64, "fileRef": URL,
            "anchors": {str(a): [[a * 10000, a * 10000 + 9000], 0.9, []] for a in range(1, 7)}}


def starts(devs):
    return {a: a * 10000 - devs.get(a, 0) for a in range(1, 7)}


class Plan(unittest.TestCase):
    def test_pins_all_dev_ayahs_on_anchor_starts_and_last_end(self):
        pl = E.plan_surah(starts({4: 15000, 5: 20000, 6: 30000}), cmap(None), 6)
        self.assertEqual(pl["pins"], {"4": 40000, "5": 50000, "6": 60000})
        self.assertEqual(pl["lastEnd"], 69000)
        self.assertEqual(pl["worstMs"], 30000)

    def test_below_threshold_or_clean_is_none(self):
        self.assertIsNone(E.plan_surah(starts({}), cmap(None), 6))
        self.assertIsNone(E.plan_surah(starts({3: 5000}), cmap(None), 6))       # منحرفةٌ لكنّها < 10ث

    def test_no_last_end_when_last_ayah_not_pinned(self):
        pl = E.plan_surah(starts({2: 12000}), cmap(None), 6)
        self.assertIsNone(pl["lastEnd"])


class Fake:
    def __init__(self, fleet=0):
        self.fleet, self.calls, self.dispatched, self.tool_out, self.run_list = fleet, [], [], {}, {}

    def fleet_count(self):
        return self.fleet

    def dispatch(self, wf, **kw):
        self.dispatched.append((wf, kw))
        return True, ""

    def runs(self, wf):
        return self.run_list.get(wf, [])

    def tool(self, rel, *a, timeout=0):
        self.calls.append((rel, a))
        return self.tool_out.get(rel, (0, ""))


def item(stage, **kw):
    it = {"key": "timings/qalun/x.jz", "stage": stage, "worstMs": 1, "totalDev": 1, "surahs": [42], "attempts": 0,
          "events": [], "liveSha8": "aaaaaaaa", "cand": "timings-staging/qalun/x.bbbbbbbb.jz", "candSha8": "bbbbbbbb",
          "fixedSurahs": [42]}
    it.update(kw)
    return it


def ago(sec):
    return (datetime.now(timezone.utc) - timedelta(seconds=sec)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Stages(unittest.TestCase):
    def test_struct_ok_then_launch_sends_seven_runs(self):
        ops, it = Fake(), item("struct")
        ops.tool_out["tools/index_qa/run.py"] = (0, "⇒ الحكم: بنيوياً سليم — بلا عيّنة صوتية")
        E.struct_item(ops, it)
        self.assertEqual(it["stage"], "gate_launch")
        E.gate_launch(ops, it)
        self.assertEqual(it["stage"], "gating")
        self.assertEqual(len(ops.dispatched), 7)
        self.assertEqual(sorted(kw.get("seed_salt") for wf, kw in ops.dispatched if wf == "audio_qa.yml"), ["rs1", "rs2", "rs3", "rs4"])

    def test_struct_fatal_fails_without_gates(self):
        ops, it = Fake(), item("struct")
        ops.tool_out["tools/index_qa/run.py"] = (0, "⛔ فاتك شيء\n⇒ الحكم: مرفوض (خلل بنيوي)")
        E.struct_item(ops, it)
        self.assertEqual(it["stage"], "failed")
        self.assertEqual(ops.dispatched, [])

    def test_fleet_guard_blocks_launch(self):
        ops, it = Fake(fleet=20), item("gate_launch")
        E.gate_launch(ops, it)
        self.assertEqual(it["stage"], "gate_launch")
        self.assertEqual(ops.dispatched, [])

    def test_gating_waits_until_all_completed(self):
        ops, it = Fake(), item("gating", gatesAt=ago(600))
        t = ago(300)
        c = it["cand"]
        full = {"openers.yml": [{"id": 1, "status": "completed", "conclusion": "success", "title": f"openers {c}", "at": t}],
                "heard_gate.yml": [{"id": 2, "status": "in_progress", "conclusion": None, "title": f"heard-gate {c}", "at": t}],
                "splice_census.yml": [{"id": 3, "status": "completed", "conclusion": "success", "title": f"census {c}", "at": t}],
                "audio_qa.yml": [{"id": 10 + i, "status": "completed", "conclusion": "success", "title": f"qa {c} · salt=rs{i}", "at": t} for i in range(4)]}
        ops.run_list = full
        E.gating(ops, it)
        self.assertEqual(it["stage"], "gating")
        full["heard_gate.yml"][0].update(status="completed", conclusion="success")
        E.gating(ops, it)
        self.assertEqual(it["stage"], "promote_check")

    def test_old_runs_for_same_key_ignored(self):
        ops, it = Fake(), item("gating", gatesAt=ago(100))
        ops.run_list = {"openers.yml": [{"id": 1, "status": "completed", "conclusion": "success",
                                         "title": f"openers {it['cand']}", "at": ago(9000)}]}
        done, _ = E.gate_status(ops, it)
        self.assertFalse(done)

    def test_promote_check_ready_goes_to_promoting_and_notready_waits(self):
        ops, it = Fake(), item("promote_check", checks=0)
        ops.tool_out["tools/index_qa/promote.py"] = (0, "لا مطالع بعد")
        E.promote_check(ops, it)
        self.assertEqual(it["stage"], "promote_check")
        ops.tool_out["tools/index_qa/promote.py"] = (0, "⛔ الهدف مجمَّد")
        E.promote_check(ops, it)
        self.assertEqual(it["stage"], "promoting")

    def test_promote_check_diag_stale_dispatches_diagnosis_once(self):
        ops, it = Fake(), item("promote_check", checks=0)
        ops.tool_out["tools/index_qa/promote.py"] = (0, f"⛔ {E.DIAG_STALE}")
        E.promote_check(ops, it)
        E.promote_check(ops, it)
        self.assertEqual([wf for wf, _ in ops.dispatched], ["diagnosis.yml"])
        self.assertEqual(ops.dispatched[0][1], {"only": "qalun/x"})

    def test_promote_check_final_rejection_fails_with_reason(self):
        ops, it = Fake(), item("promote_check", checks=1)
        ops.tool_out["tools/index_qa/promote.py"] = (0, "⛔ عطبٌ جسيم 7.2٪ فوق العتبة")
        E.promote_check(ops, it)
        self.assertEqual(it["stage"], "failed")
        self.assertIn("عطبٌ جسيم", it["reason"])

    def test_promoting_success_and_failure(self):
        ops, it = Fake(), item("promoting")
        ops.tool_out["tools/ci_fleet/promote_atomic.py"] = (0, "✅ رُقّي timings/qalun/x.jz ⇒ bbbbbbbb")
        E.promoting(ops, it)
        self.assertEqual(it["stage"], "verify_launch")
        ops2, it2 = Fake(), item("promoting")
        ops2.tool_out["tools/ci_fleet/promote_atomic.py"] = (1, "⛔ لم يُرقَّ (rc=1)")
        E.promoting(ops2, it2)
        self.assertEqual(it2["stage"], "failed")

    def test_promotion_deferred_while_another_promoter_runs(self):
        ops, it = Fake(), item("promoting")
        ops.run_list = {"restore.yml": [{"id": 9, "status": "in_progress", "conclusion": None, "title": "r", "at": ago(10)}]}
        E.promoting(ops, it)
        self.assertEqual(it["stage"], "promoting")
        self.assertEqual(ops.calls, [])

    def test_promoting_changed_live_requeues(self):
        ops, it = Fake(), item("promoting")
        ops.tool_out["tools/ci_fleet/promote_atomic.py"] = (3, "⛔ الأصلُ تبدّل — لا رفعَ ولا ترقية")
        E.promoting(ops, it)
        self.assertEqual(it["stage"], "queued")


class Verify(unittest.TestCase):
    def setUp(self):
        self.it = item("verifying", verifyAt=ago(120), promotedAt=ago(140))
        self.ops = Fake()
        self.ops.run_list["heard_pub.yml"] = [
            {"id": 99, "status": "completed", "conclusion": "success",
             "title": self.it["key"], "at": ago(80)}]
        self.sha = "b" * 64
        self.live = {"audioSha256": ["a" * 64], "entries": [
            {"ayahId": f"42:{a}", "startMs": a * 10000, "endMs": a * 10000 + 9000,
             "fileRef": URL} for a in range(1, 7)]}
        self.rep = {"run": "99", "sha256": self.sha, "src": self.it["key"],
                    "measuredSurahs": [42], "maps": {"42": dict(cmap(None), surah=42)}}
        self.ops.live = lambda _: (self.live, self.sha)
        self.ops.state_report = lambda _: self.rep

    def test_verified_only_with_fresh_matching_measurement(self):
        E.verifying(self.ops, self.it)
        self.assertTrue(self.it["verified"])
        st = E.new_state()
        E.finish_stats(st, self.it)
        self.assertEqual(st["stats"]["fixedSurahs"], 1)

    def test_inherited_map_is_not_verification(self):
        self.rep["measuredSurahs"] = []
        E.verifying(self.ops, self.it)
        self.assertFalse(self.it["verified"])
        self.assertIn("قياس", self.it["residual"]["42"])

    def test_wrong_audio_signature_is_not_verification(self):
        self.rep["maps"]["42"]["sha256"] = "f" * 64
        E.verifying(self.ops, self.it)
        self.assertFalse(self.it["verified"])

    def test_map_without_measured_anchors_is_not_a_pass_or_a_fix(self):
        self.rep["maps"]["42"]["anchors"] = {}
        E.verifying(self.ops, self.it)
        self.assertFalse(self.it["verified"])
        st = E.new_state()
        E.finish_stats(st, self.it)
        self.assertEqual(st["stats"]["fixedSurahs"], 0)
        self.assertEqual(st["stats"]["promotedIndexes"], 1)
        self.assertEqual(st["stats"]["unverifiedSurahs"], 1)

    def test_unrelated_run_cannot_verify_current_promotion(self):
        self.rep["run"] = "98"
        E.verifying(self.ops, self.it)
        self.assertEqual("verifying", self.it["stage"])

    def test_live_overwritten_by_another_candidate_cannot_pass(self):
        self.sha = self.rep["sha256"] = "c" * 64
        E.verifying(self.ops, self.it)
        self.assertFalse(self.it["verified"])


class Replan(unittest.TestCase):
    def setUp(self):
        self.st = E.new_state()
        self.hafs = "timings/hafs/a.jz"
        self.qalun = "timings/qalun/b.jz"

    @staticmethod
    def plan(key, drift=17000):
        return {"key": key, "liveSha8": "12345678", "worstMs": drift,
                "totalDev": 1, "surahs": {"42": {}}}

    def test_hafs_replan_does_not_mark_unexamined_qalun_done(self):
        self.st["items"] = {key: item("queued", key=key) for key in (self.hafs, self.qalun)}
        E.merge_plan(self.st, [self.plan(self.qalun)])
        self.assertEqual(self.st["items"][self.hafs]["stage"], "done")
        self.assertEqual(self.st["items"][self.qalun]["stage"], "queued")

    def test_explicit_replan_adds_only_requested_out_of_scope_key(self):
        self.st["items"][self.hafs] = item("queued", key=self.hafs)
        other = "timings/qalun/c.jz"
        E.merge_plan(self.st, [self.plan(self.qalun), self.plan(other)], only=self.qalun)
        self.assertEqual(self.st["items"][self.hafs]["stage"], "queued")
        self.assertEqual(self.st["items"][self.qalun]["stage"], "queued")
        self.assertNotIn(other, self.st["items"])
        self.assertIsNone(self.st["plannedAt"])


class Tick(unittest.TestCase):
    def mk(self, n, scope=None):
        st = E.new_state()
        st["plannedAt"] = E.now_iso()
        st["scope"] = scope
        for i in range(n):
            k = f"timings/hafs/r{i}.jz"
            st["items"][k] = item("queued", key=k, worstMs=1000 * (i + 1))
        return st

    def test_queue_worst_first_and_active_cap(self):
        st, ops, started = self.mk(5), Fake(), []
        E.pin_item = lambda o, it: started.append(it["key"])        # يُستبدل: لا دلو
        E.tick(ops, st)
        self.assertEqual(started, ["timings/hafs/r4.jz", "timings/hafs/r3.jz", "timings/hafs/r2.jz"])

    def test_scope_limits_started_items(self):
        st, ops, started = self.mk(3, scope=["timings/hafs/r0.jz"]), Fake(), []
        E.pin_item = lambda o, it: started.append(it["key"])
        E.tick(ops, st)
        self.assertEqual(started, ["timings/hafs/r0.jz"])

    def test_riwaya_filter_keeps_other_riwayat_out(self):
        st, ops, started = self.mk(2), Fake(), []
        st["riwayat"] = ["hafs"]
        st["items"]["timings/qalun/q.jz"] = item("queued", key="timings/qalun/q.jz", worstMs=10 ** 9)
        E.pin_item = lambda o, it: started.append(it["key"])
        E.tick(ops, st)
        self.assertNotIn("timings/qalun/q.jz", started)
        self.assertEqual(len(started), 2)

    def test_explicit_only_bypasses_riwaya_filter(self):
        # تقسيمُ القائد: الخيطُ الآخرُ يُشغّل مفاتيحَ غير حفص بـ`tick <مفتاح>` صريحاً، والنبضةُ المجدولةُ تبقى حفصاً.
        st, ops, started = self.mk(2), Fake(), []
        st["riwayat"] = ["hafs"]
        st["items"]["timings/qalun/q.jz"] = item("queued", key="timings/qalun/q.jz", worstMs=10 ** 9)
        E.pin_item = lambda o, it: started.append(it["key"])
        E.tick(ops, st, "timings/qalun/q.jz")
        self.assertEqual(started, ["timings/qalun/q.jz"])

    def test_fleet_guard_starts_nothing(self):
        st, ops, started = self.mk(2), Fake(fleet=25), []
        E.pin_item = lambda o, it: started.append(it["key"])
        E.tick(ops, st)
        self.assertEqual(started, [])

    def test_halts_after_consecutive_failures(self):
        st, ops = self.mk(1), Fake()
        st["failStreak"] = E.MAX_FAILS
        E.tick(ops, st)
        self.assertTrue(st["halted"])
        st2 = self.mk(1)
        E.pin_item = lambda o, it: (_ for _ in ()).throw(RuntimeError("x"))
        E.tick(ops, st2)
        self.assertEqual(st2["failStreak"], 1)


if __name__ == "__main__":
    unittest.main()
