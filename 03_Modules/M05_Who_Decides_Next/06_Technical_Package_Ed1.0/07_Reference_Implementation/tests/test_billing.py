"""R04: each invoice event after its own evidence, released once by Finance."""

import unittest

from tests.helpers import utc

from who_decides import canon
from who_decides.billing import Billing, accruals_matched, missing_prerequisites
from who_decides.orders import quote_book_from_canon
from who_decides.roster import Roster
from who_decides.scenario import replay
from who_decides.work import Queue

V3 = quote_book_from_canon()[("Q-1844", 3)]
CASE = canon.load("case")
BILLING_CONTACT = CASE["customer"]["billing_contact"]
DUE = utc("2027-02-05 16:00")


def fresh(stop):
    world = replay(stop_after=stop)
    billing = Billing(world.roster, world.queue)
    billing.open_events(world.shipment, V3, CASE["invoices"])
    return world, billing


class TestR04(unittest.TestCase):

    def test_R04_destination_event_waits_for_delivery_and_pod(self):
        world, billing = fresh("T37")
        event = billing.events["INV-MODEL-2"]
        self.assertEqual(missing_prerequisites(event, world.shipment), ["POD_VERIFIED"])
        self.assertEqual(billing.mark_ready("HOU-BIL", event, world.shipment, CASE["accruals"], utc("2027-02-03 16:00"),
                                            DUE), "NOT_READY")
        world2, billing2 = fresh("T32")
        self.assertEqual(missing_prerequisites(billing2.events["INV-MODEL-2"], world2.shipment),
                         ["DELIVERED", "POD_VERIFIED"])

    def test_R04_freight_event_waits_for_departure(self):
        world, billing = fresh("T17")
        self.assertEqual(missing_prerequisites(billing.events["INV-MODEL-1"], world.shipment), ["DEPARTED"])

    def test_R04_ready_creates_task_not_invoice(self):
        world, billing = fresh("T20")
        event = billing.events["INV-MODEL-1"]
        before = len(world.queue.tasks)
        self.assertEqual(billing.mark_ready("HOU-BIL", event, world.shipment, CASE["accruals"], utc("2027-01-18 16:30"),
                                            DUE), "READY")
        self.assertEqual(event.state, "READY")
        self.assertIsNone(event.released_at)
        task = list(world.queue.tasks.values())[-1]
        self.assertEqual(len(world.queue.tasks), before + 1)
        self.assertEqual((task.kind, task.assignee, task.deputy), ("RELEASE_INVOICE", "HOU-FAP", "HOU-FAP2"))

    def test_R04_operator_cannot_release(self):
        world = replay(stop_after="T21")
        event = world.billing.events["INV-MODEL-1"]
        for actor in ("ORG-OES", "HOU-OIS-A", "HOU-BIL", "HOU-DESK"):
            outcome = world.billing.release(actor, event, world.shipment, BILLING_CONTACT, [BILLING_CONTACT],
                                            utc("2027-01-19 17:00"))
            self.assertEqual(outcome, "DENIED", actor)
        self.assertEqual(event.state, "READY")
        self.assertEqual([a[4] for a in world.billing.audit], ["ESCALATED"] * 4)

    def test_R04_wrong_recipient_refused(self):
        world = replay(stop_after="T21")
        event = world.billing.events["INV-MODEL-1"]
        outcome = world.billing.release("HOU-FAP", event, world.shipment, CASE["customer"]["operations_contact"],
                                        [BILLING_CONTACT], utc("2027-01-19 17:00"))
        self.assertEqual(outcome, "DENIED")

    def test_R04_release_is_once(self):
        world = replay(stop_after="T22")
        event = world.billing.events["INV-MODEL-1"]
        self.assertEqual(world.billing.release("HOU-FAP", event, world.shipment, BILLING_CONTACT, [BILLING_CONTACT],
                                               utc("2027-01-19 17:05")), "ALREADY_RELEASED")
        self.assertEqual((event.released_by, event.recipient, event.amount), ("HOU-FAP", BILLING_CONTACT, 4405))

    def test_R04_replay_outcomes(self):
        world = replay()
        self.assertEqual({r.step: r.outcome for r in world.trace if r.step in ("T21", "T22", "T41", "T42")},
                         {"T21": "READY", "T22": "RELEASED", "T41": "READY", "T42": "RELEASED"})
        self.assertEqual([(e.id, e.amount, e.state) for e in world.billing.events.values()],
                         [("INV-MODEL-1", 4405, "RELEASED"), ("INV-MODEL-2", 1215, "RELEASED")])

    def test_operations_cannot_mark_ready(self):
        world, billing = fresh("T20")
        self.assertEqual(billing.mark_ready("HOU-OIS-A", billing.events["INV-MODEL-1"], world.shipment,
                                            CASE["accruals"], utc("2027-01-18 16:30"), DUE), "DENIED")

    def test_accrual_mismatch_holds_the_event(self):
        world, billing = fresh("T20")
        accruals = {"OFR": {"accrued": 2150, "invoiced": 2300, "tolerance_usd": 25}}
        self.assertEqual(billing.mark_ready("HOU-BIL", billing.events["INV-MODEL-1"], world.shipment, accruals,
                                            utc("2027-01-18 16:30"), DUE), "ACCRUAL_MISMATCH")

    def test_marking_ready_twice_keeps_one_task(self):
        world, billing = fresh("T20")
        event = billing.events["INV-MODEL-1"]
        billing.mark_ready("HOU-BIL", event, world.shipment, CASE["accruals"], utc("2027-01-18 16:30"), DUE)
        count = len(world.queue.tasks)
        self.assertEqual(billing.mark_ready("HOU-BIL", event, world.shipment, CASE["accruals"], utc("2027-01-18 16:40"),
                                            DUE), "READY")
        self.assertEqual(len(world.queue.tasks), count)

    def test_first_readiness_time_stands(self):
        world, billing = fresh("T20")
        event = billing.events["INV-MODEL-1"]
        billing.mark_ready("HOU-BIL", event, world.shipment, CASE["accruals"], utc("2027-01-18 16:30"), DUE)
        billing.mark_ready("HOU-BIL", event, world.shipment, CASE["accruals"], utc("2027-01-18 16:40"), DUE)
        self.assertEqual(event.ready_at, utc("2027-01-18 16:30"))

    def test_released_event_is_not_marked_ready_again(self):
        world = replay(stop_after="T22")
        event = world.billing.events["INV-MODEL-1"]
        self.assertEqual(world.billing.mark_ready("HOU-BIL", event, world.shipment, CASE["accruals"],
                                                  utc("2027-01-19 18:00"), DUE), "RELEASED")
        self.assertEqual(event.state, "RELEASED")

    def test_accruals_within_tolerance(self):
        self.assertTrue(accruals_matched({"DLV": {"accrued": 640, "invoiced": 660, "tolerance_usd": 25}}, ["DLV"]))
        self.assertFalse(accruals_matched({"DLV": {"accrued": 640, "invoiced": 670, "tolerance_usd": 25}}, ["DLV"]))
        self.assertTrue(accruals_matched({"DLV": {"accrued": 640, "invoiced": 665, "tolerance_usd": 25}}, ["DLV"]))
        self.assertFalse(accruals_matched({}, ["DLV"]))

    def test_unaccepted_order_has_no_freight_event(self):
        world, billing = fresh("T20")
        world.shipment.order_accepted = False
        self.assertIn("ORDER_ACCEPTED", missing_prerequisites(billing.events["INV-MODEL-1"], world.shipment))

    def test_released_pod_counts_as_verified(self):
        world = replay(stop_after="T40")
        self.assertEqual(world.shipment.pod_state, "RELEASED")
        self.assertEqual(missing_prerequisites(world.billing.events["INV-MODEL-2"], world.shipment), [])

    def test_roster_finance_queue_owner(self):
        roster = Roster.from_canon()
        queue = Queue(roster, set())
        task, _ = queue.open("RELEASE_INVOICE", "S-1", "HOU-FIN", "HOU-FAP", "HOU-FAP2", DUE, DUE)
        self.assertEqual(queue.owner_of(task), "HOU-FAP")


if __name__ == "__main__":
    unittest.main()
