"""Roster, mandates, deputies and the roster check the Office Script repeats."""

import unittest
from datetime import date

from tests.helpers import expand, utc

from who_decides import canon
from who_decides.roster import Roster, check_rows, lane_can_open

INCOMPATIBLE = canon.load("roster")["incompatible"]
TODAY = date(2027, 1, 4)


def row(mandate="SHIPMENT_OWNER", scope="desk:HOU-01", primary="A", deputy="B", limit="250",
        review="2027-06-30", critical="yes"):
    return {"mandate": mandate, "scope": scope, "primary": primary, "deputy": deputy, "limit": limit,
            "review": review, "critical": critical}


DUTY = row(mandate="DUTY_LEAD", primary="L", deputy="M", limit="1000")


@expand
class TestRosterCheck(unittest.TestCase):
    """Each finding of the roster check, on the smallest roster that shows it."""

    CASES = [
        ("clean_roster_has_no_findings", [row(), DUTY], []),
        ("primary_missing", [row(primary=""), DUTY], ["PRIMARY_MISSING"]),
        ("critical_deputy_missing", [row(deputy=""), DUTY], ["DEPUTY_MISSING"]),
        ("noncritical_without_deputy_is_fine", [row(mandate="QUOTE_AUTHOR", scope="region:HOU", deputy="",
                                                    limit="", critical="no"), row(), DUTY], []),
        ("primary_equals_deputy", [row(deputy="A"), DUTY], ["SAME_PERSON"]),
        ("limit_missing_for_limit_kind", [row(limit=""), DUTY], ["LIMIT_MISSING"]),
        ("limit_with_thousands_comma_ok", [row(limit="1,000"), DUTY], []),
        ("limit_text_invalid", [row(limit="about 250"), DUTY], ["LIMIT_INVALID"]),
        ("limit_unicode_digit_invalid", [row(limit="25²"), DUTY], ["LIMIT_INVALID"]),
        ("review_missing", [row(review=""), DUTY], ["REVIEW_MISSING"]),
        ("review_wrong_format", [row(review="30.06.2027"), DUTY], ["REVIEW_INVALID"]),
        ("review_compact_format_invalid", [row(review="20270630"), DUTY], ["REVIEW_INVALID"]),
        ("review_impossible_date", [row(review="2027-02-30"), DUTY], ["REVIEW_INVALID"]),
        ("review_past", [row(review="2027-01-03"), DUTY], ["REVIEW_PAST"]),
        ("review_today_is_fine", [row(review="2027-01-04"), DUTY], []),
        ("owner_and_finance_release_incompatible",
         [row(), DUTY, row(mandate="FINANCE_RELEASE", scope="branch:HOU", primary="A", deputy="C", limit="500")],
         ["INCOMPATIBLE"]),
        ("deputy_role_counts_for_incompatibility",
         [row(), DUTY, row(mandate="TRADE_RELEASE", scope="entries:HOU", primary="C", deputy="B", limit="")],
         ["INCOMPATIBLE"]),
        ("author_and_approver_incompatible",
         [row(mandate="QUOTE_AUTHOR", scope="region:HOU", primary="P", deputy="Q", limit=""),
          row(mandate="PRICING_APPROVER", scope="region:HOU", primary="R", deputy="P", limit="25000"), row(), DUTY],
         ["INCOMPATIBLE"]),
        ("desk_without_duty_cover", [row()], ["NO_DUTY_COVER"]),
        ("duty_lead_without_deputy_is_no_cover", [row(), row(mandate="DUTY_LEAD", primary="L", deputy="",
                                                             limit="1000")],
         ["DEPUTY_MISSING", "NO_DUTY_COVER"]),
        ("critical_flag_is_case_insensitive", [row(deputy="", critical="YES"), DUTY], ["DEPUTY_MISSING"]),
        ("blank_row_reports_everything",
         [{"mandate": "SHIPMENT_OWNER", "scope": "desk:HOU-01", "primary": "", "deputy": "", "limit": "",
           "review": "", "critical": "yes"}, DUTY],
         ["PRIMARY_MISSING", "DEPUTY_MISSING", "LIMIT_MISSING", "REVIEW_MISSING"]),
    ]

    def check(self, rows, expected_codes):
        codes = [f["code"] for f in check_rows(rows, TODAY, INCOMPATIBLE)]
        self.assertEqual(codes, expected_codes)


class TestModelRoster(unittest.TestCase):

    def setUp(self):
        self.roster = Roster.from_canon()

    def test_model_roster_passes_its_own_check(self):
        rows = [{"mandate": m.kind, "scope": m.scope, "primary": m.holder, "deputy": m.deputy or "",
                 "limit": "" if m.limit_usd is None else str(m.limit_usd), "review": m.review.isoformat(),
                 "critical": "yes" if m.critical else "no"} for m in self.roster.mandates]
        self.assertEqual(check_rows(rows, TODAY, INCOMPATIBLE), [])

    def test_john_doe_is_the_named_deputy_of_the_usual_owner(self):
        self.assertEqual(self.roster.mandate_deputy("HOU-OIS-A", "SHIPMENT_OWNER", "desk:HOU-01"), "HOU-OIS-JD")
        self.assertEqual(self.roster.person("HOU-OIS-JD").name, "John Doe")

    def test_duty_lead_falls_back_to_deputy_when_away(self):
        self.assertEqual(self.roster.duty_lead("HOU-01"), "HOU-DUTY")
        self.roster.mark_unavailable("HOU-DUTY", utc("2027-02-01 13:00"))
        self.assertEqual(self.roster.duty_lead("HOU-01"), "HOU-DESK")
        self.roster.mark_unavailable("HOU-DESK", utc("2027-02-01 13:00"))
        self.assertIsNone(self.roster.duty_lead("HOU-01"))
        self.roster.mark_available("HOU-DUTY")
        self.assertEqual(self.roster.duty_lead("HOU-01"), "HOU-DUTY")

    def test_unknown_person_raises(self):
        with self.assertRaises(KeyError):
            self.roster.mark_unavailable("NOBODY", utc("2027-02-01 13:00"))
        self.assertFalse(self.roster.is_available("NOBODY"))

    def test_limit_is_the_holders_own(self):
        self.assertEqual(self.roster.limit("HOU-OIS-JD", ("SHIPMENT_OWNER",)), 250)
        self.assertEqual(self.roster.limit("HOU-DUTY", ("SHIPMENT_OWNER", "DUTY_LEAD")), 1000)
        self.assertIsNone(self.roster.limit("HOU-INT", ("SHIPMENT_OWNER",)))

    def test_mandate_deputy_none_without_mandate(self):
        self.assertIsNone(self.roster.mandate_deputy("HOU-INT", "SHIPMENT_OWNER", "desk:HOU-01"))

    def test_holder_or_deputy_none_for_unknown_scope(self):
        self.assertIsNone(self.roster.holder_or_deputy("SHIPMENT_OWNER", "desk:NOWHERE"))

    def test_qualified_owner_by_desk(self):
        self.assertTrue(self.roster.qualified_owner("HOU-OIS-JD", "HOU-01"))
        self.assertFalse(self.roster.qualified_owner("HOU-OIS-JD", "ORG-01"))
        self.assertFalse(self.roster.qualified_owner("HOU-INT", "HOU-01"))

    def test_operating_kinds_include_deputy_roles(self):
        self.assertEqual(self.roster.operating_kinds("HOU-PRC2"), {"QUOTE_AUTHOR"})
        self.assertIn("DESK_LEAD", self.roster.operating_kinds("HOU-DUTY"))

    def test_lane_opens_with_receiving_duty_cover(self):
        ok, why = lane_can_open(self.roster)
        self.assertTrue(ok)
        self.assertIn("HOU-DUTY", why)

    def test_lane_opens_with_named_fallback(self):
        self.roster.lane["receiving_duty_lead_mandate"] = "M-99"
        self.roster.lane["fallback"] = "Regional duty desk (MODEL)"
        self.assertEqual(lane_can_open(self.roster), (True, "named fallback Regional duty desk (MODEL)"))

    def test_lane_refused_without_cover_or_fallback(self):
        self.roster.lane["receiving_duty_lead_mandate"] = "M-09"
        self.roster.lane["fallback"] = None
        ok, _ = lane_can_open(self.roster)
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
