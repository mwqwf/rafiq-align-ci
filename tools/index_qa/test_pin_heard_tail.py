#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""توريثُ إعلان الذيل المبتور في `pin_heard` (‏akri_qalun.d40230b1 · 2026-12-14).

    python -m unittest tools/index_qa/test_pin_heard_tail.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "alignment_v3"))

import pin_heard                                                 # noqa: E402
import promote                                                   # noqa: E402
from test_stage_transform_tail import DECL, S, _parent           # noqa: E402


def _pinned(parent, op="heard_pin:107|declare_gap:4"):
    import copy
    out = copy.deepcopy(parent)
    out["transform"] = {"op": op, "truncatedTail": copy.deepcopy(parent["transform"]["truncatedTail"])}
    return out


class PinTail(unittest.TestCase):
    def test_lost_tail_declaration_restored(self):
        p = _parent()
        out = _pinned(p)
        self.assertFalse(promote.declared_truncated_tail(out, S)[0])
        self.assertEqual(pin_heard.preserve_tail_declarations(p, out), [S])
        ok, why = promote.declared_truncated_tail(out, S)
        self.assertTrue(ok, why)
        self.assertEqual(out["transform"]["op"], "heard_pin:107|declare_gap:4,24")
        self.assertEqual(out["transform"]["declarations"][str(S)], DECL)

    def test_undeclared_parent_not_carried(self):
        p = _parent()
        p["transform"]["op"] = "drop_surah:10"
        out = _pinned(p)
        self.assertEqual(pin_heard.preserve_tail_declarations(p, out), [])
        self.assertFalse(promote.declared_truncated_tail(out, S)[0])

    def test_already_declared_unchanged(self):
        p = _parent()
        out = _pinned(p, "heard_pin:107|declare_gap:4,24")
        out["transform"]["declarations"] = {str(S): dict(DECL)}
        self.assertEqual(pin_heard.preserve_tail_declarations(p, out), [])
        self.assertEqual(out["transform"]["op"], "heard_pin:107|declare_gap:4,24")


if __name__ == "__main__":
    unittest.main()
