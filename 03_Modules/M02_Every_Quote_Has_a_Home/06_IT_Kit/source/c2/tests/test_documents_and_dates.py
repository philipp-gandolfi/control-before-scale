"""US-English customer documents and B-A0 cases dated for a tenant test."""

from datetime import UTC, date, datetime
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from pypdf import PdfReader
from reportlab.lib.pagesizes import LETTER

from c2.documents import format_date, format_money, format_period, format_time


PROJECT = Path(__file__).resolve().parents[2]


def pdf_text(path: Path) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(path).pages)


class FormatTests(unittest.TestCase):
    def test_money_uses_us_separators_and_the_currency_code(self):
        self.assertEqual(format_money("USD", 437000), "USD 4,370.00")
        self.assertEqual(format_money("USD", 2400000), "USD 24,000.00")
        self.assertEqual(format_money("USD", 5), "USD 0.05")

    def test_dates_follow_ap_style(self):
        self.assertEqual(format_date(date(2026, 12, 15)), "Dec. 15, 2026")
        self.assertEqual(format_date(date(2027, 4, 15)), "April 15, 2027")
        self.assertEqual(format_date(date(2027, 9, 3)), "Sept. 3, 2027")
        self.assertEqual(format_period("2026-12-15", "2026-12-15"), "Dec. 15, 2026")
        self.assertEqual(format_period("2026-12-15", "2026-12-18"), "Dec. 15, 2026 to Dec. 18, 2026")

    def test_times_follow_ap_style_without_zero_minutes(self):
        self.assertEqual(format_time(datetime(2026, 12, 1, 12, tzinfo=UTC)), "noon")
        self.assertEqual(format_time(datetime(2026, 12, 1, 0, tzinfo=UTC)), "midnight")
        self.assertEqual(format_time(datetime(2026, 12, 1, 9, tzinfo=UTC)), "9 a.m.")
        self.assertEqual(format_time(datetime(2026, 12, 1, 16, 40, tzinfo=UTC)), "4:40 p.m.")


class CaseCommandTests(unittest.TestCase):
    def run_cases(self, *extra):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        output = Path(scratch.name) / "cases"
        command = subprocess.run(
            [sys.executable, "-m", "c2", "--output", str(output), *extra], cwd=PROJECT,
            capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(command.returncode, 0, command.stderr)
        return output, json.loads((output / "Model_Evidence.json").read_text(encoding="utf-8"))

    def test_default_run_is_the_recorded_model_day_in_us_english(self):
        output, evidence = self.run_cases()
        self.assertEqual((evidence["model_day"], evidence["catalog_revision"]), ("2026-11-29", "MODEL-CATALOG-3"))
        self.assertEqual([case["scenario"] for case in evidence["examples"]], ["BA0-FIRM", "BA0-BUDGET"])
        firm_pdf = output / "BA0-FIRM" / "01_Customer_Quote.pdf"
        reader = PdfReader(firm_pdf)
        self.assertEqual([round(float(value)) for value in reader.pages[0].mediabox[2:]], [round(v) for v in LETTER])
        text = pdf_text(firm_pdf)
        for expected in ("Firm Quote", "USD 4,370.00", "Edition 1", "Dec. 15, 2026", "Dec. 1, 2026, noon UTC",
                         "Capacity is confirmed at booking."):
            self.assertIn(expected, text)
        budget = pdf_text(output / "BA0-BUDGET" / "01_Customer_Quote.pdf")
        for expected in ("Project Budget Estimate", "USD 24,000.00 to USD 32,000.00", "DATA AS OF", "Oct. 31, 2026",
                         "Duties and crane unloading are not included."):
            self.assertIn(expected, budget)
        listed = (output / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(listed), 4)

    def test_as_of_moves_every_date_and_keeps_prices_and_decisions(self):
        output, evidence = self.run_cases("--as-of", "2026-12-14")
        self.assertEqual((evidence["model_day"], evidence["catalog_revision"]),
                         ("2026-12-14", "MODEL-CATALOG-3-PLUS15D"))
        firm, budget = evidence["examples"]
        self.assertEqual((firm["price_kind"], budget["price_kind"]), ("firm", "budget"))
        self.assertEqual((firm["archive_objects"], budget["archive_objects"]), (1, 1))
        self.assertEqual(firm["met_10_second_target"], False)
        text = pdf_text(output / "BA0-FIRM" / "01_Customer_Quote.pdf")
        self.assertIn("USD 4,370.00", text)
        self.assertIn("Dec. 30, 2026", text)
        self.assertIn("Dec. 16, 2026, noon UTC", text)
        budget_text = pdf_text(output / "BA0-BUDGET" / "01_Customer_Quote.pdf")
        self.assertIn("USD 24,000.00 to USD 32,000.00", budget_text)
        self.assertIn("April 30, 2027", budget_text)
        self.assertIn("Nov. 15, 2026", budget_text)
        snapshot = json.loads((output / "BA0-FIRM" / "02_Internal_Calculation.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["catalog_revision"], "MODEL-CATALOG-3-PLUS15D")
        self.assertEqual(snapshot["calculation"]["amount"], 437000)

    def test_as_of_rejects_text_that_is_not_a_date(self):
        command = subprocess.run(
            [sys.executable, "-m", "c2", "--output", "unused", "--as-of", "next week"], cwd=PROJECT,
            capture_output=True, encoding="utf-8", check=False,
        )
        self.assertNotEqual(command.returncode, 0)
        self.assertFalse((PROJECT / "unused").exists())


if __name__ == "__main__":
    unittest.main()
