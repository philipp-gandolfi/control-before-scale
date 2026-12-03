import json
from pathlib import Path
import subprocess
import sys
import unittest


PROJECT = Path(__file__).resolve().parents[2]
BASE_QUOTE = [
    "quote", "--org", "MODEL-ALPHA", "--product", "HAM-HOU-FCL-PORT",
    "--pickup", "2026-12-15", "--units", "2",
]


class CommandTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "model", *args], cwd=PROJECT,
            capture_output=True, encoding="utf-8", check=False,
        )

    def test_quote_emits_machine_readable_model_evidence(self):
        command = self.invoke(*BASE_QUOTE)
        self.assertEqual(command.returncode, 0, command.stderr)
        result = json.loads(command.stdout)
        self.assertEqual((result["model"], result["catalog_revision"]), (True, "MODEL-CATALOG-3"))
        self.assertEqual(result["price_in_minor_units"]["amount"], 437000)
        self.assertEqual(result["customer_terms"]["amount"], 437000)
        self.assertNotIn("lines", result["customer_terms"])

    def test_pareto_command_reports_both_windows_and_rate_priorities(self):
        command = self.invoke("pareto", "--as-of", "2026-11-29", "--target", "75")
        self.assertEqual(command.returncode, 0, command.stderr)
        result = json.loads(command.stdout)
        self.assertEqual(result["last_12_months"]["total_requests"], 12)
        self.assertEqual(result["last_90_days"]["total_requests"], 9)
        self.assertEqual(result["last_12_months"]["rate_gap_priorities"][0]["only_recorded_rate_gap"], 2)

    def test_quote_with_invalid_time_zone_has_clear_error(self):
        command = self.invoke(*BASE_QUOTE, "--as-of", "2026-11-29T12:00:00")
        self.assertNotEqual(command.returncode, 0)
        self.assertIn("time zone", command.stderr)
        self.assertEqual(command.stdout, "")
