#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""خريطةُ السماع من تقرير state-heard (‏`--map-state` · محرّك heard_engine): تُعاد بلا فقدٍ وتُرضي `pin` كما تُرضيه الخريطةُ الكاملة.

    python -m unittest tools/index_qa/test_pin_heard_state_map.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import heard_gate                                                # noqa: E402
from pin_heard import map_from_state_report, pin                 # noqa: E402
from test_pin_heard import HMAP, _idx                            # noqa: E402


def _rep(hmap):
    return {"kind": "heard", "run": "123", "maps": {str(hmap["surah"]): heard_gate.compact_map(hmap)}}


class StateMap(unittest.TestCase):
    def test_roundtrip_is_lossless_for_compact(self):
        back = map_from_state_report(_rep(HMAP), 77)
        self.assertEqual(heard_gate.compact_map(back), heard_gate.compact_map(HMAP))

    def test_pin_accepts_rebuilt_map_like_full_map(self):
        idx = _idx()
        a, _, _ = pin(idx, 77, HMAP, {2: 10000, 3: 40000, 4: 50000})
        b, _, _ = pin(idx, 77, map_from_state_report(_rep(HMAP), 77), {2: 10000, 3: 40000, 4: 50000})
        self.assertEqual(a["entries"], b["entries"])

    def test_rejects_wrong_surah_or_kind_or_missing_sha(self):
        with self.assertRaises(SystemExit):
            map_from_state_report(_rep(HMAP), 78)
        with self.assertRaises(SystemExit):
            map_from_state_report({**_rep(HMAP), "kind": "audio"}, 77)
        rep = _rep(HMAP)
        rep["maps"]["77"]["sha256"] = None
        with self.assertRaises(SystemExit):
            map_from_state_report(rep, 77)

    def test_audio_sha_mismatch_still_rejected_by_pin(self):
        rep = _rep(HMAP)
        rep["maps"]["77"]["sha256"] = "c" * 64
        with self.assertRaises(SystemExit):
            pin(_idx(), 77, map_from_state_report(rep, 77), {2: 10000})


if __name__ == "__main__":
    unittest.main()
