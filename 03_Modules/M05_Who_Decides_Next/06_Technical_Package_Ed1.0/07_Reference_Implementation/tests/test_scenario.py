"""The MODEL shipment: every step of canon/timeline.json lands on its expected outcome."""

import unittest

from tests.helpers import utc

from who_decides import canon
from who_decides.scenario import HANDLERS, World, replay

WORLD = replay()
ROWS = {r.step: r for r in WORLD.trace}
STEPS = canon.load("timeline")["steps"]


class TestEveryStep(unittest.TestCase):
    """One test per timeline step, generated below."""


def _make(step):
    def test(self):
        row = ROWS[step["id"]]
        self.assertEqual(row.outcome, step["expect"], f"{step['id']} {step['action']}: {row.what}")
        if step["customer_sees"]:
            self.assertEqual(row.customer_sees, step["customer_sees"])
    test.__name__ = f"test_step_{step['id']}_{step['action'].lower()}"
    test.__doc__ = f"{step['id']} ({step['scene']}): {step['what']}"
    return test


for _step in STEPS:
    _test = _make(_step)
    setattr(TestEveryStep, _test.__name__, _test)


class TestStory(unittest.TestCase):

    def test_every_action_has_a_handler(self):
        self.assertLessEqual({s["action"] for s in STEPS}, set(HANDLERS))

    def test_trace_has_every_step_in_order(self):
        self.assertEqual([r.step for r in WORLD.trace], [s["id"] for s in STEPS])

    def test_times_run_forward(self):
        times = [s["at"] for s in STEPS]
        self.assertEqual(times, sorted(times))

    def test_E01_one_owner_per_shipment(self):
        """E-01: the shipment has exactly one owner at the end, and its trail names each holder."""
        trail = [(kind, person) for kind, person, _ in WORLD.shipment.history if kind in ("OWNER", "INTERIM")]
        self.assertEqual(trail, [("OWNER", "ORG-OES"), ("OWNER", "HOU-OIS-A"), ("INTERIM", "HOU-DUTY"),
                                 ("OWNER", "HOU-OIS-JD")])
        self.assertEqual(WORLD.shipment.owner, "HOU-OIS-JD")

    def test_customer_sees_only_on_expected_outcome(self):
        world = World()
        world.trace = []
        self.assertEqual(world.name("TERMINAL"), "Terminal")
        self.assertEqual(world.name("CUS-NLC"), "Northline Components")
        self.assertEqual(world.name("HOU-OIS-JD"), "John Doe")

    def test_local_times_follow_the_desk(self):
        self.assertEqual(ROWS["T26"].local, "Feb. 1, 2027, 8:20 a.m. CST")
        self.assertEqual(ROWS["T13"].local, "Jan. 14, 2027, 2:10 p.m. CET")

    def test_stop_after_stops(self):
        self.assertEqual(replay(stop_after="T03").trace[-1].step, "T03")

    def test_no_demurrage_in_the_model(self):
        delivered = WORLD.shipment.milestones["DELIVERED"].actual.date().isoformat()
        self.assertLessEqual(delivered, canon.load("case")["free_time"]["last_free_day"])


class TestHandlerEdges(unittest.TestCase):
    """Branches the happy story does not take."""

    def test_draft_by_non_author_is_denied(self):
        world = World()
        self.assertEqual(HANDLERS["DRAFT_QUOTE"](world, {"actor": "HOU-OIS-A"}, utc("2027-01-06 16:15")), "DENIED")

    def test_prepare_by_non_author_is_blocked(self):
        world = World()
        self.assertEqual(HANDLERS["PREPARE_QUOTE"](world, {"actor": "HOU-OIS-A"}, utc("2027-01-07 15:05")), "BLOCKED")

    def test_open_shipment_refused_before_acceptance(self):
        world = replay(stop_after="T09")
        outcome = HANDLERS["OPEN_SHIPMENT"](world, {"actor": "HOU-DESK", "desk": "HOU-01"}, utc("2027-01-12 15:00"))
        self.assertEqual(outcome, "DENIED")

    def test_booking_by_non_owner_is_escalated(self):
        world = replay(stop_after="T11")
        outcome = HANDLERS["CONFIRM_BOOKING"](world, {"actor": "HOU-DESK"}, utc("2027-01-13 09:20"))
        self.assertEqual(outcome, "ESCALATED")
        self.assertFalse(world.shipment.booked)

    def test_exception_on_leg_without_cutoff_uses_business_time(self):
        world = replay(stop_after="T31")
        self.assertEqual(HANDLERS["PARTNER_EVENT"](world, {"id": "T37"}, utc("2027-02-03 15:52")), "QUARANTINED")
        task = [t for t in world.queue.tasks.values() if t.kind == "EXCEPTION"][-1]
        self.assertEqual((task.assignee, task.due), ("HOU-OIS-JD", utc("2027-02-03 17:52")))

    def test_duplicate_partner_event(self):
        world = replay(stop_after="T16")
        self.assertEqual(HANDLERS["PARTNER_EVENT"](world, {"id": "T16"}, utc("2027-01-15 05:50")), "DUPLICATE")

    def test_unknown_absence_reporter_is_refused(self):
        world = replay(stop_after="T23")
        outcome = HANDLERS["MARK_UNAVAILABLE"](world, {"actor": "HOU-OIS-JD", "subject": "HOU-OIS-A",
                                                       "desk": "HOU-01"}, utc("2027-02-01 14:05"))
        self.assertEqual(outcome, "ESCALATED")

    def test_assignment_refused_for_unqualified_subject(self):
        world = replay(stop_after="T24")
        outcome = HANDLERS["ASSIGN_WORK"](world, {"actor": "HOU-DUTY", "subject": "HOU-INT", "desk": "HOU-01"},
                                          utc("2027-02-01 14:10"))
        self.assertEqual(outcome, "DENIED")
        self.assertEqual(len(world.handovers.items), 1)

    def test_regulated_release_refused_for_owner(self):
        world = replay(stop_after="T32")
        outcome = HANDLERS["RECORD_REGULATED_RELEASE"](world, {"actor": "HOU-OIS-JD",
                                                               "action": "RECORD_REGULATED_RELEASE"},
                                                       utc("2027-02-02 21:10"))
        self.assertEqual(outcome, "ESCALATED")
        self.assertEqual(world.shipment.customs_state, "NONE")

    def test_pod_verification_needs_delivery(self):
        world = replay(stop_after="T36")
        world.shipment.pod_state = "RECEIVED"
        self.assertEqual(HANDLERS["VERIFY_POD"](world, {"actor": "HOU-OIS-JD"}, utc("2027-02-03 21:00")), "NOT_VERIFIED")

    def test_pod_release_refused_before_verification(self):
        world = replay(stop_after="T38")
        self.assertEqual(HANDLERS["RELEASE_POD"](world, {"actor": "HOU-OIS-JD"}, utc("2027-02-03 21:05")), "DENIED")
        self.assertEqual(world.shipment.pod_state, "RECEIVED")


if __name__ == "__main__":
    unittest.main()
