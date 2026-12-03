"""R01: received is not accepted; a conflicting submission stays one order."""

import unittest
from datetime import date

from tests.helpers import expand, utc

from who_decides.orders import Intake, Receipt, accept, quote_book_from_canon, receipt_from_canon
from who_decides.roster import Roster
from who_decides.scenario import replay

QUOTES = quote_book_from_canon()
V3 = QUOTES[("Q-1844", 3)]


def receipt(rid, channel="EMAIL", po="NL-44821", customer="CUS-NLC", **fields):
    base = {"incoterm": "FCA", "named_place": "Venlo", "equipment": "40HC", "quote_id": "Q-1844", "quote_version": 3}
    base.update(fields)
    base = {k: v for k, v in base.items() if v is not None}
    return Receipt(rid, channel, customer, po, base, "test", utc("2027-01-11 08:12"))


class TestR01(unittest.TestCase):

    def setUp(self):
        self.intake = Intake({("CUS-NLC", "NL-44821"): "O-MODEL-7731"})
        self.roster = Roster.from_canon()

    def test_R01_conflict_opens_on_material_field(self):
        self.intake.receive(receipt_from_canon("T04", utc("2027-01-11 08:12")))
        candidate, outcome = self.intake.receive(receipt_from_canon("T05", utc("2027-01-11 10:40")))
        self.assertEqual(outcome, "CONFLICT")
        self.assertEqual(candidate.id, "O-MODEL-7731")
        self.assertEqual(len(candidate.receipts), 2)
        self.assertEqual(sorted(c.field for c in candidate.open_conflicts), ["incoterm", "named_place"])
        self.assertEqual(candidate.state, "CONFLICT")

    def test_R01_open_conflict_blocks_acceptance(self):
        self.intake.receive(receipt_from_canon("T04", utc("2027-01-11 08:12")))
        candidate, _ = self.intake.receive(receipt_from_canon("T05", utc("2027-01-11 10:40")))
        ruling = accept(self.roster, candidate, "HOU-DESK", utc("2027-01-11 14:30"), V3, date(2027, 1, 11), "HOU-01")
        self.assertFalse(ruling.allowed)
        self.assertIsNone(candidate.acceptance)

    def test_R01_confirmation_resolves_and_acceptance_follows(self):
        self.intake.receive(receipt_from_canon("T04", utc("2027-01-11 08:12")))
        self.intake.receive(receipt_from_canon("T05", utc("2027-01-11 10:40")))
        candidate, outcome = self.intake.receive(receipt_from_canon("T09", utc("2027-01-12 14:30")))
        self.assertEqual(outcome, "RESOLVED")
        self.assertEqual(candidate.fields["incoterm"], "FCA")
        self.assertTrue(all(c.resolved_by == "RCV-MODEL-3" for c in candidate.conflicts))
        ruling = accept(self.roster, candidate, "HOU-DESK", utc("2027-01-12 15:05"), V3, date(2027, 1, 12), "HOU-01")
        self.assertTrue(ruling.allowed)
        self.assertEqual((candidate.acceptance.quote_id, candidate.acceptance.quote_version), ("Q-1844", 3))
        self.assertEqual(candidate.state, "ACCEPTED")

    def test_R01_edi_cannot_accept(self):
        """A receipt never accepts: only a holder's decision does, whatever the channel."""
        candidate, outcome = self.intake.receive(receipt("R-EDI", channel="EDI"))
        self.assertEqual(outcome, "CANDIDATE_OPENED")
        self.assertIsNone(candidate.acceptance)
        self.assertEqual(candidate.state, "RECEIVED")

    def test_R01_booking_waits_for_acceptance(self):
        """E-02: the replay books only after T10 accepted the order."""
        world = replay(stop_after="T12")
        steps = {r.step: r for r in world.trace}
        self.assertEqual(steps["T08"].outcome, "DENIED")
        self.assertEqual(steps["T10"].outcome, "ALLOWED")
        self.assertTrue(world.shipment.booked)
        self.assertIsNotNone(world.candidate.acceptance)

    def test_R01_replay_outcomes(self):
        world = replay(stop_after="T10")
        self.assertEqual({r.step: r.outcome for r in world.trace if r.step in ("T04", "T05", "T09", "T10")},
                         {"T04": "CANDIDATE_OPENED", "T05": "CONFLICT", "T09": "RESOLVED", "T10": "ALLOWED"})


@expand
class TestIntakeLinking(unittest.TestCase):
    """How a second submission links to the first."""

    CASES = [
        ("identical_copy_is_a_duplicate_receipt", [receipt("R1"), receipt("R2")], "LINKED_DUPLICATE", 0),
        ("same_receipt_twice_is_ignored", [receipt("R1"), receipt("R1")], "ALREADY_LINKED", 0),
        ("missing_field_is_not_a_conflict", [receipt("R1"), receipt("R2", quote_id=None, quote_version=None)],
         "LINKED_DUPLICATE", 0),
        ("equipment_change_is_a_conflict", [receipt("R1"), receipt("R2", equipment="20GP")], "CONFLICT", 1),
        ("quote_version_change_is_a_conflict", [receipt("R1"), receipt("R2", quote_version=2)], "CONFLICT", 1),
        ("second_conflict_on_same_field_not_doubled",
         [receipt("R1"), receipt("R2", incoterm="DAP"), receipt("R3", incoterm="EXW")], "LINKED_DUPLICATE", 1),
        ("other_po_opens_new_candidate", [receipt("R1"), receipt("R2", po="NL-44822")], "CANDIDATE_OPENED", 0),
        ("confirmation_without_match_resolves_nothing",
         [receipt("R1"), receipt("R2", incoterm="DAP"), receipt("R3", channel="CONFIRMATION", incoterm="EXW")],
         "NOT_RESOLVED", 1),
        ("confirmation_resolves_part",
         [receipt("R1"), receipt("R2", incoterm="DAP", equipment="20GP"),
          receipt("R3", channel="CONFIRMATION", incoterm="FCA", equipment=None, named_place=None, quote_id=None,
                  quote_version=None)],
         "PARTLY_RESOLVED", 1),
        ("confirmation_with_no_conflict_is_resolved", [receipt("R1"), receipt("R2", channel="CONFIRMATION")],
         "RESOLVED", 0),
    ]

    def check(self, receipts, last_outcome, open_conflicts):
        intake = Intake()
        outcome = None
        for r in receipts:
            candidate, outcome = intake.receive(r)
        self.assertEqual(outcome, last_outcome)
        self.assertEqual(len(candidate.open_conflicts), open_conflicts)

    def test_receipt_after_acceptance_is_linked_not_reopened(self):
        intake = Intake()
        candidate, _ = intake.receive(receipt("R1"))
        accept(Roster.from_canon(), candidate, "HOU-DESK", utc("2027-01-12 15:05"), V3, date(2027, 1, 12), "HOU-01")
        _, outcome = intake.receive(receipt("R2", incoterm="DAP"))
        self.assertEqual(outcome, "LINKED_AFTER_ACCEPTANCE")
        self.assertEqual(candidate.open_conflicts, [])

    def test_default_order_id(self):
        candidate, _ = Intake().receive(receipt("R1"))
        self.assertEqual(candidate.id, "O-CUS-NLC-NL-44821")


class TestQuoteBook(unittest.TestCase):

    def test_three_versions_and_their_states(self):
        self.assertEqual([(q.version, q.kind, q.status) for q in sorted(QUOTES.values(), key=lambda q: q.version)],
                         [(1, "budgetary", "superseded"), (2, "firm", "withdrawn"), (3, "firm", "issued")])

    def test_version_two_misses_the_surcharge(self):
        self.assertEqual(QUOTES[("Q-1844", 2)].missing_charges, ("PSS",))
        self.assertEqual(V3.missing_charges, ())

    def test_totals_and_invoice_events(self):
        self.assertEqual(V3.total, 5620)
        self.assertEqual(sum(c.amount for c in V3.charges_for("FREIGHT")), 4405)
        self.assertEqual(sum(c.amount for c in V3.charges_for("DESTINATION")), 1215)
        self.assertEqual(V3.valid_through, date(2027, 1, 21))


if __name__ == "__main__":
    unittest.main()
