"""R05: one customer voice, verified facts only, no second customer fact."""

import unittest

from tests.helpers import utc

from who_decides.notices import NoticeDesk
from who_decides.scenario import replay

AT = utc("2027-02-01 15:00")
NEXT = utc("2027-02-02 17:00")
TO = "logistics@northline-model.example.org"
WORLD = replay(stop_after="T28")


def desk_and_shipment():
    """John Doe owns the file; the last verified fact on the record is DEPARTED."""
    world = replay(stop_after="T28")
    return world.roster, NoticeDesk(world.roster), world.shipment


def draft(desk, shipment, sender="HOU-OIS-JD", fact="DEPARTED", nxt=NEXT, underway="booked",
          commercial=False, kind="OPERATIONAL", at=AT):
    return desk.draft(shipment, sender, kind, fact, underway, nxt, TO, at, commercial=commercial)


class TestR05(unittest.TestCase):

    def test_R05_only_owner_may_speak(self):
        _, desk, shipment = desk_and_shipment()
        for sender in ("HOU-AM", "HOU-DUTY", "HOU-OCD", "HOU-OIS-A"):
            fresh = NoticeDesk(desk.roster)
            self.assertEqual(draft(fresh, shipment, sender=sender).state, "BLOCKED", sender)
        self.assertEqual(draft(desk, shipment).state, "DRAFT")

    def test_R05_second_draft_goes_to_review(self):
        _, desk, shipment = desk_and_shipment()
        first = draft(desk, shipment)
        desk.send(first, "HOU-OIS-JD", AT)
        second = draft(desk, shipment, underway="a different wording")
        self.assertEqual((second.state, second.reason), ("REVIEW", "second draft on the same fact"))
        other_voice = draft(desk, shipment, sender="HOU-AM")
        self.assertEqual(other_voice.state, "REVIEW")
        self.assertEqual(desk.send(second, "HOU-OIS-JD", AT), "REVIEW")

    def test_R05_retry_creates_no_second_fact(self):
        _, desk, shipment = desk_and_shipment()
        first = draft(desk, shipment)
        self.assertEqual(desk.send(first, "HOU-OIS-JD", AT), "SENT")
        again = draft(desk, shipment)
        self.assertIs(again, first)
        self.assertEqual(desk.send(again, "HOU-OIS-JD", AT), "ALREADY_SENT")
        self.assertEqual(len(desk.customer_visible(shipment.id)), 1)

    def test_R05_unverified_fact_blocked(self):
        _, desk, shipment = desk_and_shipment()
        notice = draft(desk, shipment, fact="ARRIVED")
        self.assertEqual((notice.state, notice.reason), ("BLOCKED", "the update must state the last verified fact"))

    def test_R05_commercial_content_blocked(self):
        _, desk, shipment = desk_and_shipment()
        notice = draft(desk, shipment, commercial=True)
        self.assertEqual(notice.state, "BLOCKED")
        self.assertIn("Account Owner", notice.reason)

    def test_R05_replay_outcomes(self):
        world = replay()
        self.assertEqual({r.step: r.outcome for r in world.trace if r.step in ("T15", "T29", "T34", "T36")},
                         {"T15": "SENT", "T29": "SENT", "T34": "SENT", "T36": "SENT"})
        senders = [n.sender for n in world.notices.customer_visible("S-MODEL-7731")]
        self.assertEqual(senders, ["ORG-OES", "HOU-OIS-JD", "HOU-OIS-JD", "HOU-OIS-JD"])

    def test_next_update_must_be_in_the_future(self):
        _, desk, shipment = desk_and_shipment()
        self.assertEqual(draft(desk, shipment, nxt=AT).state, "BLOCKED")
        self.assertEqual(draft(NoticeDesk(desk.roster), shipment, nxt=None).state, "BLOCKED")

    def test_notice_needs_sender_approval(self):
        """E-15: the sender approves the draft; nobody else sends it."""
        _, desk, shipment = desk_and_shipment()
        notice = draft(desk, shipment)
        self.assertEqual(desk.send(notice, "HOU-DUTY", AT), "NOT_APPROVED")
        self.assertEqual(notice.state, "DRAFT")

    def test_receipt_notice_only_from_intake_and_only_the_order_state(self):
        world = replay(stop_after="T05")
        desk = NoticeDesk(world.roster)
        ok = desk.draft(world.candidate, "HOU-INT", "RECEIPT", "RECEIVED_NOT_ACCEPTED", "checking", None, TO, AT)
        no = NoticeDesk(world.roster).draft(world.candidate, "HOU-OIS-JD", "RECEIPT", "RECEIVED_NOT_ACCEPTED",
                                            "checking", None, TO, AT)
        wrong = NoticeDesk(world.roster).draft(world.candidate, "HOU-INT", "RECEIPT", "ACCEPTED", "done", None,
                                               TO, AT)
        self.assertEqual((ok.state, no.state, wrong.state), ("DRAFT", "BLOCKED", "BLOCKED"))

    def test_blocked_draft_does_not_block_a_correct_one(self):
        _, desk, shipment = desk_and_shipment()
        draft(desk, shipment, sender="HOU-AM")
        self.assertEqual(draft(desk, shipment).state, "DRAFT")

    def test_content_tuple_and_record_key(self):
        _, desk, shipment = desk_and_shipment()
        notice = draft(desk, shipment)
        self.assertEqual(notice.content, ("DEPARTED", "booked", NEXT))
        self.assertEqual(notice.fact_key, "S-MODEL-7731|OPERATIONAL|DEPARTED")

    def test_customs_state_is_part_of_the_fact(self):
        world = replay(stop_after="T33")
        self.assertEqual(world.shipment.verified_fact(), "DISCHARGED|CUSTOMS_HOLD")


if __name__ == "__main__":
    unittest.main()
