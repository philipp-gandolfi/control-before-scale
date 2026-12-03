"""Checks for the two modes of the delivered package verifier."""

from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


VERIFIER = Path(__file__).resolve().parents[1] / "verify_package.py"


class PackageVerificationTests(unittest.TestCase):
    def setUp(self):
        fixture = TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name)
        self.script = self.root / "06_IT_Kit" / "verify_package.py"
        self.script.parent.mkdir()
        shutil.copyfile(VERIFIER, self.script)
        first = self.root / "00_Start_Here.txt"
        second = self.root / "01_Leadership_Brief.txt"
        first.write_bytes(b"Start here\n")
        second.write_bytes(b"Leadership\n")
        files = (first, second, self.script)
        (self.root / "SHA256SUMS.txt").write_text(
            "".join(f"{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(self.root).as_posix()}\n"
                    for path in files),
            encoding="utf-8",
        )

    def run_verifier(self, *args):
        return subprocess.run(
            [sys.executable, str(self.script), *args], cwd=self.root, capture_output=True, text=True,
        )

    def assert_passes(self, *args):
        result = self.run_verifier(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Verified 3 delivered files.", result.stdout)

    def test_fresh_release_passes_in_both_modes(self):
        self.assert_passes()
        self.assert_passes("--complete")

    def test_additional_work_files_only_fail_complete_mode(self):
        for relative in ("QA_Probe.txt", "06_IT_Kit/source/.venv/pyvenv.cfg"):
            with self.subTest(relative=relative):
                extra = self.root / relative
                extra.parent.mkdir(parents=True, exist_ok=True)
                extra.write_bytes(b"Local working copy\n")
                self.assert_passes()
                result = self.run_verifier("--complete")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Unexpected files in the fresh delivery", result.stderr)
                self.assertIn(relative, result.stderr)
                extra.unlink()

    def test_changed_bytes_fail_in_both_modes(self):
        (self.root / "00_Start_Here.txt").write_bytes(b"start here\n")
        for flags in ((), ("--complete",)):
            with self.subTest(flags=flags):
                result = self.run_verifier(*flags)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Checksum mismatch: 00_Start_Here.txt", result.stderr)

    def test_missing_file_fails_in_both_modes(self):
        (self.root / "01_Leadership_Brief.txt").unlink()
        for flags in ((), ("--complete",)):
            with self.subTest(flags=flags):
                result = self.run_verifier(*flags)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("01_Leadership_Brief.txt", result.stderr)
