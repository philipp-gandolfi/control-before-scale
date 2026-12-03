from copy import deepcopy
from datetime import datetime
import unittest

from model.catalog import Catalog, load_catalog
from model.pricing import MODEL_NOW, QuoteRequest, calculate


ALPHA = "MODEL-ALPHA"
DOOR = "HAM-HOU-FCL-DOOR"
PORT = "HAM-HOU-FCL-PORT"
PROJECT = "RUHR-HOU-PROJECT"
SINGLE_CHARGE = "RTM-HOU-FCL-PORT"
FX = {
    "id": "FX-REV-2", "source": "MODEL-FINANCE",
    "from_currency": "EUR", "to_currency": "USD", "factor": "1.0800",
    "valid_from": "2026-11-29T00:00:00Z", "valid_until": "2026-11-30T00:00:00Z",
}


class GrokReviewTests(unittest.TestCase):
    def setUp(self):
        self.data = load_catalog().model_dump(mode="json")

    def quote(self, product, *, pickup="2026-12-15", service_end=None, now=MODEL_NOW, org=ALPHA, units=1):
        return calculate(
            Catalog.model_validate(self.data), org,
            QuoteRequest(product=product, pickup=pickup, service_end=service_end, units=units),
            now,
        )

    def door_with_budget(self):
        product = self.data["products"][DOOR]
        product["budget"] = {
            **deepcopy(self.data["products"][PROJECT]["budget"]),
            "id": "BUDGET-DOOR-V1", "low": 240000, "high": 310000,
            "allowed_gaps": ["COVERAGE_GAP_ONCARRIAGE"],
        }
        return product

    def foreign_costs(self):
        product = self.data["products"][SINGLE_CHARGE]
        base = product["rates"][0]
        base.update(cost=200000, cost_currency="EUR", sell=250000)
        product["required_charges"].append("SURCHARGE")
        product["rates"].append({
            **base, "id": "RTM-SURCHARGE-1", "charge": "SURCHARGE",
            "cost": 5000, "sell": 0,
        })
        self.data["margin_rule"] = {"id": "MARGIN-ABS-300", "min_amount": 30000, "min_bps": 0}
        return product

    def test_mx_01_exact_absolute_margin_keeps_costs_in_internal_result(self):
        row = self.data["products"][SINGLE_CHARGE]["rates"][0]
        row.update(cost=180000, sell=210000)
        self.data["margin_rule"] = {"id": "MARGIN-ABS-300", "min_amount": 30000, "min_bps": 0}
        result = self.quote(SINGLE_CHARGE, pickup="2026-12-08", service_end="2026-12-10")
        self.assertEqual((result.kind, result.amount, result.margin_amount), ("firm", 210000, 30000))
        self.assertEqual(result.snapshot()["lines"][0]["cost"]["original"], 180000)
        customer = result.customer_terms()
        self.assertEqual(customer["amount"], 210000)
        self.assertFalse({"margin_amount", "margin_rule_id", "lines", "source_ids"} & customer.keys())

    def test_mx_02_only_evidenced_gap_allows_budget_in_original_scope(self):
        self.door_with_budget()
        result = self.quote(DOOR)
        self.assertEqual(
            (result.kind, result.reason, result.low, result.high),
            ("budget", "COVERAGE_GAP_ONCARRIAGE", 240000, 310000),
        )
        self.assertEqual(result.customer_terms()["data_as_of"], "2026-10-31")
        self.assertIn("destination delivery", result.customer_terms()["included_scope"])
        self.assertIn("Duties", result.customer_terms()["exclusions"])
        self.assertIsNone(result.accept_by)
        self.assertEqual(result.alternative_product, PORT)

    def test_mx_02_unapproved_method_and_unknown_organization_return_no_offer(self):
        self.door_with_budget()["budget"]["approved"] = False
        self.assertEqual(self.quote(DOOR).kind, "unavailable")
        with self.assertRaisesRegex(ValueError, "model organization"):
            self.quote(DOOR, org="UNKNOWN")

    def test_mx_02_unresolved_overlap_stops_both_price_kinds(self):
        product = self.door_with_budget()
        rate = {
            **product["rates"][0], "charge": "DELIVERY", "cost": 52000, "sell": 61000,
        }
        product["rates"] += [
            {**rate, "id": "DELIVERY-1"}, {**rate, "id": "DELIVERY-2", "sell": 64000},
        ]
        result = self.quote(DOOR)
        self.assertEqual((result.kind, result.reason, result.low), ("unavailable", "OVERLAP_UNRESOLVED", None))

    def test_mx_02_missing_fx_on_another_charge_blocks_budget(self):
        product = self.door_with_budget()
        product["rates"][0]["cost_currency"] = "EUR"
        result = self.quote(DOOR)
        self.assertEqual((result.kind, result.reason), ("unavailable", "FX_MISSING"))
        self.assertEqual({issue.reason for issue in result.rate_issues}, {"FX_MISSING", "COVERAGE_GAP_ONCARRIAGE"})

    def test_approved_budget_method_must_explicitly_cover_reason(self):
        product = self.door_with_budget()
        product["budget"]["allowed_gaps"] = ["COVERAGE_GAP"]
        result = self.quote(DOOR)
        self.assertEqual((result.kind, result.reason), ("unavailable", "COVERAGE_GAP_ONCARRIAGE"))

    def test_budget_rejection_reports_disallowed_gap_rather_than_an_allowed_one(self):
        self.data["products"][PROJECT]["budget"]["allowed_gaps"] = ["COVERAGE_GAP"]
        result = self.quote(PROJECT, pickup="2027-04-15")
        self.assertEqual((result.kind, result.reason, result.low), ("unavailable", "COVERAGE_GAP_ONCARRIAGE", None))

    def test_budget_rejection_reports_stale_method_in_product_timezone(self):
        product = self.data["products"][PROJECT]
        now = datetime.fromisoformat("2027-01-31T23:00:00Z")
        stale = self.quote(PROJECT, pickup="2027-04-15", now=now)
        self.assertEqual((stale.kind, stale.reason, stale.low), ("unavailable", "BUDGET_METHOD_NOT_CURRENT", None))
        product["pickup_zone"] = "America/Chicago"
        for instant in (now, MODEL_NOW):
            result = self.quote(PROJECT, pickup="2027-04-15", now=instant)
            self.assertEqual((result.kind, result.low, result.high), ("budget", 1200000, 1600000))

    def test_partial_tariff_window_cannot_give_a_firm_price(self):
        result = self.quote(SINGLE_CHARGE, pickup="2027-01-31", service_end="2027-02-02")
        self.assertEqual((result.kind, result.reason), ("unavailable", "SERVICE_WINDOW_GAP"))

    def test_overlap_inside_request_interval_is_checked_at_runtime(self):
        product = self.data["products"][SINGLE_CHARGE]
        row = product["rates"][0]
        product["rates"].append({**row, "id": "RTM-2", "service_from": "2026-12-16"})
        result = self.quote(SINGLE_CHARGE, service_end="2026-12-18")
        self.assertEqual((result.kind, result.reason), ("unavailable", "OVERLAP_UNRESOLVED"))

    def test_adjacent_rate_intervals_are_not_combined_into_one_full_rate(self):
        product = self.data["products"][SINGLE_CHARGE]
        row = product["rates"][0]
        row["service_to"] = "2026-12-10"
        product["rates"].append({
            **row, "id": "RTM-2", "service_from": "2026-12-11", "service_to": "2027-01-31",
        })
        result = self.quote(SINGLE_CHARGE, pickup="2026-12-08", service_end="2026-12-12")
        self.assertEqual((result.kind, result.reason), ("unavailable", "SERVICE_WINDOW_GAP"))

    def test_pickup_zone_and_tariff_service_date_are_explicit(self):
        product = self.data["products"][SINGLE_CHARGE]
        product["pickup_zone"] = "America/Chicago"
        result = self.quote(
            SINGLE_CHARGE, pickup="2026-11-30",
            now=datetime.fromisoformat("2026-12-01T00:30:00Z"),
        )
        self.assertEqual((result.kind, result.reason), ("unavailable", "OUTSIDE_PRODUCT_PROFILE"))

    def test_review_fx_values_and_margin_threshold(self):
        product = self.foreign_costs()
        self.data["fx_rates"] = [FX]
        low = self.quote(SINGLE_CHARGE)
        self.assertEqual((low.kind, low.reason, low.margin_amount), ("unavailable", "MARGIN_BELOW_MIN", 28600))
        self.assertEqual(sum(line.cost.output for line in low.lines), 221400)
        product["rates"][0]["sell"] = 251400
        edge = self.quote(SINGLE_CHARGE)
        self.assertEqual((edge.kind, edge.amount, edge.margin_amount), ("firm", 251400, 30000))
        self.assertEqual(edge.lines[0].cost.fx_revision, "FX-REV-2")
        self.data["fx_rates"] = []
        missing = self.quote(SINGLE_CHARGE)
        self.assertEqual((missing.kind, missing.reason), ("unavailable", "FX_MISSING"))

    def test_rounding_uses_half_up_per_line_then_sums(self):
        product = self.foreign_costs()
        product["rates"][0]["cost"] = 1
        product["rates"][1]["cost"] = 5
        self.data["fx_rates"] = [{**FX, "factor": "0.5"}]
        result = self.quote(SINGLE_CHARGE)
        self.assertEqual([line.cost.output for line in result.lines], [1, 3])
        self.assertEqual(result.margin_amount, 249996)

    def test_unit_price_is_rounded_before_multiplying_quantity(self):
        row = self.data["products"][SINGLE_CHARGE]["rates"][0]
        row.update(cost=1, cost_currency="EUR", sell=100)
        self.data["fx_rates"] = [{**FX, "factor": "0.5"}]
        result = self.quote(SINGLE_CHARGE, units=3)
        self.assertEqual((result.kind, result.amount, result.margin_amount), ("firm", 300, 297))
        self.assertEqual(result.lines[0].cost.output, 1)

    def test_zero_price_and_zero_cost_meet_both_zero_margin_minima(self):
        rates = self.data["products"][PORT]["rates"]
        for row in rates:
            row.update(cost=0, sell=0)
        self.data["margin_rule"] = {"id": "MARGIN-ZERO", "min_amount": 0, "min_bps": 0}
        result = self.quote(PORT)
        self.assertEqual((result.kind, result.reason, result.amount, result.margin_amount), ("firm", "APPROVED_RATES", 0, 0))
        next(row for row in rates if row["charge"] == "ORIGIN")["cost"] = 1
        result = self.quote(PORT)
        self.assertEqual((result.kind, result.reason, result.amount, result.margin_amount), ("unavailable", "MARGIN_BELOW_MIN", None, -1))

    def test_positive_percentage_at_zero_sales_has_no_defined_margin_rate(self):
        self.data["products"][SINGLE_CHARGE]["rates"][0].update(cost=0, sell=0)
        result = self.quote(SINGLE_CHARGE)
        self.assertEqual((result.kind, result.reason, result.margin_amount), ("unavailable", "MARGIN_RATE_UNDEFINED", 0))

    def test_fx_uses_successor_on_exclusive_end_of_previous_rate(self):
        row = self.data["products"][SINGLE_CHARGE]["rates"][0]
        row.update(cost_currency="EUR", quote_until="2027-02-01T00:00:00Z")
        boundary = "2026-12-15T00:00:00Z"
        self.data["fx_rates"] = [
            {**FX, "valid_until": boundary},
            {**FX, "id": "FX-REV-3", "factor": "1.1000", "valid_from": boundary, "valid_until": "2027-01-01T00:00:00Z"},
        ]
        for at, revision, cost in (("2026-12-14T23:59:59Z", "FX-REV-2", 170100), (boundary, "FX-REV-3", 173250)):
            with self.subTest(at=at):
                result = self.quote(SINGLE_CHARGE, pickup="2026-12-20", now=datetime.fromisoformat(at))
                self.assertEqual(result.kind, "firm")
                self.assertEqual((result.lines[0].cost.fx_revision, result.lines[0].cost.output), (revision, cost))

    def test_overlapping_fx_quotes_and_stale_fx_are_failures(self):
        self.foreign_costs()
        self.data["fx_rates"] = [FX, {**FX, "id": "FX-REV-3"}]
        self.assertEqual(self.quote(SINGLE_CHARGE).reason, "FX_AMBIGUOUS")
        self.data["fx_rates"] = [FX]
        edge = self.quote(SINGLE_CHARGE, now=datetime.fromisoformat(FX["valid_until"]))
        self.assertEqual(edge.reason, "FX_MISSING")
