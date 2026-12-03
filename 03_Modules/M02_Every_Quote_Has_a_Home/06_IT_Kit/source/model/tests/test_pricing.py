import unittest
from datetime import datetime

from pydantic import ValidationError

from model.catalog import Catalog, load_catalog
from model.pricing import MODEL_NOW, QuoteRequest, calculate


PORT = "HAM-HOU-FCL-PORT"
DOOR = "HAM-HOU-FCL-DOOR"
OTHER_PORT = "RTM-HOU-FCL-PORT"
PROJECT = "RUHR-HOU-PROJECT"
ALPHA = "MODEL-ALPHA"
BETA = "MODEL-BETA"


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.data = load_catalog().model_dump(mode="json")

    def quote(self, product=PORT, *, org=ALPHA, pickup="2026-12-15", service_end=None, units=1, now=MODEL_NOW):
        request = QuoteRequest(product=product, pickup=pickup, service_end=service_end, units=units)
        return calculate(Catalog.model_validate(self.data), org, request, now)

    def rate(self, rate_id, product=PORT):
        return next(row for row in self.data["products"][product]["rates"] if row["id"] == rate_id)

    def test_company_rate_applies_only_to_its_organization(self):
        first = self.quote(units=2)
        second = self.quote(org=BETA)
        self.assertEqual((first.kind, first.amount), ("firm", 437000))
        self.assertEqual((second.kind, second.amount), ("firm", 223500))
        self.assertIn("SEA-A-1", first.source_ids)
        self.assertNotIn("SEA-A-1", second.source_ids)

    def test_less_requested_product_can_issue_a_firm_offer(self):
        result = self.quote(OTHER_PORT)
        self.assertEqual((result.kind, result.amount), ("firm", 216000))

    def test_project_budget_has_its_own_assumptions_and_no_acceptance_deadline(self):
        result = self.quote(PROJECT, pickup="2027-04-15", units=2)
        self.assertEqual((result.kind, result.low, result.high), ("budget", 2400000, 3200000))
        self.assertIsNone(result.amount)
        self.assertIsNone(result.accept_by)
        self.assertEqual(result.data_as_of, "2026-10-31")
        self.assertIn("crane unloading are not included", result.exclusions)

    def test_project_with_full_rates_gets_firm_price_first(self):
        product = self.data["products"][PROJECT]
        product["rates"] = [
            {**self.rate("SEA-1"), "id": f"PROJECT-{charge}", "charge": charge, "cost": 350000, "sell": 500000}
            for charge in product["required_charges"]
        ]
        result = self.quote(PROJECT, units=2)
        self.assertEqual((result.kind, result.amount), ("firm", 3000000))
        self.assertIsNone(result.low)

    def test_door_service_with_missing_delivery_has_no_port_price_under_its_scope(self):
        result = self.quote(DOOR)
        self.assertEqual(result.kind, "unavailable")
        self.assertIsNone(result.amount)
        self.assertEqual(
            [(r.charge, r.reason) for r in result.rate_issues], [("DELIVERY", "COVERAGE_GAP_ONCARRIAGE")]
        )
        self.assertEqual(result.alternative_product, PORT)
        self.assertIsNone(self.quote(DOOR, pickup="2027-02-01").alternative_product)

    def test_in_window_expired_company_rate_does_not_fall_back_to_public_tariff(self):
        now = datetime.fromisoformat("2026-12-02T10:00:00Z")
        self.rate("SEA-A-1")["quote_until"] = now.isoformat()
        result = self.quote(now=now)
        self.assertEqual(result.kind, "unavailable")
        self.assertEqual([(r.charge, r.reason) for r in result.rate_issues], [("SEA", "CUSTOMER_TARIFF_EXPIRED")])
        self.assertEqual(self.quote(org=BETA, now=now).kind, "firm")

    def test_company_rate_no_longer_covering_service_blocks_fallback(self):
        self.rate("SEA-A-1")["service_to"] = "2026-12-04"
        result = self.quote()
        self.assertEqual((result.kind, result.reason), ("unavailable", "CUSTOMER_TARIFF_EXPIRED"))
        self.assertIsNone(result.amount)

    def test_unapproved_company_rate_blocks_firm_offer_in_matching_window(self):
        self.rate("SEA-A-1")["approved"] = False
        result = self.quote()
        self.assertEqual(result.kind, "unavailable")
        self.assertEqual(result.rate_issues[0].reason, "RATE_NOT_APPROVED")

    def test_unapproved_import_cannot_override_a_valid_rate_in_same_tier(self):
        self.data["products"][PORT]["rates"].append(
            {**self.rate("SEA-A-1"), "id": "SEA-A-DRAFT", "approved": False, "sell": 99999}
        )
        self.assertEqual(self.quote().amount, 218500)

    def test_two_approved_overlapping_tariffs_stop_firm_price(self):
        self.data["products"][PORT]["rates"].append({**self.rate("SEA-A-1"), "id": "SEA-A-2"})
        result = self.quote()
        self.assertEqual(result.kind, "unavailable")
        self.assertEqual(result.rate_issues[0].reason, "OVERLAP_UNRESOLVED")

    def test_currency_mismatch_is_never_summed(self):
        self.rate("ORIGIN-1")["cost_currency"] = "EUR"
        result = self.quote()
        self.assertEqual(result.kind, "unavailable")
        self.assertEqual(result.rate_issues[0].reason, "FX_MISSING")

    def test_exact_margin_floor_and_one_cent_below(self):
        row = self.rate("RTM-1", OTHER_PORT)
        row["sell"], row["cost"] = 20000, 17000
        self.assertEqual(self.quote(OTHER_PORT).kind, "firm")
        row["cost"] += 1
        result = self.quote(OTHER_PORT)
        self.assertEqual((result.kind, result.reason), ("unavailable", "MARGIN_BELOW_MIN"))

    def test_explicitly_zero_fee_counts_when_approved(self):
        self.rate("ORIGIN-1")["sell"] = self.rate("ORIGIN-1")["cost"] = 0
        self.assertEqual((self.quote().kind, self.quote().amount), ("firm", 191000))

    def test_service_window_has_inclusive_dates(self):
        for pickup in ("2026-12-01", "2027-01-31"):
            with self.subTest(pickup=pickup):
                self.assertEqual(self.quote(pickup=pickup).kind, "firm")
        result = self.quote(pickup="2027-02-01")
        self.assertEqual(result.kind, "unavailable")
        self.assertEqual({issue.reason for issue in result.rate_issues}, {"CUSTOMER_TARIFF_EXPIRED", "SERVICE_WINDOW_GAP"})

    def test_acceptance_deadline_respects_earliest_rate_and_pickup_local_midnight(self):
        self.rate("DEST-1")["quote_until"] = "2026-11-30T12:00:00Z"
        self.assertEqual(self.quote().accept_by, "2026-11-30T12:00:00+00:00")
        self.rate("DEST-1")["quote_until"] = "2026-12-07T00:00:00Z"
        self.assertEqual(self.quote(pickup="2026-12-01").accept_by, "2026-11-30T23:00:00+00:00")
        now = datetime.fromisoformat("2026-11-30T23:30:00Z")
        self.assertEqual(self.quote(pickup="2026-12-01", now=now).reason, "OUTSIDE_PRODUCT_PROFILE")

    def test_budget_needs_current_approval_and_correct_currency(self):
        budget = self.data["products"][PROJECT]["budget"]
        budget["approved"] = False
        self.assertEqual(self.quote(PROJECT).kind, "unavailable")
        budget["approved"], budget["currency"] = True, "EUR"
        self.assertEqual(self.quote(PROJECT).kind, "unavailable")
        budget["currency"] = "USD"
        now = datetime.fromisoformat("2027-01-31T23:00:00Z")
        self.assertEqual(self.quote(PROJECT, pickup="2027-04-15", now=now).kind, "unavailable")

    def test_invalid_request_and_unknown_company_fail_before_tariff_selection(self):
        with self.assertRaises(ValidationError):
            QuoteRequest(product=PORT, pickup="2026-12-15", units=True)
        self.assertEqual(self.quote(PROJECT, units=4).reason, "OUTSIDE_PRODUCT_PROFILE")
        with self.assertRaisesRegex(ValueError, "model organization"):
            self.quote(org="MODEL-UNKNOWN")
        with self.assertRaisesRegex(ValueError, "model product"):
            self.quote("MISSING-PRODUCT")
        with self.assertRaisesRegex(ValueError, "time zone"):
            self.quote(now=datetime(2026, 11, 29, 12))

    def test_invalid_catalog_data_is_rejected(self):
        first = self.rate("SEA-1")
        for field, invalid in (("sell", 12.3), ("quote_until", "2026-12-07T00:00:00"), ("customer", "UNKNOWN")):
            with self.subTest(field=field):
                original = first.get(field)
                first[field] = invalid
                with self.assertRaises(ValidationError):
                    Catalog.model_validate(self.data)
                first[field] = original

    def test_duplicate_rate_identifiers_are_rejected(self):
        self.data["products"][PORT]["rates"].append(dict(self.rate("SEA-A-1")))
        with self.assertRaisesRegex(ValidationError, "Duplicate rate ID"):
            Catalog.model_validate(self.data)
