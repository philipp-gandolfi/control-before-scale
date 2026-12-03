"""Decision rights: every row of the matrix, allowed and refused, with the escalation."""

import dataclasses
import unittest
from datetime import date

from tests.helpers import expand, utc

from who_decides import authority, canon
from who_decides.billing import InvoiceEvent
from who_decides.orders import Conflict, OrderCandidate, quote_book_from_canon
from who_decides.roster import Roster
from who_decides.shipments import shipment_from_canon
from who_decides.work import Handover

QUOTES = quote_book_from_canon()
V1, V2, V3 = (QUOTES[("Q-1844", n)] for n in (1, 2, 3))
FIELDS = {"incoterm": "FCA", "named_place": "Venlo", "equipment": "40HC", "quote_id": "Q-1844", "quote_version": 3}
BILLING = ["billing@northline-model.example.org"]


def order(conflict=False, accepted=False, **changes):
    fields = dict(FIELDS, **changes)
    candidate = OrderCandidate("O-MODEL-7731", "CUS-NLC", "NL-44821", fields)
    if conflict:
        candidate.conflicts.append(Conflict("incoterm", ("FCA", "DAP")))
    if accepted:
        candidate.acceptance = object()
    return candidate


def shipment(owner="HOU-OIS-A", deputy="HOU-OIS-JD", desk="HOU-01", history=()):
    s = shipment_from_canon(owner, deputy, desk)
    for kind, person, at_desk in history:
        s.history.append((kind, person, at_desk))
    return s


def handover(to_person=None):
    return Handover("HND-T", "S-MODEL-7731", "ORG-OES", "ORG-01", "HOU-01", to_person,
                    utc("2027-01-18 12:00"), utc("2027-01-18 16:00"), {})


def event(state="READY"):
    return InvoiceEvent("INV-T", "FREIGHT", "S-MODEL-7731", V3.charges_for("FREIGHT"), state=state)


DAY = date(2027, 1, 12)
LATE = date(2027, 1, 22)


@expand
class TestDecisionRights(unittest.TestCase):
    """Each case: actor, action, context, allowed?, reason fragment, escalation."""

    CASES = [
        # DR-01 firm quote
        ("dr01_approver_issues_filed_version", "HOU-PAP", "ISSUE_FIRM_QUOTE", lambda: {"quote": V3}, True, "independent", ()),
        ("dr01_author_is_not_an_approver", "HOU-PRC", "ISSUE_FIRM_QUOTE", lambda: {"quote": V3}, False, "only a Pricing Approver", ("HOU-PAP",)),
        ("dr01_missing_surcharge_blocks", "HOU-PAP", "ISSUE_FIRM_QUOTE", lambda: {"quote": V2}, False, "PSS", ()),
        ("dr01_budget_estimate_is_not_firm", "HOU-PAP", "ISSUE_FIRM_QUOTE", lambda: {"quote": V1}, False, "budgetary", ()),
        ("dr01_author_cannot_approve_own_exception", "HOU-PAP", "ISSUE_FIRM_QUOTE",
         lambda: {"quote": dataclasses.replace(V3, author="HOU-PAP")}, False, "author cannot approve", ("HOU-CDO",)),
        ("dr01_no_exception_lets_author_issue", "HOU-PAP", "ISSUE_FIRM_QUOTE",
         lambda: {"quote": dataclasses.replace(V3, author="HOU-PAP", price_exception=False)}, True, "independent", ()),
        ("dr01_unread_version_blocks", "HOU-PAP", "ISSUE_FIRM_QUOTE",
         lambda: {"quote": dataclasses.replace(V3, read_back=False)}, False, "read back", ()),
        # DR-02 commercial commitment
        ("dr02_account_owner_inside_delegation", "HOU-AM", "COMMIT_COMMERCIAL_TERMS",
         lambda: {"customer": "CUS-NLC", "amount_usd": 480}, True, "inside", ()),
        ("dr02_limit_is_inclusive", "HOU-AM", "COMMIT_COMMERCIAL_TERMS",
         lambda: {"customer": "CUS-NLC", "amount_usd": 2500}, True, "inside", ()),
        ("dr02_account_owner_above_delegation", "HOU-AM", "COMMIT_COMMERCIAL_TERMS",
         lambda: {"customer": "CUS-NLC", "amount_usd": 3000}, False, "above", ("HOU-PAP",)),
        ("dr02_deputy_is_not_the_owner", "HOU-OIS-JD", "COMMIT_COMMERCIAL_TERMS",
         lambda: {"customer": "CUS-NLC", "amount_usd": 100}, False, "no commercial mandate", ("HOU-AM",)),
        ("dr02_spot_business_goes_to_duty_owner", "HOU-CDO", "COMMIT_COMMERCIAL_TERMS",
         lambda: {"customer": "CUS-SPOT", "amount_usd": 9000, "spot": True}, True, "inside", ()),
        ("dr02_account_manager_has_no_spot_mandate", "HOU-AM", "COMMIT_COMMERCIAL_TERMS",
         lambda: {"customer": "CUS-SPOT", "amount_usd": 900, "spot": True}, False, "no commercial mandate", ("HOU-CDO",)),
        # DR-03 receipt
        ("dr03_intake_records_receipt", "HOU-INT", "RECORD_RECEIPT", lambda: {"desk": "HOU-01"}, True, "intake", ()),
        ("dr03_duty_lead_covers_intake", "HOU-DUTY", "RECORD_RECEIPT", lambda: {"desk": "HOU-01"}, True, "intake", ()),
        ("dr03_pricing_cannot_record_receipt", "HOU-PRC", "RECORD_RECEIPT", lambda: {"desk": "HOU-01"}, False, "not an intake", ("HOU-DUTY",)),
        # DR-04 acceptance
        ("dr04_holder_accepts_clean_order", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(), "quote": V3, "local_day": DAY, "desk": "HOU-01"}, True, "exact issued version", ()),
        ("dr04_intake_cannot_accept", "HOU-INT", "ACCEPT_ORDER",
         lambda: {"order": order(), "quote": V3, "local_day": DAY, "desk": "HOU-01"}, False, "only the Order Acceptance Holder", ("HOU-DESK",)),
        ("dr04_conflict_blocks", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(conflict=True), "quote": V3, "local_day": DAY, "desk": "HOU-01"}, False, "open conflict on incoterm", ()),
        ("dr04_no_quote_blocks", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(), "quote": None, "local_day": DAY, "desk": "HOU-01"}, False, "no issued quote", ()),
        ("dr04_withdrawn_version_blocks", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(quote_version=2), "quote": V2, "local_day": DAY, "desk": "HOU-01"}, False, "no issued quote", ()),
        ("dr04_other_version_blocks", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(quote_version=2), "quote": V3, "local_day": DAY, "desk": "HOU-01"}, False, "another quote version", ()),
        ("dr04_expired_quote_escalates", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(), "quote": V3, "local_day": LATE, "desk": "HOU-01"}, False, "expired", ("HOU-PAP",)),
        ("dr04_last_valid_day_accepts", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(), "quote": V3, "local_day": date(2027, 1, 21), "desk": "HOU-01"}, True, "exact", ()),
        ("dr04_scope_change_goes_to_pricing", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(incoterm="DAP", named_place="Houston DC"), "quote": V3, "local_day": DAY, "desk": "HOU-01"},
         False, "incoterm, named_place", ("HOU-PAP",)),
        ("dr04_equipment_change_goes_to_pricing", "HOU-DESK", "ACCEPT_ORDER",
         lambda: {"order": order(equipment="20GP"), "quote": V3, "local_day": DAY, "desk": "HOU-01"}, False, "equipment", ("HOU-PAP",)),
        # Opening the shipment
        ("open_shipment_after_acceptance", "HOU-DESK", "OPEN_SHIPMENT",
         lambda: {"order": order(accepted=True), "desk": "HOU-01"}, True, "opened", ()),
        ("open_shipment_needs_acceptance", "HOU-DESK", "OPEN_SHIPMENT",
         lambda: {"order": order(), "desk": "HOU-01"}, False, "not accepted", ()),
        ("open_shipment_only_accepting_desk", "HOU-OIS-A", "OPEN_SHIPMENT",
         lambda: {"order": order(accepted=True), "desk": "HOU-01"}, False, "accepting desk", ()),
        # DR-05 booking
        ("dr05_owner_confirms_booking", "HOU-OIS-A", "CONFIRM_BOOKING",
         lambda: {"shipment": shipment(), "confirmation": {"shipment": "S-MODEL-7731", "leg": "L2"}}, True, "right job", ()),
        ("dr05_deputy_cannot_confirm_before_accepting", "HOU-OIS-JD", "CONFIRM_BOOKING",
         lambda: {"shipment": shipment(), "confirmation": {"shipment": "S-MODEL-7731", "leg": "L2"}}, False, "only the Shipment Owner", ("HOU-OIS-A",)),
        ("dr05_booking_waits_for_acceptance", "HOU-OIS-A", "CONFIRM_BOOKING",
         lambda: {"shipment": dataclasses.replace(shipment(), order_accepted=False),
                  "confirmation": {"shipment": "S-MODEL-7731", "leg": "L2"}}, False, "not accepted", ()),
        ("dr05_confirmation_for_other_job", "HOU-OIS-A", "CONFIRM_BOOKING",
         lambda: {"shipment": shipment(), "confirmation": {"shipment": "S-MODEL-7712", "leg": "L2"}}, False, "another job", ()),
        ("dr05_confirmation_for_unknown_leg", "HOU-OIS-A", "CONFIRM_BOOKING",
         lambda: {"shipment": shipment(), "confirmation": {"shipment": "S-MODEL-7731", "leg": "L9"}}, False, "another job", ()),
        # DR-06 recovery spend
        ("dr06_owner_inside_own_limit", "HOU-OIS-A", "APPROVE_RECOVERY_SPEND",
         lambda: {"shipment": shipment(), "amount_usd": 180, "customer_pays": False}, True, "inside", ()),
        ("dr06_owner_at_limit", "HOU-OIS-A", "APPROVE_RECOVERY_SPEND",
         lambda: {"shipment": shipment(), "amount_usd": 250, "customer_pays": False}, True, "inside", ()),
        ("dr06_owner_above_limit_goes_to_desk_lead", "HOU-OIS-A", "APPROVE_RECOVERY_SPEND",
         lambda: {"shipment": shipment(), "amount_usd": 480, "customer_pays": False}, False, "above", ("HOU-DESK",)),
        ("dr06_customer_paid_goes_to_account_owner", "HOU-OIS-A", "APPROVE_RECOVERY_SPEND",
         lambda: {"shipment": shipment(), "amount_usd": 100, "customer_pays": True}, False, "commercial", ("HOU-AM",)),
        ("dr06_customer_paid_above_limit_both", "HOU-OIS-JD", "APPROVE_RECOVERY_SPEND",
         lambda: {"shipment": shipment(owner="HOU-OIS-JD", deputy="HOU-OIS-A"), "amount_usd": 480, "customer_pays": True},
         False, "commercial", ("HOU-AM", "HOU-DESK")),
        ("dr06_duty_lead_inside_lead_limit", "HOU-DUTY", "APPROVE_RECOVERY_SPEND",
         lambda: {"shipment": shipment(), "amount_usd": 800, "customer_pays": False}, True, "inside", ()),
        ("dr06_bystander_refused", "HOU-BIL", "APPROVE_RECOVERY_SPEND",
         lambda: {"shipment": shipment(), "amount_usd": 10, "customer_pays": False}, False, "only the Shipment Owner", ("HOU-OIS-A",)),
        # DR-07 evidence
        ("dr07_inland_coordinator_verifies", "ORG-INL", "VERIFY_PARTNER_EVIDENCE", lambda: {"desk": "ORG-01"}, True, "evidence", ()),
        ("dr07_owner_verifies", "ORG-OES", "VERIFY_PARTNER_EVIDENCE", lambda: {"desk": "ORG-01"}, True, "evidence", ()),
        ("dr07_other_desk_refused", "HOU-OIS-A", "VERIFY_PARTNER_EVIDENCE", lambda: {"desk": "ORG-01"}, False, "not an evidence", ("ORG-DUTY",)),
        # DR-08 customer voice
        ("dr08_owner_speaks", "HOU-OIS-A", "PUBLISH_OPERATIONAL_UPDATE", lambda: {"shipment": shipment()}, True, "one operational voice", ()),
        ("dr08_account_manager_is_not_operational_voice", "HOU-AM", "PUBLISH_OPERATIONAL_UPDATE",
         lambda: {"shipment": shipment()}, False, "only the current Shipment Owner", ("HOU-OIS-A",)),
        ("dr08_control_desk_without_mandate", "HOU-OCD", "PUBLISH_OPERATIONAL_UPDATE",
         lambda: {"shipment": shipment()}, False, "only the current Shipment Owner", ("HOU-OIS-A",)),
        ("dr08_control_desk_after_accepting_mandate", "HOU-OCD", "PUBLISH_OPERATIONAL_UPDATE",
         lambda: {"shipment": shipment(owner="HOU-OCD", deputy=None)}, True, "one operational voice", ()),
        # DR-09 handover acceptance
        ("dr09_qualified_receiver_accepts", "HOU-OIS-A", "ACCEPT_HANDOVER", lambda: {"handover": handover()}, True, "qualified", ()),
        ("dr09_duty_lead_accepts", "HOU-DUTY", "ACCEPT_HANDOVER", lambda: {"handover": handover("HOU-OIS-JD")}, True, "qualified", ()),
        ("dr09_addressed_to_another", "HOU-OIS-A", "ACCEPT_HANDOVER", lambda: {"handover": handover("HOU-OIS-JD")}, False, "addressed", ("HOU-DUTY",)),
        ("dr09_unqualified_receiver", "HOU-INT", "ACCEPT_HANDOVER", lambda: {"handover": handover()}, False, "not qualified", ("HOU-DUTY",)),
        # DR-10 assignment
        ("dr10_duty_lead_assigns_qualified", "HOU-DUTY", "ASSIGN_WORK", lambda: {"desk": "HOU-01", "assignee": "HOU-OIS-JD"}, True, "qualified", ()),
        ("dr10_desk_lead_assigns", "HOU-DESK", "ASSIGN_WORK", lambda: {"desk": "HOU-01", "assignee": "HOU-OIS-JD"}, True, "qualified", ()),
        ("dr10_specialist_cannot_assign", "HOU-OIS-A", "ASSIGN_WORK", lambda: {"desk": "HOU-01", "assignee": "HOU-OIS-JD"}, False, "only the rostered", ("HOU-DUTY",)),
        ("dr10_unqualified_assignee", "HOU-DUTY", "ASSIGN_WORK", lambda: {"desk": "HOU-01", "assignee": "HOU-INT"}, False, "not qualified", ()),
        ("dr10_unknown_assignee", "HOU-DUTY", "ASSIGN_WORK", lambda: {"desk": "HOU-01", "assignee": "NOBODY"}, False, "unavailable", ()),
        ("absence_recorded_by_duty_lead", "HOU-DUTY", "MARK_UNAVAILABLE", lambda: {"desk": "HOU-01"}, True, "records the absence", ()),
        ("absence_not_recorded_by_peer", "HOU-OIS-JD", "MARK_UNAVAILABLE", lambda: {"desk": "HOU-01"}, False, "only the Duty Lead", ("HOU-DUTY",)),
        # DR-11 regulated release
        ("dr11_trade_route_records_release", "HOU-CUS", "RECORD_REGULATED_RELEASE", lambda: {"shipment": shipment()}, True, "authorized", ()),
        ("dr11_trade_route_records_hold", "HOU-CUS", "RECORD_REGULATED_HOLD", lambda: {"shipment": shipment()}, True, "authorized", ()),
        ("dr11_owner_cannot_release", "HOU-OIS-A", "RECORD_REGULATED_RELEASE", lambda: {"shipment": shipment()}, False, "authorized customs route", ("HOU-CUS",)),
        ("dr11_operator_with_trade_mandate_refused", "HOU-CUS", "RECORD_REGULATED_RELEASE",
         lambda: {"shipment": shipment(history=[("DEPUTY", "HOU-CUS", "HOU-01")])}, False, "operator of the file",
         ("EXT-BRK",)),
        # DR-12 POD
        ("dr12_owner_releases_verified_pod", "HOU-OIS-A", "RELEASE_POD",
         lambda: {"shipment": dataclasses.replace(shipment(), pod_state="VERIFIED")}, True, "verified", ()),
        ("dr12_unverified_pod_refused", "HOU-OIS-A", "RELEASE_POD",
         lambda: {"shipment": dataclasses.replace(shipment(), pod_state="RECEIVED")}, False, "not verified", ()),
        ("dr12_non_owner_refused", "HOU-OIS-JD", "RELEASE_POD",
         lambda: {"shipment": dataclasses.replace(shipment(), pod_state="VERIFIED")}, False, "only the Shipment Owner", ("HOU-OIS-A",)),
        # DR-13 billing ready
        ("dr13_preparer_marks_ready", "HOU-BIL", "MARK_BILLING_READY", lambda: {}, True, "preparer", ()),
        ("dr13_operations_cannot_mark_ready", "HOU-OIS-A", "MARK_BILLING_READY", lambda: {}, False, "only the billing preparer", ("HOU-BIL",)),
        # DR-14 invoice release
        ("dr14_finance_releases_ready_event", "HOU-FAP", "RELEASE_INVOICE",
         lambda: {"shipment": shipment(), "event": event(), "recipient": BILLING[0], "billing_contacts": BILLING}, True, "Finance release", ()),
        ("dr14_operations_cannot_release", "HOU-OIS-A", "RELEASE_INVOICE",
         lambda: {"shipment": shipment(), "event": event(), "recipient": BILLING[0], "billing_contacts": BILLING}, False, "only a Finance Approver", ("HOU-FAP",)),
        ("dr14_finance_operator_refused", "HOU-FAP", "RELEASE_INVOICE",
         lambda: {"shipment": shipment(history=[("INTERIM", "HOU-FAP", "HOU-01")]), "event": event(), "recipient": BILLING[0],
                  "billing_contacts": BILLING}, False, "operator of the file", ("HOU-FAP2",)),
        ("dr14_event_not_ready", "HOU-FAP", "RELEASE_INVOICE",
         lambda: {"shipment": shipment(), "event": event("OPEN"), "recipient": BILLING[0], "billing_contacts": BILLING}, False, "not billing-ready", ()),
        ("dr14_unintended_recipient", "HOU-FAP", "RELEASE_INVOICE",
         lambda: {"shipment": shipment(), "event": event(), "recipient": "logistics@northline-model.example.org",
                  "billing_contacts": BILLING}, False, "recipient", ()),
        # DR-15 credit note
        ("dr15_credit_inside_limit", "HOU-FAP", "ISSUE_CREDIT_NOTE", lambda: {"shipment": shipment(), "amount_usd": 300}, True, "inside", ()),
        ("dr15_credit_above_limit_to_controller", "HOU-FAP", "ISSUE_CREDIT_NOTE",
         lambda: {"shipment": shipment(), "amount_usd": 900}, False, "above the credit note limit", ("HOU-FAP2",)),
        ("dr15_operations_cannot_credit", "HOU-OIS-A", "ISSUE_CREDIT_NOTE",
         lambda: {"shipment": shipment(), "amount_usd": 50}, False, "only a Finance Approver", ("HOU-FAP",)),
    ]

    def check(self, actor, action, context, allowed, fragment, escalate):
        ruling = authority.check(Roster.from_canon(), actor, action, **context())
        self.assertEqual(ruling.allowed, allowed, ruling.reason)
        self.assertIn(fragment, ruling.reason)
        self.assertEqual(ruling.escalate_to, escalate)


class TestRulingAndCoverage(unittest.TestCase):

    def test_unknown_action_raises(self):
        with self.assertRaises(ValueError):
            authority.check(Roster.from_canon(), "HOU-DESK", "APPROVE_EVERYTHING")

    def test_outcome_words(self):
        self.assertEqual(authority.Ruling(True, "x").outcome, "ALLOWED")
        self.assertEqual(authority.Ruling(False, "x").outcome, "DENIED")
        self.assertEqual(authority.Ruling(False, "x", ("HOU-AM",)).outcome, "ESCALATED")

    def test_every_matrix_action_has_a_rule(self):
        actions = {r["action"] for r in canon.load("decision_rights")["rows"]}
        self.assertLessEqual(actions, set(authority.ACTIONS))

    def test_unavailable_receiver_refused(self):
        roster = Roster.from_canon()
        roster.mark_unavailable("HOU-OIS-A", utc("2027-02-01 13:30"))
        ruling = authority.check(roster, "HOU-OIS-A", "ACCEPT_HANDOVER", handover=handover())
        self.assertEqual((ruling.allowed, ruling.escalate_to), (False, ("HOU-DUTY",)))

    def test_finance_operator_escalates_to_holder_when_deputy_acts(self):
        from who_decides.roster import Mandate
        roster = Roster.from_canon()
        roster.mandates.append(Mandate("M-T", "FINANCE_RELEASE", "branch:HOU", "HOU-FAP2", "HOU-FAP", 500,
                                       date(2027, 6, 30), "Finance hours", True))
        operated = shipment(history=[("DEPUTY", "HOU-FAP2", "HOU-01")])
        ruling = authority.check(roster, "HOU-FAP2", "RELEASE_INVOICE", shipment=operated, event=event(),
                                 recipient=BILLING[0], billing_contacts=BILLING)
        self.assertEqual(ruling.escalate_to, ("HOU-FAP",))

    def test_controller_unavailable_credit_note_waits_for_the_controller(self):
        """GR-03: a large credit note never ends with nobody; it waits for the named controller."""
        roster = Roster.from_canon()
        roster.mark_unavailable("HOU-FAP2", utc("2027-02-01 13:00"))
        ruling = authority.check(roster, "HOU-FAP", "ISSUE_CREDIT_NOTE", shipment=shipment(), amount_usd=900)
        self.assertEqual(ruling.escalate_to, ("HOU-FAP2",))

    def test_model_without_a_controller_names_nobody(self):
        roster = Roster.from_canon()
        roster.people = {k: dataclasses.replace(p, profile=p.profile.replace("Freight Controller", "Finance"))
                         for k, p in roster.people.items()}
        ruling = authority.check(roster, "HOU-FAP", "ISSUE_CREDIT_NOTE", shipment=shipment(), amount_usd=900)
        self.assertEqual(ruling.escalate_to, ())

    def test_sod_pairs(self):
        """E-11: the three separations hold for the MODEL file operators."""
        roster = Roster.from_canon()
        operated = shipment(history=[("DEPUTY", "HOU-FAP", "HOU-01"), ("DEPUTY", "HOU-CUS", "HOU-01")])
        self.assertFalse(authority.check(roster, "HOU-FAP", "RELEASE_INVOICE", shipment=operated, event=event(),
                                         recipient=BILLING[0], billing_contacts=BILLING).allowed)
        self.assertFalse(authority.check(roster, "HOU-CUS", "RECORD_REGULATED_RELEASE", shipment=operated).allowed)
        self.assertFalse(authority.check(roster, "HOU-PAP", "ISSUE_FIRM_QUOTE",
                                         quote=dataclasses.replace(V3, author="HOU-PAP")).allowed)


if __name__ == "__main__":
    unittest.main()
