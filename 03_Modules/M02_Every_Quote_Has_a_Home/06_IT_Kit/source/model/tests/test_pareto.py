import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError

from model.pareto import Observation, demand_report, load_history


AS_OF = date(2026, 11, 29)
TARGET = Decimal("80")
PORT = "HAM-HOU-FCL-PORT"
DOOR = "HAM-HOU-FCL-DOOR"
RTM = "RTM-HOU-FCL-PORT"


class ParetoTests(unittest.TestCase):
    def setUp(self):
        self.history = load_history()

    def report(self, rows=None, target=TARGET, as_of=AS_OF):
        return demand_report(self.history if rows is None else rows, as_of, target)

    def delivery_gap(self):
        return next(row for row in self.history if row.request_id == "REQ-007" and row.revision == 1)

    def outage(self, gap, *, revision=2, product=DOOR, channel="portal"):
        return gap.model_copy(update={
            "revision": revision, "recorded_on": date(2026, 11, 4), "product": product,
            "channel": channel, "outcome": "unassessed", "failure": "TECHNICAL_OUTAGE",
            "rate_gaps": (),
        })

    def test_windows_and_recent_trend_use_unique_eligible_families(self):
        report = self.report()
        year, recent = report["last_12_months"], report["last_90_days"]
        self.assertEqual((year["from"], year["through"], year["total_requests"]), ("2025-11-30", "2026-11-29", 12))
        self.assertEqual((recent["from"], recent["total_requests"]), ("2026-09-01", 9))
        self.assertEqual([row["requests"] for row in year["ranking"]], [6, 3, 2, 1])
        self.assertEqual([row["cumulative_pct"] for row in year["ranking"]], ["50.00", "75.00", "91.67", "100.00"])

    def test_lost_and_unanswered_demand_is_visible_and_not_assumed_to_be_rate_gaps(self):
        first = self.report()["last_90_days"]["ranking"][0]
        self.assertEqual((first["product"], first["requests"], first["firm"]), (PORT, 4, 3))
        self.assertEqual((first["lost"], first["unanswered"], first["booked"]), (1, 1, 1))
        self.assertEqual(first["requests_with_rate_gaps"], 0)

    def test_alternative_scope_does_not_reassign_demand_or_erase_original_gap(self):
        one_family = [row for row in self.history if row.request_id == "REQ-007"]
        for moment, expected_variants, expected_gaps in (
            (date(2026, 11, 2), 0, 1), (AS_OF, 1, 1), (date(2026, 12, 2), 1, 0)
        ):
            with self.subTest(moment=moment):
                window = self.report(one_family, as_of=moment)["last_12_months"]
                self.assertEqual((window["total_requests"], window["ranking"][0]["product"]), (1, DOOR))
                self.assertEqual(len(window["offered_variants"]), expected_variants)
                self.assertEqual(window["ranking"][0]["requests_with_rate_gaps"], expected_gaps)

    def test_capture_gap_is_visible_in_the_report_and_each_group(self):
        window = self.report()["last_90_days"]
        self.assertEqual(window["capture_gap"], "unknown")
        self.assertTrue(all(row["capture_gap"] == "unknown" for row in window["ranking"]))

    def test_technical_outage_does_not_prioritize_tariff_maintenance(self):
        report = self.report()["last_90_days"]
        group = report["ranking"][0]
        no_failure = [row.model_copy(update={"failure": None}) for row in self.history]
        self.assertEqual(group["technical_outages"], 1)
        self.assertEqual(report["rate_gap_priorities"], self.report(no_failure)["last_90_days"]["rate_gap_priorities"])

    def test_outage_before_or_after_price_decision_keeps_gap_and_outage_visible(self):
        gap = self.delivery_gap()
        for rows in (
            [gap, self.outage(gap)],
            [self.outage(gap, revision=1), gap.model_copy(update={"revision": 2, "recorded_on": date(2026, 11, 5)})],
        ):
            with self.subTest(revisions=[(row.revision, row.failure) for row in rows]):
                window = self.report(rows)["last_90_days"]
                self.assertEqual(window["total_requests"], 1)
                self.assertEqual(window["ranking"][0]["technical_outages"], 1)
                self.assertEqual(window["rate_gap_priorities"], [{
                    "product": DOOR, "charge": "DELIVERY", "blocked_requests": 1,
                    "only_recorded_rate_gap": 1,
                }])

    def test_outage_in_alternative_scope_counts_in_original_demand_group(self):
        gap = self.delivery_gap()
        window = self.report([gap, self.outage(gap, product=PORT)])["last_90_days"]
        self.assertEqual(window["total_requests"], 1)
        self.assertEqual(window["offered_variants"], [])
        self.assertEqual(
            [(row["product"], row["technical_outages"], row["requests_with_rate_gaps"]) for row in window["ranking"]],
            [(DOOR, 1, 1)],
        )

    def test_later_outage_does_not_change_priority_across_families(self):
        gap = self.delivery_gap()
        other = gap.model_copy(update={
            "organization": "MODEL-BETA", "request_id": "REQ-B", "original_product": RTM,
            "product": RTM, "rate_gaps": ("BUNDLE",),
        })
        initial = self.report([gap, other])["last_90_days"]["rate_gap_priorities"]
        self.assertEqual([(row["product"], row["charge"]) for row in initial], [(DOOR, "DELIVERY"), (RTM, "BUNDLE")])
        with_outage = self.report([gap, other, self.outage(gap)])["last_90_days"]
        self.assertEqual(with_outage["rate_gap_priorities"], initial)
        self.assertEqual(with_outage["ranking"][0]["technical_outages"], 1)

    def test_new_firm_decision_clears_old_gap_and_keeps_any_outage_in_history(self):
        gap = self.delivery_gap()
        resolved = gap.model_copy(update={
            "revision": 3, "recorded_on": date(2026, 11, 5), "outcome": "firm", "rate_gaps": (),
        })
        for updates, outages in (([], 0), ([self.outage(gap)], 1)):
            with self.subTest(outages=outages):
                window = self.report([gap, *updates, resolved])["last_90_days"]
                self.assertEqual(window["rate_gap_priorities"], [])
                self.assertEqual(window["ranking"][0]["firm"], 1)
                self.assertEqual(window["ranking"][0]["technical_outages"], outages)

    def test_future_outages_wait_for_the_cutoff_date_and_copies_count_one_family(self):
        gap = self.delivery_gap()
        events = [gap, self.outage(gap), self.outage(gap, channel="email"), self.outage(gap, revision=3)]
        for as_of, count in ((date(2026, 11, 3), 0), (date(2026, 11, 4), 1)):
            with self.subTest(as_of=as_of):
                window = self.report(events, as_of=as_of)["last_90_days"]
                self.assertEqual(window["ranking"][0]["technical_outages"], count)
                self.assertEqual(window["ranking"][0]["requests_with_rate_gaps"], 1)

    def test_status_update_without_price_decision_preserves_existing_assessment(self):
        gap = self.delivery_gap()
        status = gap.model_copy(update={
            "revision": 2, "recorded_on": date(2026, 11, 4), "status": "lost",
            "outcome": "unassessed", "rate_gaps": (),
        })
        row = self.report([gap, status])["last_90_days"]["ranking"][0]
        self.assertEqual((row["lost"], row["unavailable"], row["requests_with_rate_gaps"]), (1, 1, 1))

    def test_grouping_requires_company_and_request_reference(self):
        row = self.history[0]
        same_reference = row.model_copy(update={"organization": "MODEL-BETA"})
        result = self.report([row, same_reference])["last_12_months"]
        self.assertEqual(result["total_requests"], 2)

    def test_cross_channel_copies_count_once_regardless_of_input_order(self):
        copies = [row for row in self.history if row.request_id == "REQ-001"]
        initial = self.report(copies)
        self.assertEqual(initial, self.report(list(reversed(copies))))
        self.assertEqual(initial["last_12_months"]["total_requests"], 1)

    def test_conflicting_copies_require_source_cleanup(self):
        row = self.history[0]
        changed = row.model_copy(update={"product": DOOR, "channel": "email"})
        with self.assertRaisesRegex(ValueError, "Conflicting copies"):
            self.report([row, changed])

    def test_conflicting_original_dates_between_revisions_require_source_cleanup(self):
        row = self.history[0]
        changed = row.model_copy(update={"revision": 2, "requested_on": date(2026, 10, 7)})
        with self.assertRaisesRegex(ValueError, "Conflicting inquiry data"):
            self.report([row, changed])

    def test_conflicting_original_scope_between_revisions_requires_source_cleanup(self):
        row = self.history[0]
        changed = row.model_copy(update={"revision": 2, "original_product": DOOR})
        with self.assertRaisesRegex(ValueError, "Conflicting inquiry data"):
            self.report([row, changed])

    def test_rate_gap_priorities_show_multi_charge_failures_without_double_counting_requests(self):
        report = self.report()["last_12_months"]
        second = report["ranking"][1]
        self.assertEqual((second["product"], second["requests_with_rate_gaps"]), (DOOR, 3))
        self.assertEqual(report["rate_gap_priorities"], [
            {"product": DOOR, "charge": "DELIVERY", "blocked_requests": 3, "only_recorded_rate_gap": 2},
            {"product": DOOR, "charge": "DESTINATION", "blocked_requests": 1, "only_recorded_rate_gap": 0},
        ])

    def test_priority_threshold_uses_exact_share_and_includes_ties(self):
        report = self.report(target=Decimal("75"))
        self.assertEqual([r["care_priority"] for r in report["last_12_months"]["ranking"]], [True, True, False, False])
        self.assertEqual([r["care_priority"] for r in self.report()["last_90_days"]["ranking"]], [True, True, True, True])

    def test_empty_history_and_bad_threshold(self):
        self.assertEqual(self.report([])["last_12_months"]["ranking"], [])
        for target in ("0", "100.01", "NaN"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                self.report(target=Decimal(target))

    def test_csv_observation_validates_rated_gap_and_reports_line_number(self):
        row = self.history[0].model_dump()
        with self.assertRaises(ValidationError):
            Observation.model_validate({**row, "rate_gaps": ("DELIVERY",)})
        with TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.csv"
            original = (Path(__file__).parents[1] / "data" / "inquiries.csv").read_text(encoding="utf-8")
            lines = original.splitlines()
            bad_row = lines[1].replace(",open,unassessed,,", ",open,unassessed,,DELIVERY")
            path.write_text(f"{lines[0]}\n{bad_row}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 2"):
                load_history(path)
