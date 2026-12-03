"""R03: an absence leaves nothing unowned; the handover runs on a clock."""

import unittest

from tests.helpers import utc

from who_decides.deskclock import DeskCalendar
from who_decides.roster import Roster
from who_decides.scenario import replay
from who_decides.shipments import shipment_from_canon
from who_decides.work import Handovers, HandoverError, Queue, cover_absence

KEYS = ("job_ref", "quote_ref", "leg_evidence", "documents", "open_actions", "next_update", "assignee", "deputy")
FULL = {k: f"value of {k}" for k in KEYS}
GROUPS = {"GRP-HOU-IMPORT"}


def setup(owner="ORG-OES", deputy="ORG-OES-D", desk="ORG-01"):
    roster = Roster.from_canon()
    calendars = {c: DeskCalendar.from_canon(c) for c in ("HOU-01", "ORG-01")}
    return roster, Handovers(roster, calendars, KEYS, 120), shipment_from_canon(owner, deputy, desk)


class TestR03(unittest.TestCase):

    def test_R03_absence_moves_files_to_interim_owner(self):
        world = replay(stop_after="T24")
        self.assertEqual((world.shipment.owner, world.shipment.interim), ("HOU-DUTY", True))
        task = world.delivery_task()
        self.assertEqual(world.queue.owner_of(task), "HOU-DUTY")
        self.assertFalse(world.roster.is_available("HOU-OIS-A"))

    def test_R03_deputy_accepts_inside_window(self):
        world = replay(stop_after="T27")
        handover = list(world.handovers.items.values())[-1]
        self.assertEqual((handover.to_person, handover.window_end), ("HOU-OIS-JD", utc("2027-02-01 16:10")))
        self.assertEqual((handover.state, handover.accepted_by), ("ACCEPTED", "HOU-OIS-JD"))
        self.assertLessEqual(handover.accepted_at, handover.window_end)
        self.assertEqual((world.shipment.owner, world.shipment.deputy), ("HOU-OIS-JD", "HOU-OIS-A"))

    def test_R03_window_timeout_names_interim_owner(self):
        roster, handovers, shipment = setup()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        self.assertEqual(handover.window_end, utc("2027-01-18 16:00"))
        expired = handovers.expire(utc("2027-01-18 16:01"), {shipment.id: shipment})
        self.assertEqual([h.id for h in expired], [handover.id])
        self.assertEqual((handover.state, handover.interim_owner), ("EXPIRED", "HOU-DUTY"))
        self.assertEqual((shipment.owner, shipment.interim, shipment.desk), ("HOU-DUTY", True, "HOU-01"))

    def test_R03_acceptance_at_the_window_end_counts(self):
        roster, handovers, shipment = setup()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        self.assertEqual(handovers.expire(utc("2027-01-18 16:00"), {shipment.id: shipment}), [])
        self.assertEqual(handovers.accept(handover, shipment, "HOU-OIS-A", utc("2027-01-18 16:00"), dict(FULL)),
                         "ACCEPTED")

    def test_R03_late_acceptance_finds_expired_handover(self):
        roster, handovers, shipment = setup()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        outcome = handovers.accept(handover, shipment, "HOU-OIS-A", utc("2027-01-18 16:30"), dict(FULL))
        self.assertEqual(outcome, "EXPIRED")
        self.assertEqual(shipment.owner, "HOU-DUTY")

    def test_R03_sender_keeps_custody_until_acceptance(self):
        roster, handovers, shipment = setup()
        handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        self.assertEqual(handovers.expire(utc("2027-01-18 15:59"), {shipment.id: shipment}), [])
        self.assertEqual(shipment.owner, "ORG-OES")

    def test_R03_deputy_escalates_above_own_limit(self):
        world = replay(stop_after="T30")
        row = next(r for r in world.trace if r.step == "T30")
        self.assertEqual(row.outcome, "ESCALATED")

    def test_R03_deputy_does_not_inherit_primary_limit(self):
        """E-08: John Doe deputizes for the Duty Lead (limit 1,000) but spends under his own 250."""
        from who_decides import authority
        roster = Roster.from_canon()
        shipment = shipment_from_canon("HOU-OIS-JD", "HOU-DUTY", "HOU-01")
        ruling = authority.check(roster, "HOU-OIS-JD", "APPROVE_RECOVERY_SPEND", shipment=shipment,
                                 amount_usd=400, customer_pays=False)
        self.assertFalse(ruling.allowed)
        self.assertEqual(ruling.escalate_to, ("HOU-DESK",))

    def test_R03_replay_outcomes(self):
        world = replay(stop_after="T30")
        wanted = ("T19", "T20", "T23", "T24", "T25", "T26", "T27", "T28", "T30")
        self.assertEqual({r.step: r.outcome for r in world.trace if r.step in wanted},
                         {"T19": "SENT", "T20": "ACCEPTED", "T23": "NOTED", "T24": "INTERIM", "T25": "ALLOWED",
                          "T26": "ANSWERED", "T27": "ACCEPTED", "T28": "DONE", "T30": "ESCALATED"})

    def test_duty_lead_answers_from_the_record(self):
        world = replay(stop_after="T26")
        self.assertEqual(world.answers, [{"owner": "HOU-DUTY", "last_verified": "DEPARTED",
                                          "next_action": "BOOK_DELIVERY", "next_action_owner": "HOU-OIS-JD",
                                          "scope": "Q-1844"}])

    def test_bystander_refers_the_caller_to_the_owner(self):
        world = replay(stop_after="T25")
        from who_decides.scenario import HANDLERS
        self.assertEqual(HANDLERS["ANSWER_CALL"](world, {"actor": "HOU-INT"}, utc("2027-02-01 14:20")),
                         "REFER_TO_OWNER")


class TestHandoverRules(unittest.TestCase):

    def test_incomplete_checklist_is_refused(self):
        _, handovers, shipment = setup()
        partial = dict(FULL, deputy="")
        with self.assertRaisesRegex(HandoverError, "deputy"):
            handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), partial)

    def test_only_the_owner_sends(self):
        _, handovers, shipment = setup()
        with self.assertRaises(HandoverError):
            handovers.send(shipment, "ORG-OES-D", "HOU-01", utc("2027-01-18 12:00"), FULL)

    def test_read_back_must_match(self):
        _, handovers, shipment = setup()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        outcome = handovers.accept(handover, shipment, "HOU-OIS-A", utc("2027-01-18 14:50"), dict(FULL, documents="?"))
        self.assertEqual(outcome, "READ_BACK_MISMATCH")
        self.assertEqual(shipment.owner, "ORG-OES")

    def test_unqualified_receiver_refused(self):
        _, handovers, shipment = setup()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        self.assertEqual(handovers.accept(handover, shipment, "HOU-INT", utc("2027-01-18 14:50"), dict(FULL)),
                         "REFUSED")

    def test_accepted_handover_cannot_be_accepted_again(self):
        _, handovers, shipment = setup()
        handover = handovers.send(shipment, "ORG-OES", "HOU-01", utc("2027-01-18 12:00"), FULL)
        self.assertEqual(handovers.accept(handover, shipment, "HOU-OIS-A", utc("2027-01-18 14:50"), dict(FULL)),
                         "ACCEPTED")
        self.assertEqual(handovers.accept(handover, shipment, "HOU-OIS-JD", utc("2027-01-18 15:00"), dict(FULL)),
                         "ACCEPTED")
        self.assertEqual(shipment.owner, "HOU-OIS-A")


class TestQueue(unittest.TestCase):

    def setUp(self):
        self.roster = Roster.from_canon()
        self.queue = Queue(self.roster, GROUPS)

    def test_group_item_is_owned_by_the_duty_lead(self):
        task, created = self.queue.open("ARRIVAL", "S-1", "HOU-01", "GRP-HOU-IMPORT", None,
                                         utc("2027-02-01 16:00"), utc("2027-02-01 14:00"))
        self.assertTrue(created)
        self.assertEqual(self.queue.owner_of(task), "HOU-DUTY")

    def test_dedupe_returns_open_task(self):
        first, _ = self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 16:00"),
                                   utc("2027-02-01 14:00"), dedupe_key="k")
        second, created = self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 16:00"),
                                          utc("2027-02-01 14:05"), dedupe_key="k")
        self.assertIs(first, second)
        self.assertFalse(created)

    def test_dedupe_opens_new_after_done(self):
        first, _ = self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 16:00"),
                                   utc("2027-02-01 14:00"), dedupe_key="k")
        self.queue.close("HOU-OIS-A", first, utc("2027-02-01 15:00"), "EV-1")
        _, created = self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 18:00"),
                                     utc("2027-02-01 16:00"), dedupe_key="k")
        self.assertTrue(created)

    def test_close_needs_owner_and_evidence(self):
        task, _ = self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 16:00"),
                                  utc("2027-02-01 14:00"))
        self.assertEqual(self.queue.close("HOU-OIS-JD", task, utc("2027-02-01 15:00"), "EV"), "NOT_OWNER")
        self.assertEqual(self.queue.close("HOU-OIS-A", task, utc("2027-02-01 15:00"), ""), "NO_EVIDENCE")
        self.assertEqual(self.queue.close("HOU-OIS-A", task, utc("2027-02-01 15:00"), "EV"), "DONE")
        self.assertEqual(self.queue.close("HOU-OIS-A", task, utc("2027-02-01 15:01"), "EV"), "ALREADY_DONE")

    def test_overdue_goes_to_the_duty_lead(self):
        task, _ = self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 16:00"),
                                  utc("2027-02-01 14:00"))
        self.assertEqual(self.queue.overdue(utc("2027-02-01 15:59")), [])
        self.assertEqual(self.queue.overdue(utc("2027-02-01 16:01")), [(task, "HOU-DUTY")])

    def test_task_due_now_is_not_yet_overdue(self):
        self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 16:00"), utc("2027-02-01 14:00"))
        self.assertEqual(self.queue.overdue(utc("2027-02-01 16:00")), [])

    def test_absent_assignee_hands_the_task_to_the_duty_lead(self):
        task, _ = self.queue.open("X", "S-1", "HOU-01", "HOU-OIS-A", None, utc("2027-02-01 16:00"),
                                  utc("2027-02-01 14:00"))
        self.roster.mark_unavailable("HOU-OIS-A", utc("2027-02-01 14:30"))
        self.assertEqual(self.queue.owner_of(task), "HOU-DUTY")

    def test_assignment_refused_for_unqualified_person(self):
        task, _ = self.queue.open("X", "S-1", "HOU-01", "GRP-HOU-IMPORT", None, utc("2027-02-01 16:00"),
                                  utc("2027-02-01 14:00"))
        ruling = self.queue.assign("HOU-DUTY", task, "HOU-INT", utc("2027-02-01 14:05"))
        self.assertFalse(ruling.allowed)
        self.assertEqual(task.assignee, "GRP-HOU-IMPORT")

    def test_absence_needs_a_lead(self):
        shipment = shipment_from_canon("HOU-OIS-A", "HOU-OIS-JD", "HOU-01")
        ruling, covered = cover_absence(self.roster, self.queue, "HOU-OIS-JD", "HOU-OIS-A", "HOU-01", [shipment],
                                        utc("2027-02-01 14:05"))
        self.assertFalse(ruling.allowed)
        self.assertEqual(covered, [])
        self.assertTrue(self.roster.is_available("HOU-OIS-A"))

    def test_absence_without_files_covers_nothing(self):
        shipment = shipment_from_canon("HOU-OIS-JD", "HOU-OIS-A", "HOU-01")
        ruling, covered = cover_absence(self.roster, self.queue, "HOU-DUTY", "HOU-OIS-A", "HOU-01", [shipment],
                                        utc("2027-02-01 14:05"))
        self.assertTrue(ruling.allowed)
        self.assertEqual(covered, [])


if __name__ == "__main__":
    unittest.main()
