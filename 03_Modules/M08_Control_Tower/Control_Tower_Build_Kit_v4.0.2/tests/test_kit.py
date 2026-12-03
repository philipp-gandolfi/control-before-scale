"""Tests of the release check, python -m control_tower.kit verify. Run: python -m unittest discover -s tests"""
import hashlib
import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout

from control_tower import __version__
from control_tower.kit import __main__ as cli
from control_tower.kit import verify


def record(root, files):
    lines = ["# Release", "", "| File | Bytes | SHA-256 |", "|---|---:|---|"]
    for rel in files:
        with open(os.path.join(root, *rel.split("/")), "rb") as f:
            data = f.read()
        lines.append(f"| `{rel}` | {len(data):,} | `{hashlib.sha256(data).hexdigest()}` |")
    with open(os.path.join(root, verify.record_name()), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


class Verify(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "data"))
        for rel, text in (("BK00_README.md", "kit\n"), ("data/seed.csv", "a,b\n" * 400)):
            with open(os.path.join(self.root, *rel.split("/")), "w", encoding="utf-8", newline="") as f:
                f.write(text)
        record(self.root, ["BK00_README.md", "data/seed.csv"])

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_cli(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main(["verify", "--root", self.root])
        return code, out.getvalue()

    def test_an_unchanged_kit_passes(self):
        code, text = self.run_cli()
        self.assertEqual(code, 0, text)
        self.assertIn(f"all 2 files match release {__version__}", text)

    def test_a_changed_byte_fails(self):
        with open(os.path.join(self.root, "BK00_README.md"), "w", encoding="utf-8", newline="") as f:
            f.write("kiT\n")
        code, text = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("BK00_README.md differs from the release (SHA-256)", text)

    def test_a_missing_or_shorter_file_fails(self):
        os.remove(os.path.join(self.root, "data", "seed.csv"))
        with open(os.path.join(self.root, "BK00_README.md"), "a", encoding="utf-8", newline="") as f:
            f.write("more\n")
        code, text = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("data/seed.csv is missing", text)
        self.assertIn("BK00_README.md has 9 bytes; the release has 4", text)

    def test_an_extra_file_is_named_but_does_not_fail(self):
        with open(os.path.join(self.root, "BK09_plan_1.txt"), "w", encoding="utf-8") as f:
            f.write("plan\n")
        os.makedirs(os.path.join(self.root, "__pycache__"))
        with open(os.path.join(self.root, "__pycache__", "x.pyc"), "wb") as f:
            f.write(b"\0")
        code, text = self.run_cli()
        self.assertEqual(code, 0, text)
        self.assertIn("not in the release record: BK09_plan_1.txt", text)
        self.assertNotIn("x.pyc", text)

    def test_a_folder_without_its_record_fails(self):
        os.remove(os.path.join(self.root, verify.record_name()))
        code, text = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn(f"{verify.record_name()} is missing", text)


if __name__ == "__main__":
    unittest.main()
