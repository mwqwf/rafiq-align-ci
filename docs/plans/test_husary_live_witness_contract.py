"""Reproduce map self-consistency without changing the production gate.
Run: python3 docs/plans/test_husary_live_witness_contract.py
"""
import ast
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
NAMES = {
    "tools/index_qa/heard_gate.py": {
        "TOL_MS", "MIN_Q", "REPEAT_SIM", "REPEAT_NEAR_MS", "genuine_repeat", "surah_rows"
    },
    "tools/index_qa/pin_heard.py": {"REPO", "WITNESS_WORKFLOW", "witness_run_error"},
}


def load_selected(path, wanted):
    """Load unchanged, pure production definitions without service credentials."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    picks, picked = [], set()
    for stmt in tree.body:
        name = None
        if isinstance(stmt, ast.FunctionDef):
            name = stmt.name
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            name = stmt.targets[0].id
        if name in wanted:
            picks.append(stmt)
            picked.add(name)
    if picked != wanted:
        raise AssertionError(f"production definitions changed: {wanted - picked}")
    import re
    namespace = {"re": re}
    exec(compile(ast.Module(body=picks, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


class LiveWitnessContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.heard, cls.pin = [load_selected(ROOT / path, names) for path, names in NAMES.items()]

    def test_correlated_map_accepts_its_wrong_live_starts_not_safe_correction(self):
        # Exact entries/anchors from the indexed report 47281267283, retrieved at live 90261561.
        rows = {
            "2:114": (3355275, 3399320, [[3355275, 3439231], .839, [[3399405, 3436289, .821]]]),
            "18:107": (2483914, 2497140, [[2483914, 2508590], 1.,
                                         [[2483914, 2495341, .911], [2498063, 2508230, .933]]]),
            "39:10": (411073, 414160, [[411073, 453762], .772, [[416637, 453762, .75]]]),
        }
        for aid, (published, correction, anchor) in rows.items():
            ayah = int(aid.split(":")[1])
            m = {"anchors": {str(ayah): anchor}}
            with self.subTest(ayah=aid):
                self.assertEqual(self.heard["surah_rows"]({ayah: published}, m)[0]["status"], "ok")
                self.assertEqual(self.heard["surah_rows"]({ayah: correction}, m)[0]["status"], "dev")

    def test_verified_job_status_does_not_authorize_diagnostic_witness(self):
        fixture = json.loads((Path(__file__).with_name("2026-12-04-husary-witness-provenance.json")).read_text())
        for entry in fixture["runs"]:
            with self.subTest(run=entry["id"]):
                failure = self.pin["witness_run_error"](entry["id"], entry)
                if entry["kind"] == "canonical_path_without_retained_output":
                    self.assertIsNone(failure)
                    self.assertEqual(entry["artifacts"], [])
                    self.assertFalse(entry["archived"])
                else:
                    self.assertIsNotNone(failure)


if __name__ == "__main__":
    unittest.main()
