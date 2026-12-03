"""The command line: replay, export, schemas and the roster check."""

import io
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT

from who_decides import canon
from who_decides.cli import main, read_roster
from who_decides.export import build_files


def run(*argv):
    out = io.StringIO()
    code = main(list(argv), out=out)
    return code, out.getvalue()


class TestCli(unittest.TestCase):

    def test_replay_prints_every_step(self):
        code, text = run("replay")
        self.assertEqual(code, 0)
        self.assertEqual(len(text.strip().splitlines()), 42)
        self.assertNotIn("expected", text)

    def test_export_and_schemas(self):
        with tempfile.TemporaryDirectory() as folder:
            code, text = run("export", str(Path(folder) / "files"))
            self.assertEqual((code, len(text.split())), (0, 17))
            code, text = run("schemas", str(Path(folder) / "schemas"))
            self.assertEqual(code, 0)
            self.assertIn("handover.v1.schema.json", text)

    def test_model_roster_checks_clean(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Roster_MODEL.csv"
            path.write_bytes(build_files()["Roster_MODEL.csv"])
            code, text = run("check-roster", str(path), "--today", "2027-01-04")
            self.assertEqual(code, 0)
            self.assertIn("0 finding(s)", text)

    def test_blank_roster_reports_findings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Roster_Blank.csv"
            path.write_bytes(build_files()["Roster_Blank.csv"])
            code, text = run("check-roster", str(path))
            self.assertEqual(code, 1)
            self.assertIn("PRIMARY_MISSING", text)
            self.assertEqual(len(read_roster(path)), len(canon.load("roster")["mandates"]))

    def test_read_roster_tolerates_missing_columns(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "partial.csv"
            path.write_text("Mandate,Scope\nSHIPMENT_OWNER,desk:HOU-01\n", encoding="utf-8")
            self.assertEqual(read_roster(path)[0]["primary"], "")

    def test_package_entry_point_imports(self):
        import importlib
        module = importlib.import_module("who_decides.__main__")
        self.assertIs(module.main, main)
        self.assertTrue((ROOT / "src" / "who_decides" / "__main__.py").exists())


if __name__ == "__main__":
    unittest.main()
