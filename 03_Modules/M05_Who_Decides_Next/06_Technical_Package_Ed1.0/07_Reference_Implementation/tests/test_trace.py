"""Traceability: every acceptance case and decision points to a test that exists."""

import ast
import json
import unittest

from tests.helpers import ROOT

from who_decides import canon

TEST_NAMES = set()
for _path in (ROOT / "tests").glob("test_*.py"):
    for _node in ast.walk(ast.parse(_path.read_text(encoding="utf-8"))):
        if isinstance(_node, ast.FunctionDef) and _node.name.startswith("test_"):
            TEST_NAMES.add(_node.name)
        if isinstance(_node, ast.Tuple) and _node.elts and isinstance(_node.elts[0], ast.Constant) \
                and isinstance(_node.elts[0].value, str):
            TEST_NAMES.add("test_" + _node.elts[0].value)

DOC_PROOFS = {"TESTS_RUN.md", "RULE_MUTANTS.md"}


class TestTrace(unittest.TestCase):

    def test_trace_links_resolve(self):
        """D-07: each case lists tests that exist."""
        for case in canon.load("acceptance_cases")["cases"]:
            self.assertTrue(case["tests"], case["id"])
            for name in case["tests"]:
                self.assertIn(name, TEST_NAMES, f"{case['id']} -> {name}")

    def test_case_tests_carry_the_case_id(self):
        for case in canon.load("acceptance_cases")["cases"]:
            for name in case["tests"]:
                self.assertTrue(name.startswith(f"test_{case['id']}_"), name)

    def test_decisions_point_to_proof(self):
        week_zero = {d["id"] for d in canon.load("week_zero")["demos"]}
        for decision in canon.load("decisions")["decisions"]:
            proof = decision["test"]
            self.assertTrue(proof in TEST_NAMES or proof in DOC_PROOFS or proof in week_zero,
                            f"{decision['id']} -> {proof}")

    def test_case_steps_exist(self):
        steps = {s["id"] for s in canon.load("timeline")["steps"]}
        for case in canon.load("acceptance_cases")["cases"]:
            self.assertLessEqual(set(case["model_steps"]), steps, case["id"])

    def test_week_zero_ids_resolve(self):
        week_zero = {d["id"] for d in canon.load("week_zero")["demos"]}
        for case in canon.load("acceptance_cases")["cases"]:
            self.assertLessEqual(set(case["week_zero"]), week_zero, case["id"])
        cases = {c["id"] for c in canon.load("acceptance_cases")["cases"]}
        for gap in canon.load("integration_gaps")["gaps"]:
            self.assertIn(gap["test"], week_zero | cases, gap["id"])

    def test_canon_is_marked_model(self):
        """E-16: the case and the roster say MODEL; nothing names a real customer."""
        case = canon.load("case")
        self.assertIn("MODEL", case["_note"])
        self.assertEqual(case["customer"]["label"], "MODEL")
        for name in ("roster", "people", "timeline", "events", "calendars", "capacity", "arithmetic"):
            self.assertIn("MODEL", canon.load(name)["_note"], name)
        self.assertTrue(case["customer"]["billing_contact"].endswith(".example.org"))

    def test_channel_register_blocks_trigger_email(self):
        """E-13: no workflow trigger writes to a customer in the pilot."""
        blocked = [c for c in canon.load("channels")["channels"] if c["medium"] == "cargowise_trigger_email"]
        self.assertEqual([c["status"] for c in blocked], ["blocked"])

    def test_no_third_party_imports(self):
        """D-01: the package imports only the standard library and itself."""
        allowed = {"__future__", "argparse", "csv", "dataclasses", "datetime", "functools", "io", "json", "os",
                   "pathlib", "re", "sys"}
        for path in (ROOT / "src" / "who_decides").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    names = {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = {node.module.split(".")[0]}
                else:
                    continue
                self.assertLessEqual(names, allowed, f"{path.name}: {names}")

    def test_canon_files_are_valid_json(self):
        for path in (ROOT / "canon").glob("*.json"):
            json.loads(path.read_text(encoding="utf-8"))

    def test_canon_override_and_cache(self):
        import os
        canon.clear_cache()
        os.environ["WD_CANON"] = str(ROOT / "canon")
        try:
            self.assertEqual(canon.canon_dir(), ROOT / "canon")
            self.assertEqual(canon.load("case")["po"], "NL-44821")
        finally:
            del os.environ["WD_CANON"]
            canon.clear_cache()


if __name__ == "__main__":
    unittest.main()
