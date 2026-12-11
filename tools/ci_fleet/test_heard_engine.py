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


    def test_anchor_past_unpinned_neighbour_is_dropped_not_whole_surah(self):
        m = cmap(None)
        m["anchors"]["3"][1] = 0.1                                   # الثالثةُ غيرُ مقيسة: تبقى كالحيّ
        st = starts({2: 12000, 5: 15000})
        st[3] = 15000                                                # ومرساةُ الثانية (20ث) تتخطّى بدءَها
        pl = E.plan_surah(st, m, 6)
        self.assertEqual(pl["pins"], {"5": 50000})
        self.assertEqual(pl["dropped"], [2])
        st2 = starts({2: 12000}); st2[3] = 15000
        self.assertIsNone(E.plan_surah(st2, m, 6))

class WeakSkip(unittest.TestCase):
    OUT = ("⛔ timings-staging/hafs/x.e1.jz: بوّابةُ السماع: س7: 2 آيةً مسّها التحويل ومرساتُها دون 0.5 بلا شاهد Whisper "
           "يشهد لنصّها في موضعها (الآيات 97,189) · س11: 1 آيةً مسّها التحويل ومرساتُها دون 0.5 بلا شاهد Whisper "
           "يشهد لنصّها في موضعها (الآيات 9)\nلا ترقية — ولا شيء كُتب.\n⛔ لم يُرقَّ (rc=0)")

    def test_parse_weak_refusal(self):
        self.assertEqual(E.weak_skips(self.OUT), {"7": [97, 189], "11": [9]})
        self.assertEqual(E.weak_skips("⛔ عطبٌ جسيم"), {})

    def test_plan_skips_pin_and_keeps_rest(self):
        pl = E.plan_surah(starts({2: 15000, 4: 15000, 6: 30000}), cmap(None), 6, skip=[4])
        self.assertEqual(pl["pins"], {"2": 20000, "6": 60000})
        self.assertIn(4, pl["dropped"])
        self.assertIsNone(E.plan_surah(starts({5: 20000}), cmap(None), 6, skip=[5]))

    def test_promote_weak_refusal_requeues_with_next_ayah_skipped_twice_then_fails(self):
        ops, it = Fake(), item("promoting")
        ops.tool_out["tools/ci_fleet/promote_atomic.py"] = (0, self.OUT)
        E.promoting(ops, it)
        self.assertEqual((it["stage"], it["skipPins"], it["weakRetries"]), ("queued", {"7": [98, 190], "11": [10]}, 1))
        self.assertNotIn("cand", it)
        it["stage"] = "promoting"; it["cand"] = "c"
        E.promoting(ops, it)
        self.assertEqual(it["weakRetries"], 2)
        it["stage"] = "promoting"; it["cand"] = "c"
        E.promoting(ops, it)
        self.assertEqual(it["stage"], "failed")

    def test_old_weak_failures_revived_once_without_streak(self):
        st = {"failStreak": 0, "stats": {"failedSurahs": 1, "promotedIndexes": 0, "fixedSurahs": 0},
              "items": {"k": item("failed", _counted=True, surahs=[7], reason="تعذّرت الترقية: ⛔ لم يُرقَّ (rc=0)",
                                  promoteTail=self.OUT)}}
        E.revive_weak(st)
        it = st["items"]["k"]
        self.assertEqual((it["stage"], st["stats"]["failedSurahs"]), ("queued", 0))
        it.update(stage="failed")
        E.finish_stats(st, it)
        self.assertEqual(st["failStreak"], 0)
        E.revive_weak(st)
        self.assertEqual(it["stage"], "failed")


class ApprovedHold(unittest.TestCase):
    OUT = ("  ⇒ الحكم: موقوف — قرارُ منتَجٍ مطلوب: سورٌ محذوفةٌ **بإعلانٍ وسبب**: [10, 56] (السبب: …)\n"
           "⚠️ حدود الحكم (تُقرأ معه لا بعده)")

    def test_hold_passes_only_with_row_for_this_candidate(self):
        self.assertTrue(E.approved_struct_hold("c1", self.OUT, {"c1": frozenset({10, 56})}))
        self.assertFalse(E.approved_struct_hold("c1", self.OUT, {"c1": frozenset({10})}))
        self.assertFalse(E.approved_struct_hold("c1", self.OUT, {"c0": frozenset({10, 56})}))
        self.assertFalse(E.approved_struct_hold("c1", "⇒ الحكم: مرفوض (خلل بنيوي)", {"c1": frozenset({10, 56})}))

    def test_truncated_list_drops_partial_number(self):
        out = "⇒ الحكم: موقوف — قرارُ منتَجٍ مطلوب: سورٌ محذوفةٌ **بإعلانٍ وسبب**: [2, 3, 2"
        self.assertTrue(E.approved_struct_hold("c", out, {"c": frozenset({2, 3})}))

    def test_struct_item_launches_gates_on_approved_hold_and_revives_old(self):
        ops, it = Fake(), item("struct", cand="c1")
        ops.tool_out["tools/index_qa/run.py"] = (0, self.OUT)
        orig = E.approved_struct_hold
        try:
            E.approved_struct_hold = lambda c, o, a=None: orig(c, o, {"c1": frozenset({10, 56})})
            E.struct_item(ops, it)
            self.assertEqual(it["stage"], "gate_launch")
        finally:
            E.approved_struct_hold = orig
        st = {"failStreak": 0, "stats": {"failedSurahs": 1},
              "items": {"k": item("failed", cand="c1", _counted=True, surahs=[2],
                                  reason="رُدّ بنيوياً: " + self.OUT.replace("\n", " | "))}}
        E.revive_approved_holds(st, {"c1": frozenset({10, 56})})
        self.assertEqual((st["items"]["k"]["stage"], st["stats"]["failedSurahs"]), ("struct", 0))
        st["items"]["k"].update(stage="failed")
        E.revive_approved_holds(st, {"c1": frozenset({10, 56})})
        self.assertEqual(st["items"]["k"]["stage"], "failed")

    def test_promote_row_refusal_revived_to_promoting_when_row_written(self):
        tail = ("⛔ x: المرشّحُ يضيف إلى الصفّ الموروث قبل #103 سوراً أو رموزاً جديدة [91] بلا صفّ موافقةٍ في "
                "OWNER_DROP_APPROVALS — الصفُّ الموروث لا يحمي إلا سورَه برموزها")
        st = {"stats": {"failedSurahs": 0}, "items": {"k": item("failed", cand="g", promoteTail=tail, reason="rc=0")}}
        E.revive_approved_holds(st, {})
        self.assertEqual(st["items"]["k"]["stage"], "failed")
        E.revive_approved_holds(st, {"g": frozenset({91})})
        self.assertEqual(st["items"]["k"]["stage"], "promoting")


class AllowTruncated(unittest.TestCase):
    def test_allow_text_is_row_surahs_only(self):
        self.assertEqual(E.approved_allow_truncated("c", {"c": frozenset({56, 10})}), "10,56")
        self.assertEqual(E.approved_allow_truncated("c", {"d": frozenset({1})}), "")

    def test_promoting_passes_allow_and_old_inherit_refusals_revived_once(self):
        ops, it = Fake(), item("promoting")
        orig = E.approved_allow_truncated
        E.approved_allow_truncated = lambda c, a=None: "10,56"
        try:
            ops.tool_out["tools/ci_fleet/promote_atomic.py"] = (0, "✅ رُقّي")
            E.promoting(ops, it)
            self.assertEqual(ops.calls[-1][1][-1], "10,56")
        finally:
            E.approved_allow_truncated = orig
        st = {"stats": {"failedSurahs": 0}, "items": {"k": item("failed", cand="c", reason="rc=0",
              promoteTail="⛔ x: " + E.INHERIT_REFUSAL)}}
        E.revive_approved_holds(st, {"c": frozenset({10})})
        self.assertEqual(st["items"]["k"]["stage"], "promoting")
        st["items"]["k"]["stage"] = "failed"
        E.revive_approved_holds(st, {"c": frozenset({10})})
        self.assertEqual(st["items"]["k"]["stage"], "failed")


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

    def steps(self, run_id):
        return getattr(self, "step_list", {}).get(run_id, [])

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

    def test_promoting_stale_diag_waits_then_fails(self):
        ops, it = Fake(), item("promoting")
        out = f"  ⏳ c: {E.DIAG_STALE} (بصمةٌ مخالفة) — يُنتظر ولا يُرقّى\n⛔ لم يُرقَّ (rc=0) · أُعيد تجميدُ a: نعم"
        ops.tool_out["tools/ci_fleet/promote_atomic.py"] = (1, out)
        E.promoting(ops, it)
        self.assertEqual(it["stage"], "promoting")
        self.assertEqual([wf for wf, _ in ops.dispatched], ["diagnosis.yml"])
        for _ in range(E.DIAG_MAX_WAITS - 1):
            E.promoting(ops, it)
        self.assertEqual(len(ops.dispatched), 1)
        self.assertEqual(it["stage"], "failed")
        self.assertIn(E.DIAG_STALE, it["reason"])

    def test_old_rc0_failures_revived_once(self):
        st = {"stats": {"failedSurahs": 3}, "items": {"k": item("failed", _counted=True, surahs=[1, 2],
                                                               reason=E.STALE_DIAG_RC0 + " · أُعيد تجميدُ a: نعم")}}
        E.revive_stale_diag(st)
        it = st["items"]["k"]
        self.assertEqual((it["stage"], it["diagWaits"], st["stats"]["failedSurahs"]), ("promoting", 0, 1))
        it.update(stage="failed", reason=E.STALE_DIAG_RC0)
        E.revive_stale_diag(st)
        self.assertEqual(it["stage"], "failed")

    def test_old_ascending_refusals_requeued_once_without_streak(self):
        st = {"failStreak": 0, "stats": {"failedSurahs": 2, "promotedIndexes": 0, "fixedSurahs": 0},
              "items": {"k": item("failed", _counted=True, surahs=[106],
                                  reason="كلُّ السور ردّها pin_heard: س106: ⛔ 106:2: " + E.ASC_REFUSAL + " (31920→25403)")}}
        E.revive_ascending(st)
        it = st["items"]["k"]
        self.assertEqual((it["stage"], st["stats"]["failedSurahs"]), ("queued", 1))
        it.update(stage="failed", reason="كلُّ السور ردّها pin_heard: " + E.ASC_REFUSAL)
        E.finish_stats(st, it)
        self.assertEqual((st["failStreak"], st["stats"]["failedSurahs"]), (0, 2))
        it.pop("_counted")
        E.revive_ascending(st)
        self.assertEqual(it["stage"], "failed")
        E.finish_stats(st, it)
        self.assertEqual(st["failStreak"], 1)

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

    def test_merge_plan_does_not_mark_out_of_scope_done(self):
        st = self.mk(0)
        st["riwayat"] = ["hafs"]
        k = "timings/qalun/q.jz"
        st["items"][k] = item("queued", key=k)
        plan = [{"key": k, "worstMs": 5000, "totalDev": 3, "surahs": [2], "liveSha8": "abcd1234"}]
        E.merge_plan(st, plan)
        self.assertEqual(st["items"][k]["stage"], "queued")
        st["items"][k]["stage"] = "done"          # وُسم زوراً سابقاً (لم يُجرَّ)
        st["items"][k]["attempts"] = 0
        E.merge_plan(st, plan)
        self.assertEqual(st["items"][k]["stage"], "queued")

    def test_explicit_only_requeues_falsely_done(self):
        st, ops, started = self.mk(0), Fake(), []
        k = "timings/warsh/w.jz"
        st["riwayat"] = ["hafs"]
        st["items"][k] = item("done", key=k, worstMs=9000)
        E.pin_item = lambda o, it: started.append(it["key"])
        E.tick(ops, st, k)
        self.assertEqual(started, [k])

    def test_explicit_only_bypasses_riwaya_filter(self):
        # تقسيمُ القائد: الخيطُ الآخرُ يُشغّل مفاتيحَ غير حفص بـ`tick <مفتاح>` صريحاً، والنبضةُ المجدولةُ تبقى حفصاً.
        st, ops, started = self.mk(2), Fake(), []
        st["riwayat"] = ["hafs"]
        st["items"]["timings/qalun/q.jz"] = item("queued", key="timings/qalun/q.jz", worstMs=10 ** 9)
        E.pin_item = lambda o, it: started.append(it["key"])
        E.tick(ops, st, "timings/qalun/q.jz")
        self.assertEqual(started, ["timings/qalun/q.jz"])

    def test_keepalive_busy_only_in_promote_step(self):
        ops = Fake()
        ops.run_list = {"keepalive.yml": [{"id": 7, "status": "in_progress"}]}
        ops.step_list = {7: [{"name": "احكم", "status": "in_progress"}, {"name": "رقِّ من عبر", "status": "queued"}]}
        self.assertEqual(E.promotion_busy(ops), [])
        ops.step_list = {7: [{"name": "رقِّ من عبر", "status": "in_progress"}]}
        self.assertEqual(E.promotion_busy(ops), ["keepalive.yml"])
        ops.step_list = {7: None}
        self.assertEqual(E.promotion_busy(ops), ["keepalive.yml"])
        ops.run_list = {"agent_cmd.yml": [{"id": 8, "status": "in_progress"}]}
        self.assertEqual(E.promotion_busy(ops), ["agent_cmd.yml"])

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

    def test_promotion_resets_fail_streak_once(self):
        """الترقيةُ نجاحٌ ساعةَ وقوعها: ثماني ترقياتٍ لم تُصفّر العدّادَ (‏ينتظر «done» بعد التحقّق) فأوقفت
        أربعةُ ردودٍ مشروعةٍ المحرّكَ كلَّه (‏2026-12-11). ويُصفَّر مرّةً واحدةً لا في كلّ نبضة."""
        st = {"failStreak": E.MAX_FAILS - 1, "stats": {"promotedIndexes": 0, "fixedSurahs": 0, "failedSurahs": 0}}
        it = item("verify_launch", promotedAt="2026-12-11T02:47:51Z")
        E.finish_stats(st, it)
        self.assertEqual(st["failStreak"], 0)
        st["failStreak"] = 2
        E.finish_stats(st, it)
        self.assertEqual(st["failStreak"], 2)


if __name__ == "__main__":
    unittest.main()
