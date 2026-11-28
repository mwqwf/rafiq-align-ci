#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختباراتُ استثناء المالك لعدّ count55: المروش وحده، والانحرافُ 60ث يبقى، والقاعدةُ العامّة لا تتغيّر.

    python -m pytest -q tools/index_qa/test_owner_count_exceptions.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_count_exceptions as X                                   # noqa: E402

MAROUSH = "timings/qalun/maroush_qalun.jz"


class Exceptions(unittest.TestCase):
    def test_file_loads_only_maroush(self):
        ex = X.load()
        self.assertEqual(list(ex), [MAROUSH])
        self.assertEqual(ex[MAROUSH]["owner_decision"], "t19u")
        self.assertEqual(len(ex[MAROUSH]["declared_drop_surahs"]), 53)

    def test_maroush_counts_at_61_maps(self):
        ok, why = X.counts(MAROUSH, 61, 19)
        self.assertTrue(ok)
        self.assertIn("t19u", why)

    def test_maroush_below_floor_refused(self):
        self.assertFalse(X.counts(MAROUSH, 60, 19)[0])

    def test_drift_check_kept_for_maroush(self):
        self.assertFalse(X.counts(MAROUSH, 61, 61)[0])
        self.assertTrue(X.counts(MAROUSH, 61, 60)[0])

    def test_other_reciter_unchanged(self):
        self.assertFalse(X.counts("timings/hafs/akri.jz", 61, 5)[0])
        self.assertFalse(X.counts("timings/hafs/akri.jz", 99, 5)[0])
        self.assertTrue(X.counts("timings/hafs/akri.jz", 100, 5)[0])
        self.assertFalse(X.counts("timings/hafs/akri.jz", 100, 61)[0])

    def test_global_rule_constant(self):
        self.assertEqual((X.GLOBAL_MIN_MAPS, X.DRIFT_S), (100, 60))

    def _bad(self, **kw):
        row = {**X.load()[MAROUSH], **kw}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            p.write_text(json.dumps([row]), encoding="utf-8")
            with self.assertRaises(SystemExit):
                X.load(p)

    def test_invalid_rows_refused(self):
        self._bad(owner_decision="")
        self._bad(waives="drift")
        self._bad(max_drift_s=120)
        self._bad(min_maps_floor=100)
        self._bad(declared_drop_surahs=[])


if __name__ == "__main__":
    unittest.main()
