"""Findings of the independent red-team review of Ed1.0 RC1 (WD05, Dec. 1, 2026).

Each finding is reproduced here as a test first, then fixed. The test names
carry the finding ID so the review record can point to them. GR-08 to GR-10
concern texts and the canon; the canon parts are pinned here, the document
parts are checked by the package build.
"""

import dataclasses
import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from tests.helpers import ROOT, utc
from tests.test_authority import BILLING, event, shipment as auth_shipment

from who_decides import authority, canon
from who_decides.billing import Billing
from who_decides.deskclock import DeskCalendar
from who_decides.notices import NoticeDesk
from who_decides.orders import Charge, quote_book_from_canon
from who_decides.roster import Roster, check_rows
from who_decides.scenario import replay
from who_decides.shipments import event_from_canon, rules_from_canon, shipment_from_canon, verify
from who_decides.work import Handovers, Queue, cover_absence

KEYS = ("job_ref", "quote_ref", "leg_evidence", "documents", "open_actions", "next_update", "assignee", "deputy")
FULL = {k: f"value of {k}" for k in KEYS}
CASE = canon.load("case")
BILL = CASE["customer"]["billing_contact"]
V3 = quote_book_from_canon()[("Q-1844", 3)]
DUE = utc("2027-02-05 16:00")


def handovers_and_shipment():
    roster = Roster.from_canon()
    calendars = {c: DeskCalendar.from_canon(c) for c in ("HOU-01", "ORG-01")}
    return roster, Handovers(roster, calendars, KEYS, 120), shipment_from_canon("ORG-OES", "ORG-OES-D", "ORG-01")


class TestGR01CustodyNeverFallsOnNobody(unittest.TestCase):

    def test_GR01_expiry_with_both_leads_away_goes_to_branch_operations(self):
        roster, handovers, shipment = handovers_and_shipment()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        roster.mark_unavailable("HOU-DUTY", utc("2027-01-18 13:00"))
        roster.mark_unavailable("HOU-DESK", utc("2027-01-18 13:00"))
        handovers.expire(utc("2027-01-18 16:01"), {shipment.id: shipment})
        self.assertEqual((shipment.owner, handover.interim_owner), ("HOU-BOM", "HOU-BOM"))

    def test_GR01_nobody_on_the_receiving_side_leaves_custody_with_the_sender(self):
        roster, handovers, shipment = handovers_and_shipment()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        for person in ("HOU-DUTY", "HOU-DESK", "HOU-BOM"):
            roster.mark_unavailable(person, utc("2027-01-18 13:00"))
        handovers.expire(utc("2027-01-18 16:01"), {shipment.id: shipment})
        self.assertEqual((handover.state, shipment.owner), ("SENT", "ORG-OES"))
        self.assertIn("NO_RECEIVING_COVER", [entry[1] for entry in handover.log])

    def test_GR01_group_task_with_both_leads_away_has_an_owner_who_can_close_it(self):
        roster = Roster.from_canon()
        queue = Queue(roster, {"GRP-HOU-IMPORT"})
        task, _ = queue.open("ARRIVAL", "S-1", "HOU-01", "GRP-HOU-IMPORT", None, utc("2027-02-01 16:00"),
                             utc("2027-02-01 14:00"))
        roster.mark_unavailable("HOU-DUTY", utc("2027-02-01 14:00"))
        roster.mark_unavailable("HOU-DESK", utc("2027-02-01 14:00"))
        self.assertEqual(queue.owner_of(task), "HOU-BOM")
        self.assertEqual(queue.close("HOU-BOM", task, utc("2027-02-01 15:00"), "EV-1"), "DONE")
        self.assertEqual(queue.overdue(utc("2027-02-01 17:00")), [])

    def test_GR01_duty_lead_going_home_sick_hands_files_to_someone(self):
        roster = Roster.from_canon()
        queue = Queue(roster, {"GRP-HOU-IMPORT"})
        roster.mark_unavailable("HOU-DESK", utc("2027-02-01 13:00"))
        shipment = shipment_from_canon("HOU-DUTY", "HOU-OIS-JD", "HOU-01")
        ruling, covered = cover_absence(roster, queue, "HOU-DUTY", "HOU-DUTY", "HOU-01", [shipment],
                                        utc("2027-02-01 14:00"))
        self.assertTrue(ruling.allowed)
        self.assertEqual((shipment.owner, covered), ("HOU-BOM", [shipment.id]))


    def test_GR01_no_cover_is_logged_once_and_custody_moves_when_someone_returns(self):
        roster, handovers, shipment = handovers_and_shipment()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        for person in ("HOU-DUTY", "HOU-DESK", "HOU-BOM"):
            roster.mark_unavailable(person, utc("2027-01-18 13:00"))
        handovers.expire(utc("2027-01-18 16:01"), {shipment.id: shipment})
        handovers.expire(utc("2027-01-18 16:30"), {shipment.id: shipment})
        self.assertEqual([e[1] for e in handover.log].count("NO_RECEIVING_COVER"), 1)
        roster.mark_available("HOU-DESK")
        handovers.expire(utc("2027-01-18 16:45"), {shipment.id: shipment})
        self.assertEqual((handover.state, shipment.owner), ("EXPIRED", "HOU-DESK"))

    def test_GR01_named_lane_fallback_is_the_last_link(self):
        roster = Roster.from_canon()
        roster.lane["fallback"] = "HOU-OCD"
        for person in ("HOU-DUTY", "HOU-DESK", "HOU-BOM"):
            roster.mark_unavailable(person, utc("2027-01-18 13:00"))
        self.assertEqual(roster.interim_custodian("HOU-01"), "HOU-OCD")
        self.assertIsNone(roster.interim_custodian("ORG-02"))

    def test_GR01_absence_with_nobody_to_take_custody_is_refused_and_moves_nothing(self):
        roster = Roster.from_canon()
        queue = Queue(roster, {"GRP-HOU-IMPORT"})
        roster.mark_unavailable("HOU-DESK", utc("2027-02-01 13:00"))
        roster.mark_unavailable("HOU-BOM", utc("2027-02-01 13:00"))
        shipment = shipment_from_canon("HOU-DUTY", "HOU-OIS-JD", "HOU-01")
        ruling, covered = cover_absence(roster, queue, "HOU-DUTY", "HOU-DUTY", "HOU-01", [shipment],
                                        utc("2027-02-01 14:00"))
        self.assertFalse(ruling.allowed)
        self.assertEqual((shipment.owner, covered), ("HOU-DUTY", []))


class TestGR02EventBelongsToItsShipment(unittest.TestCase):

    def test_GR02_release_rechecks_the_event_evidence(self):
        world = replay(stop_after="T22")
        ev = world.billing.events["INV-MODEL-2"]
        outcome = world.billing.release("HOU-FAP", ev, world.shipment, BILL, [BILL], utc("2027-01-19 18:05"))
        self.assertEqual(outcome, "DENIED")
        self.assertEqual(world.billing.audit[-1][5], "the event's evidence is missing")


    def test_GR02_readiness_uses_the_event_shipment(self):
        early = replay(stop_after="T17")
        late = replay(stop_after="T20")
        ev = early.billing.events["INV-MODEL-1"]
        outcome = early.billing.mark_ready("HOU-BIL", ev, late.shipment, CASE["accruals"],
                                           utc("2027-01-18 16:30"), DUE)
        self.assertEqual(outcome, "NOT_READY")
        self.assertEqual(ev.state, "OPEN")

    def test_GR02_operator_cannot_release_by_citing_another_file(self):
        world = replay(stop_after="T21")
        ev = world.billing.events["INV-MODEL-1"]
        world.shipment.set_owner("HOU-FAP", None, "HOU-01", interim=True)
        decoy = shipment_from_canon("ORG-OES", "ORG-OES-D", "ORG-01")
        decoy.id = "S-DECOY"
        outcome = world.billing.release("HOU-FAP", ev, decoy, BILL, [BILL], utc("2027-01-19 18:05"))
        self.assertEqual(outcome, "DENIED")
        self.assertNotEqual(ev.state, "RELEASED")
        self.assertEqual(world.billing.audit[-1][5], "the shipment is not the event's own")


class TestGR03NamedDeciderCanDecide(unittest.TestCase):

    def check_named_can_decide(self, refusal, **context):
        self.assertFalse(refusal.allowed)
        self.assertTrue(refusal.escalate_to, refusal.reason)
        for person in refusal.escalate_to:
            ruling = authority.check(Roster.from_canon(), person, **context)
            self.assertTrue(ruling.allowed, f"{person}: {ruling.reason}")

    def test_GR03_finance_deputy_named_by_the_refusal_can_release(self):
        operated = auth_shipment(history=[("INTERIM", "HOU-FAP", "HOU-01")])
        context = dict(action="RELEASE_INVOICE", shipment=operated, event=event(), recipient=BILLING[0],
                       billing_contacts=BILLING)
        refusal = authority.check(Roster.from_canon(), "HOU-FAP", **context)
        self.assertEqual(refusal.escalate_to, ("HOU-FAP2",))
        self.check_named_can_decide(refusal, **context)

    def test_GR03_pricing_deputy_named_by_the_refusal_can_issue(self):
        quote = dataclasses.replace(V3, author="HOU-PAP")
        context = dict(action="ISSUE_FIRM_QUOTE", quote=quote)
        refusal = authority.check(Roster.from_canon(), "HOU-PAP", **context)
        self.assertEqual(refusal.escalate_to, ("HOU-CDO",))
        self.check_named_can_decide(refusal, **context)

    def test_GR03_regulated_release_refusal_names_a_route_that_can_decide(self):
        context = dict(action="RECORD_REGULATED_RELEASE", shipment=auth_shipment())
        refusal = authority.check(Roster.from_canon(), "HOU-OIS-A", **context)
        self.check_named_can_decide(refusal, **context)
        operated = auth_shipment(history=[("DEPUTY", "HOU-CUS", "HOU-01")])
        refusal = authority.check(Roster.from_canon(), "HOU-CUS", action="RECORD_REGULATED_RELEASE",
                                  shipment=operated)
        self.assertEqual(refusal.escalate_to, ("EXT-BRK",))
        self.check_named_can_decide(refusal, action="RECORD_REGULATED_RELEASE", shipment=operated)

    def test_GR03_broker_operating_the_file_refers_to_the_customs_specialist(self):
        operated = auth_shipment(history=[("DEPUTY", "EXT-BRK", "HOU-01")])
        refusal = authority.check(Roster.from_canon(), "EXT-BRK", "RECORD_REGULATED_RELEASE", shipment=operated)
        self.assertEqual(refusal.escalate_to, ("HOU-CUS",))
        self.check_named_can_decide(refusal, action="RECORD_REGULATED_RELEASE", shipment=operated)

    def test_GR03_desk_lead_above_own_limit_escalates_upward_not_to_self(self):
        operated = auth_shipment(owner="HOU-DESK", deputy="HOU-DUTY")
        refusal = authority.check(Roster.from_canon(), "HOU-DESK", "APPROVE_RECOVERY_SPEND", shipment=operated,
                                  amount_usd=1500, customer_pays=False)
        self.assertEqual(refusal.escalate_to, ("HOU-BOM",))

    def test_GR03_large_credit_note_names_the_controller_even_when_away(self):
        roster = Roster.from_canon()
        roster.mark_unavailable("HOU-FAP2", utc("2027-02-05 14:00"))
        refusal = authority.check(roster, "HOU-FAP", "ISSUE_CREDIT_NOTE", shipment=auth_shipment(),
                                  amount_usd=900)
        self.assertEqual(refusal.escalate_to, ("HOU-FAP2",))
        self.assertIn("waits", refusal.reason)


class TestGR04EvidenceMustNameTheShipment(unittest.TestCase):

    def test_GR04_event_without_shipment_or_booking_is_quarantined(self):
        shipment = replay(stop_after="T12").shipment
        ev = dataclasses.replace(event_from_canon("T16"), refs={}, leg=None)
        verdict = verify(shipment, ev, rules_from_canon())
        self.assertEqual(verdict.status, "QUARANTINED")
        self.assertIn("SHIPMENT_REF_MISMATCH", verdict.reasons)

    def test_GR04_carrier_event_naming_the_booking_still_verifies(self):
        shipment = replay(stop_after="T16").shipment
        verdict = verify(shipment, event_from_canon("T17"), rules_from_canon())
        self.assertEqual(verdict.status, "VERIFIED")


class TestGR05OnlyVerifiedFactsReachTheCustomer(unittest.TestCase):
    """The draft API no longer takes a key or a fact to compare: both come from the record."""

    def test_GR05_unverified_text_and_a_new_key_do_not_send(self):
        desk = NoticeDesk(Roster.from_canon())
        shipment = shipment_from_canon("HOU-OIS-JD", "HOU-OIS-A", "HOU-01")
        lie = "POD released and charges are USD 4405"
        at = utc("2027-02-01 15:00")
        first = desk.draft(shipment, "HOU-OIS-JD", "OPERATIONAL", lie, "rate confirmed",
                           utc("2027-02-02 17:00"), "c@x", at)
        self.assertNotEqual(desk.send(first, "HOU-OIS-JD", at), "SENT")
        second = desk.draft(shipment, "HOU-OIS-JD", "OPERATIONAL", lie + " (retry)", "rate confirmed",
                            utc("2027-02-02 17:00"), "c@x", utc("2027-02-01 15:02"))
        self.assertNotEqual(desk.send(second, "HOU-OIS-JD", utc("2027-02-01 15:03")), "SENT")
        self.assertEqual(desk.customer_visible(shipment.id), [])

    def test_GR05_the_fact_key_comes_from_the_shipment_not_the_caller(self):
        world = replay(stop_after="T28")
        fact = world.verified_fact()
        first = world.notices.draft(world.shipment, "HOU-OIS-JD", "OPERATIONAL", fact, "booked",
                                    utc("2027-02-02 17:00"), "c@x", utc("2027-02-01 15:00"))
        world.notices.send(first, "HOU-OIS-JD", utc("2027-02-01 15:00"))
        second = world.notices.draft(world.shipment, "HOU-OIS-JD", "OPERATIONAL", fact, "rebooked",
                                     utc("2027-02-02 17:00"), "c@x", utc("2027-02-01 15:05"))
        self.assertEqual(second.state, "REVIEW")
        self.assertEqual(first.fact_key, second.fact_key)

    def test_GR05_an_amount_in_the_text_is_commercial(self):
        world = replay(stop_after="T28")
        fact = world.verified_fact()
        notice = world.notices.draft(world.shipment, "HOU-OIS-JD", "OPERATIONAL", fact,
                                     "premium delivery for USD 480", utc("2027-02-02 17:00"), "c@x",
                                     utc("2027-02-01 15:00"))
        self.assertEqual(notice.state, "BLOCKED")
        self.assertIn("Account Owner", notice.reason)


class TestGR06ReadyOnlyInsideScope(unittest.TestCase):

    def test_GR06_missing_accrual_and_unquoted_charge_block_ready(self):
        world = replay(stop_after="T20")
        billing = Billing(world.roster, world.queue)
        billing.open_events(world.shipment, V3, CASE["invoices"])
        ev = billing.events["INV-MODEL-1"]
        self.assertEqual(billing.mark_ready("HOU-BIL", ev, world.shipment, {}, utc("2027-01-18 16:30"), DUE),
                         "ACCRUAL_MISMATCH")
        ev.charges = ev.charges + (Charge("BONUS", "unquoted", 99999, "FREIGHT"),)
        self.assertEqual(billing.mark_ready("HOU-BIL", ev, world.shipment, CASE["accruals"],
                                            utc("2027-01-18 16:40"), DUE), "NOT_READY")


class TestGR07OfficeScriptReadsExcelTypes(unittest.TestCase):

    def test_GR07_limit_stays_a_number_and_boolean_critical_counts(self):
        node = shutil.which("node")
        if node is None:  # pragma: no cover - machine without Node
            self.skipTest("Node is not installed")
        script = (ROOT / "office_scripts" / "check_roster.ts").read_text(encoding="utf-8")
        driver = ('\nconsole.log(JSON.stringify([cellText(25000, "Limit"), cellText(46203, "Review"), '
                  'cellText(true, "Critical"), cellText(false, "Critical"), cellText(1000.5, "Limit")]));\n')
        with tempfile.TemporaryDirectory() as folder:
            harness = Path(folder) / "harness.cts"
            harness.write_text(script + driver, encoding="utf-8")
            result = subprocess.run([node, "--experimental-strip-types", "--no-warnings", str(harness)],
                                    capture_output=True, text=True, timeout=60)
        review = (date(1970, 1, 1) + timedelta(days=46203 - 25569)).isoformat()
        self.assertEqual(json.loads(result.stdout), ["25000", review, "yes", "no", "1000.5"])

    def test_GR07_python_accepts_true_as_critical(self):
        rows = [{"mandate": "SHIPMENT_OWNER", "scope": "desk:HOU-01", "primary": "A", "deputy": "",
                 "limit": "250", "review": "2027-06-30", "critical": "TRUE"}]
        codes = [f["code"] for f in check_rows(rows, date(2027, 1, 4), [])]
        self.assertIn("DEPUTY_MISSING", codes)


class TestGR09AndGR10Canon(unittest.TestCase):

    def test_GR09_matrix_states_the_same_handover_rule_as_the_code(self):
        rule = canon.load("calendars")["handover_rule_text"]
        dr09 = next(r for r in canon.load("decision_rights")["rows"] if r["id"] == "DR-09")
        self.assertIn(rule, dr09["limit"])
        hou = DeskCalendar.from_canon("HOU-01")
        self.assertEqual(hou.window_end(utc("2027-02-01 14:10"), 120), utc("2027-02-01 16:10"))

    def test_GR10_cargowise_propositions_stay_open_until_week_zero(self):
        week_zero = {d["id"] for d in canon.load("week_zero")["demos"]}
        cases = {c["id"] for c in canon.load("acceptance_cases")["cases"]}
        for gap in canon.load("integration_gaps")["gaps"]:
            self.assertEqual(gap["status"], "OPEN", gap["id"])
            self.assertIn(gap["test"], week_zero | cases, gap["id"])
            self.assertNotIn("skill", gap["proposition"].lower(), gap["id"])
            self.assertNotIn("exception bell", gap["limit"].lower(), gap["id"])
        g09 = next(g for g in canon.load("integration_gaps")["gaps"] if g["id"] == "G-09")
        self.assertEqual(g09["test"], "R05")


if __name__ == "__main__":
    unittest.main()
