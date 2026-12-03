"""R02 and R02b: evidence before a customer fact; a dead feed is IT's."""

import dataclasses
import unittest

from tests.helpers import expand, utc

from who_decides.scenario import replay
from who_decides.shipments import (Feed, IncidentLog, PartnerEvent, apply, event_from_canon, route_overdue,
                                   rules_from_canon, shipment_from_canon, verify)

RULES = rules_from_canon()


def booked():
    world = replay(stop_after="T12")
    return world, world.shipment


def good_pickup(**changes):
    return dataclasses.replace(event_from_canon("T16"), **changes)


class TestR02(unittest.TestCase):

    def test_R02_wrong_pickup_is_quarantined(self):
        _, shipment = booked()
        verdict = verify(shipment, event_from_canon("T13"), RULES)
        self.assertEqual(verdict.status, "QUARANTINED")
        self.assertEqual(verdict.reasons, ("SHIPMENT_REF_MISMATCH", "CONTAINER_MISMATCH"))
        self.assertIsNone(apply(shipment, event_from_canon("T13"), verdict))
        self.assertNotIn("PICKED_UP", shipment.milestones)

    def test_R02_one_exception_with_due_before_cutoff(self):
        world = replay(stop_after="T13")
        exceptions = [t for t in world.queue.tasks.values() if t.kind == "EXCEPTION"]
        self.assertEqual(len(exceptions), 1)
        task = exceptions[0]
        self.assertEqual((task.assignee, task.deputy), ("ORG-OES", "ORG-OES-D"))
        self.assertEqual(task.due, utc("2027-01-14 15:10"))
        self.assertLess(task.due, world.shipment.legs["L1"].cutoff)

    def test_R02_repeat_report_does_not_open_a_second_exception(self):
        world = replay(stop_after="T13")
        from who_decides.scenario import HANDLERS
        HANDLERS["PARTNER_EVENT"](world, {"id": "T13"}, utc("2027-01-14 13:20"))
        self.assertEqual(sum(1 for t in world.queue.tasks.values() if t.kind == "EXCEPTION"), 1)

    def test_R02_customer_view_keeps_last_verified_fact(self):
        world = replay(stop_after="T15")
        self.assertEqual(world.shipment.last_verified(), ("BOOKED", None))
        sent = world.notices.customer_visible("S-MODEL-7731")
        self.assertEqual([n.last_verified for n in sent], ["BOOKED"])

    def test_R02_corrected_cmr_verifies_and_closes(self):
        world = replay(stop_after="T16")
        self.assertIn("PICKED_UP", world.shipment.milestones)
        task = next(t for t in world.queue.tasks.values() if t.kind == "EXCEPTION")
        self.assertEqual((task.state, task.evidence), ("DONE", "TRK-VMH|PICKUP|MODEL-CNTR-0418|20270115T0540Z"))

    def test_R02_replay_outcomes(self):
        world = replay(stop_after="T16")
        self.assertEqual({r.step: r.outcome for r in world.trace if r.step in ("T13", "T14", "T15", "T16")},
                         {"T13": "QUARANTINED", "T14": "ALLOWED", "T15": "SENT", "T16": "VERIFIED"})


@expand
class TestVerificationReasons(unittest.TestCase):
    """Each way a partner event can fail to match, alone."""

    CASES = [
        ("good_event_verifies", {}, "VERIFIED", ()),
        ("wrong_shipment_ref", {"refs": {"shipment": "S-MODEL-7712"}}, "QUARANTINED", ("SHIPMENT_REF_MISMATCH",)),
        ("wrong_booking_ref", {"refs": {"booking": "BKG-OTHER"}}, "QUARANTINED", ("BOOKING_MISMATCH",)),
        ("wrong_container", {"container": "MODEL-CNTR-0406"}, "QUARANTINED", ("CONTAINER_MISMATCH",)),
        ("wrong_leg", {"leg": "L3"}, "QUARANTINED", ("LEG_MISMATCH",)),
        ("unassigned_source", {"source": "TRK-FEN"}, "QUARANTINED", ("SOURCE_NOT_ASSIGNED",)),
        ("wrong_place", {"location": "Antwerp"}, "QUARANTINED", ("LOCATION_MISMATCH",)),
        ("actual_after_receipt", {"actual": utc("2027-01-15 06:00")}, "QUARANTINED", ("ACTUAL_AFTER_RECEIPT",)),
        ("unknown_kind", {"kind": "TELEPORT"}, "QUARANTINED", ("UNKNOWN_KIND",)),
        ("no_leg_given_is_inferred", {"leg": None}, "VERIFIED", ()),
    ]

    def check(self, changes, status, reasons):
        _, shipment = booked()
        verdict = verify(shipment, good_pickup(**changes), RULES)
        self.assertEqual((verdict.status, verdict.reasons), (status, reasons))


class TestOrderingAndDuplicates(unittest.TestCase):

    def test_gate_in_before_pickup_is_out_of_order(self):
        _, shipment = booked()
        verdict = verify(shipment, event_from_canon("T17"), RULES)
        self.assertEqual(verdict.reasons, ("OUT_OF_ORDER",))

    def test_gate_in_earlier_than_pickup_is_out_of_order(self):
        _, shipment = booked()
        apply(shipment, good_pickup(), verify(shipment, good_pickup(), RULES))
        early = dataclasses.replace(event_from_canon("T17"), actual=utc("2027-01-15 05:00"))
        self.assertEqual(verify(shipment, early, RULES).reasons, ("OUT_OF_ORDER",))

    def test_same_event_twice_is_a_duplicate(self):
        _, shipment = booked()
        apply(shipment, good_pickup(), verify(shipment, good_pickup(), RULES))
        self.assertEqual(verify(shipment, good_pickup(), RULES).status, "DUPLICATE")

    def test_conflicting_actual_never_overwrites(self):
        _, shipment = booked()
        apply(shipment, good_pickup(), verify(shipment, good_pickup(), RULES))
        later = good_pickup(actual=utc("2027-01-15 05:42"))
        verdict = verify(shipment, later, RULES)
        self.assertEqual(verdict.reasons, ("CONFLICTS_WITH_VERIFIED",))
        self.assertEqual(shipment.milestones["PICKED_UP"].actual, utc("2027-01-15 05:40"))

    def test_last_verified_follows_latest_milestone(self):
        world = replay(stop_after="T18")
        self.assertEqual(world.shipment.last_verified()[0], "DEPARTED")

    def test_unbooked_shipment_reads_accepted(self):
        shipment = shipment_from_canon("ORG-OES", None, "ORG-01")
        self.assertEqual(shipment.last_verified(), ("ACCEPTED", None))
        self.assertEqual(shipment.operators(), {"ORG-OES"})

    def test_evidence_id_is_stable(self):
        self.assertEqual(good_pickup().evidence_id, "TRK-VMH|PICKUP|MODEL-CNTR-0418|20270115T0540Z")

    def test_partner_event_is_plain_data(self):
        self.assertIsInstance(good_pickup(), PartnerEvent)


class TestR02b(unittest.TestCase):

    def test_R02b_dead_feed_routes_to_it(self):
        feed = Feed("CAR-ASH-FEED", utc("2027-02-02 05:00"), in_error=True)
        self.assertEqual(route_overdue(feed, utc("2027-02-02 12:00"), 120), "IT")

    def test_R02b_silent_feed_past_threshold_routes_to_it(self):
        feed = Feed("CAR-ASH-FEED", utc("2027-02-02 05:00"))
        self.assertEqual(route_overdue(feed, utc("2027-02-02 07:01"), 120), "IT")

    def test_feed_in_error_is_dead_even_with_a_fresh_heartbeat(self):
        feed = Feed("CAR-ASH-FEED", utc("2027-02-02 06:55"), in_error=True)
        self.assertEqual(route_overdue(feed, utc("2027-02-02 07:00"), 120), "IT")

    def test_R02b_quiet_healthy_feed_stays_with_operations(self):
        feed = Feed("CAR-ASH-FEED", utc("2027-02-02 11:00"))
        self.assertEqual(route_overdue(feed, utc("2027-02-02 12:00"), 120), "OPERATIONS")
        self.assertEqual(route_overdue(feed, utc("2027-02-02 13:00"), 120), "OPERATIONS")

    def test_R02b_one_incident_names_all_shipments(self):
        log = IncidentLog()
        feed = Feed("CAR-ASH-FEED", utc("2027-02-02 05:00"), in_error=True)
        first, opened = log.report(feed, "S-MODEL-7731", utc("2027-02-02 12:00"))
        second, extended = log.report(feed, "S-MODEL-7712", utc("2027-02-02 12:05"))
        third, unchanged = log.report(feed, "S-MODEL-7731", utc("2027-02-02 12:10"))
        self.assertEqual((opened, extended, unchanged), ("OPENED", "EXTENDED", "UNCHANGED"))
        self.assertIs(first, second)
        self.assertIs(second, third)
        self.assertEqual(first.shipments, ["S-MODEL-7731", "S-MODEL-7712"])
        self.assertEqual(first.informed, "Operations")

    def test_R02b_feed_incident_leaves_customer_fact(self):
        world = replay(stop_after="T30")
        before = world.shipment.last_verified()
        IncidentLog().report(Feed("CAR-ASH-FEED", utc("2027-02-01 10:00"), in_error=True), world.shipment.id,
                             utc("2027-02-01 16:00"))
        self.assertEqual(world.shipment.last_verified(), before)


if __name__ == "__main__":
    unittest.main()
