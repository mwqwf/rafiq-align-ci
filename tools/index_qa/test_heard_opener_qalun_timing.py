#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختباراتُ مسار «مطلع الحروف لقالون بالشاهد الزمنيّ» (‏heard-opener-qalun-timing-1 · أمر المالك 2026-12-14).

الأرقامُ من الحالة الحقيقيّة: العكري س31 (‏timings/qalun/akri_qalun.jz · الشاهد الزمنيّ 49397924792 · خريطةُ السماع 49382384174):
MMS 9166 / QWA 9160 للحروف بعد سكتةٍ [7660، 9120]، وMMS 17832 / QWA 17840 للثانية ومرساةُ CTC 17831 (‏0.765)، ومرساةُ الأولى 9146 (‏0.333).
وكلُّ شرطٍ يُحوَّر وحده فيُردّ، ومسارُ حفص لا يتغيّر.

    python -m unittest tools.index_qa.test_heard_opener_qalun_timing
"""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import heard_gate as H                                           # noqa: E402
import pin_heard as P                                            # noqa: E402

SHA = "31" * 32
REF = "https://h/m_akri/031.mp3"
RUN = "49397924792"
PEERS = {2: 1750, 3: 10120, 29: 9526, 30: 1287, 32: 10448}      # مداتُ «الم» الأخرى عند العكري (‏الوسيط 9526)
REFUSED = "آيةً مسّها التحويل"


def tw(**over):
    t = {"surah": 31, "riwaya": "qalun", "sha256": SHA, "tool": "mms_fa+qwa", "fileRef": REF,
         "ayahs": {"1": {"mms": 9166, "mmsScore": 0.8992, "qwa": 9160, "qwaConf": 0.574, "pause": [7660, 9120],
                         "pauseMms": [7660, 9120], "qwaFirst": 9160},
                   "2": {"mms": 17832, "mmsScore": 0.9483, "qwa": 17840, "qwaConf": 0.763, "pause": [17420, 17610],
                         "pauseMms": None, "qwaFirst": None}}}
    for k, v in over.items():
        if k.startswith("a1_"):
            t["ayahs"]["1"][k[3:]] = v
        elif k.startswith("a2_"):
            t["ayahs"]["2"][k[3:]] = v
        else:
            t[k] = v
    return t


def entries(s31, peers=PEERS):
    out = []
    for s, d in sorted(peers.items()):
        f = f"https://h/m_akri/{s:03d}.mp3"
        out += [{"ayahId": f"{s}:1", "startMs": 9000, "endMs": 9000 + d, "fileRef": f},
                {"ayahId": f"{s}:2", "startMs": 9000 + d, "endMs": 30000, "fileRef": f}]
    out += [{"ayahId": f"31:{a}", "startMs": st, "endMs": en, "fileRef": REF} for a, (st, en) in sorted(s31.items())]
    return out


PUB31 = {1: (9100, 11828), 2: (11828, 22940), 3: (22940, 28200)}
CAND31 = {1: (9100, 17831), 2: (17831, 22940), 3: (22940, 28200)}


def cmap():
    return {"sha256": SHA, "fileRef": REF, "surah": 31,
            "anchors": {"1": [[9146, 9646], 0.333, []], "2": [[17831, 21193], 0.765, []], "3": [[22940, 28000], 0.9, []]}}


def build(cand31=None, pub31=None, tw_over=None, claim=None, peers=PEERS, riwaya="qalun", run=RUN, tr_run=RUN,
          with_claim=True):
    shas = ["%02d" % (i % 100) * 32 for i in range(114)]
    shas[30] = SHA
    c_ent = entries(cand31 or CAND31, peers)
    p_ent = entries(pub31 or PUB31, peers)
    t = tw(**(tw_over or {}))
    t["riwaya"] = riwaya if (tw_over or {}).get("riwaya") is None else t["riwaya"]
    m = cmap()
    cidx = {"riwaya": riwaya, "reciterId": "akri_qalun", "entries": c_ent, "audioSha256": shas,
            "transform": {"op": "heard_pin:31", "timingWitnessRun": tr_run}}
    pidx = {"riwaya": riwaya, "reciterId": "akri_qalun", "entries": p_ent, "audioSha256": shas}
    if with_claim:
        if claim is None:
            c = H.by_surah(c_ent)[31]
            ok, ev = H.opener_qalun_evidence(31, "qalun", c[1][0], c[2][0], PUB31[1][0], tw(), m, SHA,
                                             H.opener_qalun_peer_durations(c_ent, "qalun", 31))
            assert ok, ev
            claim = ev
        cidx["transform"]["openerLetters"] = {"31": claim}
    tsrc = {"31": {"run": run, "tw": H.timing_src_rec(t)}}
    return cidx, pidx, m, tsrc


def judge(**kw):
    cidx, pidx, m, tsrc = build(**kw)
    return H.judge(cidx, pidx, "c" * 64, {31: m}, dual={}, timing_src=tsrc)


class Accept(unittest.TestCase):
    def test_real_akri_31_accepted(self):
        j = judge()
        self.assertTrue(j["ok"], j["reason"])
        ev = j["weak"]["31"]
        self.assertEqual(ev["openerAccepted"], [1])
        info = ev["openerLetters"]["1"]
        self.assertEqual(info["gate"], H.OPENER_QALUN_GATE_VERSION)
        self.assertEqual(info["durationMs"], 8731)
        self.assertEqual(info["peerMedianMs"], 9526)
        self.assertEqual(info["timing"]["2"]["onsetMs"], 17836)

    def test_without_claim_refused_as_before(self):
        j = judge(with_claim=False)
        self.assertFalse(j["ok"])
        self.assertIn(REFUSED, j["reason"])

    def test_timing_src_rec_keeps_ayah1_and_fileref(self):
        r = H.timing_src_rec(tw())
        self.assertEqual(sorted(r["ayahs"]), ["1", "2"])
        self.assertEqual(r["fileRef"], REF)


class Refuse(unittest.TestCase):
    def refused(self, why, **kw):
        j = judge(**kw)
        self.assertFalse(j["ok"], "قُبل والمتوقَّع ردّه")
        self.assertIn(REFUSED, j["reason"])
        self.assertIn(why, j["reason"])

    def test_mms_qwa_disagree_ayah2(self):
        self.refused("لا يتّفقان", tw_over={"a2_qwa": 18000})

    def test_mms_qwa_disagree_ayah1(self):
        self.refused("لا يتّفقان", tw_over={"a1_mms": 9400})

    def test_low_confidence(self):
        self.refused("دون", tw_over={"a1_qwaConf": 0.49})

    def test_ayah2_far_from_timing(self):
        self.refused("يبعد عن MMS∧QWA", tw_over={"a2_mms": 18300, "a2_qwa": 18310})

    def test_ayah1_far_from_timing(self):
        self.refused("للحروف", tw_over={"a1_mms": 9500, "a1_qwa": 9480, "a1_pauseMms": [7660, 9460]})

    def test_no_pause_before_letters(self):
        self.refused("لا سكتةَ", tw_over={"a1_pauseMms": None})

    def test_pause_not_matching(self):
        self.refused("لا توافق", tw_over={"a1_pauseMms": [7660, 8500]})

    def test_wrong_tool(self):
        self.refused("mms_fa+qwa", tw_over={"tool": "mms_fa"})

    def test_wrong_audio(self):
        self.refused("لصوتٍ غير صوت المرشّح", tw_over={"sha256": "ff" * 32})

    def test_wrong_fileref(self):
        self.refused("الشاهدُ الزمنيّ من", tw_over={"fileRef": "https://other/031.mp3"})

    def test_timing_run_not_candidate_run(self):
        self.refused("لم يُحمَّل من تشغيلة المرشّح", run="11111111111")

    def test_written_claim_differs(self):
        cidx, _, m, _ = build()
        bad = copy.deepcopy(cidx["transform"]["openerLetters"]["31"])
        bad["durationMs"] += 1
        self.refused("لا يطابق المحسوب", claim=bad)

    def test_start1_moved(self):
        c = dict(CAND31)
        c[1] = (9300, 17831)
        cl = None
        # ادّعاءٌ محسوبٌ يدويّاً لا يمرّ لأنّ الدالّة نفسها تردّه؛ فيُكتب ادّعاءُ الأصل ويُردّ بالحساب
        self.refused("لا يحرّك", cand31=c, claim=cl or build()[0]["transform"]["openerLetters"]["31"])

    def test_end1_not_start2(self):
        c = dict(CAND31)
        c[1] = (9100, 17000)
        self.refused("ليست بدءَ الثانية", cand31=c)

    def test_duration_out_of_band(self):
        c = {1: (9100, 19831), 2: (19831, 22940), 3: (22940, 28200)}
        m_over = {"a2_mms": 19832, "a2_qwa": 19840}
        cidx, pidx, m, tsrc = build(cand31=c, tw_over=m_over, claim=build()[0]["transform"]["openerLetters"]["31"])
        m["anchors"]["2"] = [[19831, 21193], 0.765, []]
        j = H.judge(cidx, pidx, "c" * 64, {31: m}, dual={}, timing_src=tsrc)
        self.assertFalse(j["ok"])
        self.assertIn("خارج نطاق", j["reason"])

    def test_too_few_peers(self):
        self.refused("لا وسيطَ", peers={2: 1750, 3: 10120}, claim=build()[0]["transform"]["openerLetters"]["31"])

    def test_far_from_reciter_median(self):
        self.refused("وسيط القارئ", peers={2: 5300, 3: 5400, 29: 5500},
                     claim=build()[0]["transform"]["openerLetters"]["31"])

    def test_ctc_anchor_far(self):
        cidx, pidx, m, tsrc = build()
        m["anchors"]["2"] = [[18200, 21193], 0.765, []]
        j = H.judge(cidx, pidx, "c" * 64, {31: m}, dual={}, timing_src=tsrc)
        self.assertFalse(j["ok"])
        self.assertIn("مرساة CTC", j["reason"])

    def test_hafs_and_warsh_refused(self):
        for riw in ("hafs", "warsh"):
            ok, why = H.opener_qalun_evidence(31, riw, 9100, 17831, 9100, tw(riwaya=riw), cmap(), SHA, PEERS)
            self.assertFalse(ok)
            self.assertIn("OPENER_QALUN_RIWAYAT", why)

    def test_other_group_has_no_band(self):
        ok, why = H.opener_qalun_evidence(26, "qalun", 9100, 17831, 9100, tw(surah=26), cmap(), SHA, PEERS)
        self.assertFalse(ok)
        self.assertIn("لا نطاقَ", why)


class Unchanged(unittest.TestCase):
    def test_hafs_opener_constants_untouched(self):
        self.assertEqual(H.OPENER_RIWAYAT, frozenset({"hafs"}))
        self.assertEqual((H.OPENER_DUR_MIN_MS, H.OPENER_DUR_MAX_MS), (1000, 8000))
        self.assertEqual((H.MIN_Q, H.TOL_MS, P.W_AGREE_MS, P.TW_CONS_MS), (0.5, 1500, 300, 150))

    def test_hafs_claim_not_routed_to_qalun(self):
        cidx, pidx, m, tsrc = build()
        cidx["transform"]["openerLetters"]["31"]["version"] = P.OPENER_VERSION
        j = H.judge(cidx, pidx, "c" * 64, {31: m}, dual={}, timing_src=tsrc)
        self.assertFalse(j["ok"])
        self.assertIn("OPENER_RIWAYAT", j["reason"])


class Builder(unittest.TestCase):
    def test_builder_claim_equals_gate(self):
        cidx, pidx, m, tsrc = build()
        ev = P.opener_qalun_claim(cidx, pidx, 31, m, tw())
        self.assertEqual(H._canon(ev), H._canon(cidx["transform"]["openerLetters"]["31"]))

    def test_builder_refuses_bad_timing(self):
        cidx, pidx, m, _ = build()
        with self.assertRaises(SystemExit):
            P.opener_qalun_claim(cidx, pidx, 31, m, tw(a2_qwa=18100))


class TimingSources(unittest.TestCase):
    def test_op_with_inherited_declarations(self):
        load = lambda r, s: tw()                                        # noqa: E731
        for op in ("heard_pin:31", "heard_pin:31|declare_gap:24", "heard_pin:31|declare_gap:4|declare_gap:24"):
            got = H.timing_sources({"transform": {"op": op, "timingWitnessRun": RUN}}, loader=load)
            self.assertEqual(sorted(got), ["31"], op)
            self.assertEqual(got["31"]["run"], RUN)

    def test_op_without_single_pin_ignored(self):
        load = lambda r, s: tw()                                        # noqa: E731
        for op in ("declare_gap:24", "heard_pin:31|heard_pin:2", "heard_pin:31x", ""):
            self.assertEqual(H.timing_sources({"transform": {"op": op, "timingWitnessRun": RUN}}, loader=load), {}, op)


if __name__ == "__main__":
    unittest.main()
