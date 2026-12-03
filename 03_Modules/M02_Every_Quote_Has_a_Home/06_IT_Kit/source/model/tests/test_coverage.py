"""R01: the coverage check finds every missing or expiring rate on the policy legs."""

from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from model.catalog import DATA_DIR, Catalog
from model.coverage import (
    ESCALATION, PRICING_LEAD, coverage_report, load_exceptions, load_legs, top_legs,
)
from model.pareto import load_history


PROJECT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 11, 29, 12, tzinfo=UTC)


def catalog_data() -> dict:
    return json.loads((DATA_DIR / "catalog.json").read_text(encoding="utf-8"))


def rates(data: dict, product: str) -> list[dict]:
    return data["products"][product]["rates"]


def find(data: dict, rate_id: str) -> dict:
    return next(rate for product in data["products"].values() for rate in product["rates"] if rate["id"] == rate_id)


class CoverageTests(unittest.TestCase):
    def report(self, data=None, now=NOW, exceptions=None, **rule):
        catalog = Catalog.model_validate(data or catalog_data())
        register = load_legs(catalog)
        found = {}
        if exceptions is not None:
            with TemporaryDirectory() as folder:
                path = Path(folder) / "exceptions.csv"
                path.write_text("leg,reason,owner,approved_by,expires_on\n" + exceptions, encoding="utf-8")
                found = load_exceptions(register, path)
        return coverage_report(catalog, register, load_history(), found, now, **rule)

    @staticmethod
    def leg(report: dict, code: str) -> dict:
        return next(leg for leg in report["legs"] + report["watch_list"] if leg["leg"] == code)

    def test_scope_is_the_top_share_of_legs_by_bookings_with_ties(self):
        report = self.report()
        self.assertEqual(report["legs_total"], 9)
        self.assertEqual([leg["leg"] for leg in report["legs"]],
                         ["DEST-USHOU-40HC", "ORIGIN-DEHAM-40HC", "SEA-DEHAM-USHOU-40HC"])
        self.assertEqual((report["bookings"], report["bookings_on_policy_legs"]), (3, 2))
        self.assertEqual(report["bookings_on_policy_legs_pct"], "66.67")
        self.assertEqual(report["window"], {"from": "2025-11-30", "through": "2026-11-29"})

    def test_rounding_up_and_ties_at_the_cut_off(self):
        counts = Counter({"A": 5, "B": 3, "C": 3, "D": 1, "E": 0})
        self.assertEqual(top_legs(counts, 9, Decimal("16")), {"A", "B", "C"})
        self.assertEqual(top_legs(counts, 9, Decimal("10")), {"A"})
        self.assertEqual(top_legs(counts, 9, Decimal("100")), {"A", "B", "C", "D"})

    def test_a_booking_on_the_first_day_of_the_window_counts(self):
        day_before = self.report(now=datetime(2026, 11, 28, 12, tzinfo=UTC))
        self.assertIn("BUNDLE-NLRTM-USHOU-40HC", [leg["leg"] for leg in day_before["legs"]])
        self.assertNotIn("BUNDLE-NLRTM-USHOU-40HC", [leg["leg"] for leg in self.report()["legs"]])

    def test_bookings_recorded_after_the_check_are_ignored(self):
        self.assertEqual(self.leg(self.report(), "DELIVERY-USHOU-AREA-40HC")["bookings"], 0)
        later = self.report(now=datetime(2026, 12, 2, 12, tzinfo=UTC))
        self.assertEqual(self.leg(later, "DELIVERY-USHOU-AREA-40HC")["bookings"], 1)

    def test_rates_valid_beyond_the_lead_period_meet_the_rule(self):
        report = self.report(now=datetime(2026, 11, 20, 12, tzinfo=UTC))
        self.assertTrue(report["policy_met"])
        self.assertEqual({leg["status"] for leg in report["legs"]}, {"COVERED"})
        self.assertTrue(all(leg["notify"] == [] for leg in report["legs"]))

    def test_expiring_rates_alert_the_owner_then_the_pricing_lead(self):
        renew = self.leg(self.report(), "DEST-USHOU-40HC")
        self.assertEqual((renew["status"], renew["notify"]), ("RENEW", ["MODEL-HOUSTON-PRICING"]))
        self.assertEqual({check["days_left"] for check in renew["checks"]}, {"7.5"})
        urgent = self.leg(self.report(now=datetime(2026, 12, 2, 12, tzinfo=UTC)), "DEST-USHOU-40HC")
        self.assertEqual((urgent["status"], urgent["notify"]), ("URGENT", ["MODEL-HOUSTON-PRICING", PRICING_LEAD]))
        self.assertIsNone(urgent["escalation"])

    def test_an_expired_rate_is_a_gap_with_escalation(self):
        report = self.report(now=datetime(2026, 12, 7, 12, tzinfo=UTC))
        gap = self.leg(report, "DEST-USHOU-40HC")
        self.assertEqual((gap["status"], gap["escalation"]), ("GAP", ESCALATION))
        self.assertEqual({check["engine_result"] for check in gap["checks"]}, {"RATE_EXPIRED"})
        self.assertFalse(report["policy_met"])

    def test_an_unapproved_rate_never_counts(self):
        data = catalog_data()
        find(data, "DEST-1")["approved"] = False
        gap = self.leg(self.report(data), "DEST-USHOU-40HC")
        port = next(check for check in gap["checks"] if check["product"] == "HAM-HOU-FCL-PORT")
        self.assertEqual((gap["status"], port["engine_result"], port["rates"]), ("GAP", "RATE_NOT_APPROVED", []))

    def test_a_rate_that_starts_after_the_lead_period_is_a_gap(self):
        data = catalog_data()
        for rate_id in ("DEST-1", "DOOR-DEST-1"):
            find(data, rate_id).update(service_from="2026-12-20", quote_until="2027-01-20T00:00:00Z")
        gap = self.leg(self.report(data), "DEST-USHOU-40HC")
        self.assertEqual(gap["status"], "GAP")
        self.assertEqual({check["engine_result"] for check in gap["checks"]}, {"SERVICE_WINDOW_GAP"})

    def test_overlapping_approved_rates_are_a_gap(self):
        data = catalog_data()
        rates(data, "HAM-HOU-FCL-PORT").append({**find(data, "DEST-1"), "id": "DEST-OVERLAP"})
        gap = self.leg(self.report(data), "DEST-USHOU-40HC")
        self.assertIn("OVERLAP_UNRESOLVED", {check["engine_result"] for check in gap["checks"]})
        self.assertEqual(gap["status"], "GAP")

    def test_a_successor_that_starts_the_next_day_extends_coverage(self):
        data = catalog_data()
        for product, rate_id in (("HAM-HOU-FCL-PORT", "DEST-1"), ("HAM-HOU-FCL-DOOR", "DOOR-DEST-1")):
            current = find(data, rate_id)
            current.update(service_to="2026-12-19", quote_until="2026-12-19T00:00:00Z")
            rates(data, product).append({
                **current, "id": f"{rate_id}-NEXT", "service_from": "2026-12-20",
                "service_to": "2027-02-28", "quote_until": "2027-02-01T00:00:00Z",
            })
        checked = datetime(2026, 12, 10, 12, tzinfo=UTC)
        covered = self.leg(self.report(data, now=checked), "DEST-USHOU-40HC")
        self.assertEqual({check["status"] for check in covered["checks"]}, {"COVERED"})
        for rate_id in ("DEST-1-NEXT", "DOOR-DEST-1-NEXT"):
            find(data, rate_id)["service_from"] = "2026-12-22"
        broken = self.leg(self.report(data, now=checked), "DEST-USHOU-40HC")
        self.assertEqual({check["status"] for check in broken["checks"]}, {"RENEW"})

    def test_contract_rates_are_checked_on_their_own(self):
        data = catalog_data()
        find(data, "SEA-A-1")["quote_until"] = "2026-12-03T00:00:00Z"
        sea = self.leg(self.report(data), "SEA-DEHAM-USHOU-40HC")
        statuses = {check["tariff"]: check["status"] for check in sea["checks"] if check["product"] == "HAM-HOU-FCL-PORT"}
        self.assertEqual(statuses, {"STANDARD": "RENEW", "MODEL-ALPHA": "URGENT"})
        self.assertEqual(sea["status"], "URGENT")

    def test_an_approved_exception_holds_alerts_until_it_expires(self):
        active = self.report(exceptions="DEST-USHOU-40HC,Volatile spot market,MODEL-HOUSTON-PRICING,MODEL-PRICING-LEAD,2026-12-31\n")
        leg = self.leg(active, "DEST-USHOU-40HC")
        self.assertEqual((leg["status"], leg["coverage_status"], leg["notify"]), ("EXCEPTION", "RENEW", []))
        self.assertEqual(active["legs_meeting_rule"], 1)
        expired = self.report(exceptions="DEST-USHOU-40HC,Volatile spot market,MODEL-HOUSTON-PRICING,MODEL-PRICING-LEAD,2026-11-28\n")
        self.assertEqual(self.leg(expired, "DEST-USHOU-40HC")["status"], "RENEW")

    def test_blocked_demand_outside_the_scope_is_listed_without_alerts(self):
        watch = self.report()["watch_list"]
        self.assertEqual([leg["leg"] for leg in watch], ["DELIVERY-USHOU-AREA-40HC"])
        self.assertEqual((watch[0]["blocked_inquiries"], watch[0]["status"]), (3, "GAP"))
        self.assertEqual((watch[0]["notify"], watch[0]["escalation"]), ([], None))

    def test_every_charge_needs_exactly_one_leg(self):
        catalog = Catalog.model_validate(catalog_data())
        original = (DATA_DIR / "legs.csv").read_text(encoding="utf-8").splitlines()
        cases = {
            "no leg for": original[:-1],
            "mapped twice": original + [original[1]],
            "conflicting": [
                line.replace("MODEL-OCEAN-PRICING", "MODEL-OTHER") if line.startswith("HAM-HOU-FCL-DOOR,SEA,") else line
                for line in original
            ],
            "not a charge": original + ["MODEL-NONE,SEA,SEA-X,MODEL-OCEAN-PRICING,Unknown"],
        }
        with TemporaryDirectory() as folder:
            for message, lines in cases.items():
                path = Path(folder) / "legs.csv"
                path.write_text("\n".join(lines) + "\n", encoding="utf-8")
                with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                    load_legs(catalog, path)

    def test_the_command_prints_json_and_a_weekly_csv(self):
        def run(*args):
            return subprocess.run([sys.executable, "-m", "model", "coverage", *args], cwd=PROJECT,
                                  capture_output=True, encoding="utf-8", check=False)

        result = run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["legs_in_scope"], 3)
        table = run("--csv")
        lines = table.stdout.splitlines()
        self.assertTrue(lines[0].startswith("checked_at,leg,owner,in_scope"))
        self.assertEqual(len(lines), 1 + 7 + 1)
        self.assertEqual(run("--top-legs-pct", "0").returncode, 2)


if __name__ == "__main__":
    unittest.main()
