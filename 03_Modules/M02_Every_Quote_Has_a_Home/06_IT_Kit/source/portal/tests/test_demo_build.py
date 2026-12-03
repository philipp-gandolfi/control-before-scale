"""The offline demo replays one recorded run of the prototype through the real web component."""

import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


PROJECT = Path(__file__).resolve().parents[2]


class DemoBuildTests(unittest.TestCase):
    def test_the_recording_covers_both_doors_and_every_kind_of_answer(self):
        with TemporaryDirectory() as scratch:
            output, trace_path = Path(scratch) / "demo", Path(scratch) / "recording.json"
            command = subprocess.run(
                [sys.executable, "build_demo.py", str(output), "--trace", str(trace_path)], cwd=PROJECT,
                capture_output=True, encoding="utf-8", check=False,
            )
            self.assertEqual(command.returncode, 0, command.stderr)
            trace = json.loads(trace_path.read_text(encoding="utf-8"))
            page = (output / "Every_Quote_Demo.html").read_text(encoding="utf-8")
            samples = sorted(path.name for path in (output / "sample_documents").iterdir())

        def answer(door, product, units, pickup="2026-12-15"):
            return next(item for item in trace["quotes"] if item["door"] == door and item["body"]["product"] == product
                        and item["body"]["units"] == units and item["body"]["pickup"] == pickup)

        contract, standard = answer("customer", "HAM-HOU-FCL-PORT", 2), answer("guest", "HAM-HOU-FCL-PORT", 2)
        self.assertEqual((contract["response"]["terms"]["amount"], standard["response"]["terms"]["amount"]), (437000, 447000))
        self.assertEqual(contract["behind"]["archive_steps"][-1], "ARCHIVED_UNPUBLISHED")
        self.assertEqual(contract["behind"]["emails"]["QUOTE"]["state"], "SENT")
        self.assertIn("LEAD", standard["behind"]["emails"])
        door = answer("guest", "HAM-HOU-FCL-DOOR", 1)["response"]
        self.assertEqual((door["state"], door["alternative"]["product"]), ("UNAVAILABLE", "HAM-HOU-FCL-PORT"))
        budget = answer("customer", "RUHR-HOU-PROJECT", 2, "2027-04-15")["response"]["terms"]
        self.assertEqual((budget["kind"], budget["low"], budget["high"]), ("budget", 2400000, 3200000))
        accepts = {trace["accepts"][item["response"]["reference"]]["status"]
                   for item in (contract, standard)}
        self.assertEqual(accepts, {"BOOKED", "ONBOARDING_REQUIRED"})
        self.assertEqual(trace["emails_total"]["ONBOARDING"], 6)
        self.assertTrue(all(door["session"]["token"].startswith("demo-session-") for door in trace["doors"].values()))
        self.assertEqual(samples, [
            "Email_Booking_Confirmed.eml", "Email_Onboarding_Request.eml", "Email_Quote_to_Customer.eml",
            "Email_Sales_Lead.eml", "Firm_Quote_Customer_Contract_Rate.pdf", "Firm_Quote_Guest_Standard_Tariff.pdf",
            "Project_Budget_Range.pdf",
        ])
        embedded = json.loads(re.search(r'id="recording">(.*?)</script>', page, re.S).group(1))
        self.assertEqual(embedded, trace)
        self.assertIn((PROJECT / "web" / "dist" / "eq-quote-form.js").read_text(encoding="utf-8"), page)
        self.assertNotIn("__RECORDING__", page)
        self.assertNotIn("__COMPONENT__", page)


if __name__ == "__main__":
    unittest.main()
