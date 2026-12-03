"""Guardrails: sequence, releases, delivery, feeds, windows and decision rights. MODEL data only."""

from __future__ import annotations

import unittest

from handoff_home import HandoffHome
from handoff_home.journey import (
    ORDER,
    ORDER_FIXTURE,
    OTHER_ORDER,
    OTHER_ORDER_FIXTURE,
    PICKUP_FIXTURES,
    confirm_booking,
    fixture,
    ingest,
    ingest_event,
    readback_record,
    submit,
)

OCEAN = ("T14", "T15", "T16", "T17")


class GuardrailTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = HandoffHome()
        submit(self.home, ORDER_FIXTURE)
        self.home.record_readback(readback_record(self.home))
        for event_id in ("T05", "T06", "T07", "T08"):
            confirm_booking(self.home, event_id)

    def tearDown(self) -> None:
        self.home.close()

    def _status(self, kind: str, leg: str) -> list[tuple[str, str | None]]:
        return [(row["status"], row["reason"]) for row in self.home.evidence(ORDER)
                if row["kind"] == kind and row["leg_id"] == leg]

    def _releases(self, *event_ids: str) -> tuple[str, ...]:
        promoted: tuple[str, ...] = ()
        for event_id in event_ids:
            event = self.home.canon.timeline_event(event_id)
            promoted += self.home.record_release(ORDER, kind=event["kind"], at=event["at"],
                                                 reference=event["reference"], source=event["source"])
        return promoted

    def test_acceptance_and_booking_are_not_milestones(self) -> None:
        accepted = self.home.canon.timeline_event("T04")
        record = self.home.accept_order(ORDER, by_role="basel_export_desk", quote_id=accepted["quote_id"],
                                        quote_edition=accepted["quote_edition"], at=accepted["at"])
        self.assertEqual(record["accepted_at"], accepted["at"])
        again = self.home.accept_order(ORDER, by_role="basel_export_desk", quote_id=accepted["quote_id"],
                                       quote_edition=accepted["quote_edition"], at="2027-01-12T12:00:00Z")
        self.assertEqual(again["accepted_at"], accepted["at"])
        with self.assertRaises(ValueError):
            self.home.accept_order(ORDER, by_role="basel_export_desk", quote_id="Q-MODEL-2207", quote_edition=2,
                                   at=accepted["at"])
        with self.assertRaises(KeyError):
            self.home.accept_order(type(ORDER)("ORG-MODEL-RHEIN", "PO", "PO-MODEL-0000"), by_role="basel_export_desk",
                                   quote_id="Q-MODEL-2207", quote_edition=1, at=accepted["at"])
        self.assertEqual(self.home.store.one("SELECT COUNT(*) AS n FROM milestones")["n"], 0)
        self.assertEqual([row["publication_kind"] for row in self.home.outbox()], ["customer_receipt"])
        self.assertEqual(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["milestones"], [])
        same = confirm_booking(self.home, "T05")
        self.assertEqual(same["booking_ref"], "BK-MODEL-TRK-1")
        with self.assertRaises(ValueError):
            self.home.confirm_booking(ORDER, leg_id="truck", partner_id="BRG-MODEL-RHEIN", booking_ref="BK-X",
                                      at="2027-01-12T12:00:00Z", by_role="basel_export_desk")
        with self.assertRaises(ValueError):
            self.home.confirm_booking(ORDER, leg_id="truck", partner_id="TRK-MODEL-SPARE", booking_ref="BK-MODEL-BRG-1",
                                      at="2027-01-12T12:00:00Z", by_role="basel_export_desk")
        with self.assertRaises(KeyError):
            self.home.confirm_booking(type(ORDER)("ORG-MODEL-RHEIN", "PO", "PO-MODEL-0000"), leg_id="truck",
                                      partner_id="TRK-MODEL-ALB", booking_ref="BK-Y", at="2027-01-12T12:00:00Z",
                                      by_role="basel_export_desk")

    def test_out_of_order_gate_out_is_held_and_not_delivery(self) -> None:
        result = ingest_event(self.home, "T21", "native")
        self.assertEqual((result.disposition, result.reason), ("held", "OUT_OF_ORDER"))
        item = self.home.work_items(kind="OUT_OF_ORDER")[0]
        self.assertEqual(item["owner_role"], "houston_import_desk")
        self.assertIn("loaded", item["detail"])
        self.assertEqual(self._status("delivered", "dray"), [])
        self.assertEqual(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["milestones"], [])

    def test_held_event_is_promoted_when_predecessors_verify(self) -> None:
        held = ingest_event(self.home, "T21", "native")
        results = [ingest_event(self.home, event_id, "native") for event_id in OCEAN]
        self.assertEqual([r.disposition for r in results], ["verified"] * 4)
        self.assertEqual(results[-1].promoted, (held.evidence_id,))
        self.assertEqual(self._status("gated_out", "ocean"), [("verified", None)])
        item = self.home.work_items(kind="OUT_OF_ORDER")[0]
        self.assertEqual((item["status"], item["resolution"]), ("closed", "promoted by rule"))
        self.assertEqual(self._status("delivered", "dray"), [])

    def test_event_earlier_than_its_predecessor_is_held(self) -> None:
        ingest_event(self.home, "T14", "native")
        early = ingest_event(self.home, "T15", "native", time="2027-01-18T10:00:00Z")
        self.assertEqual((early.disposition, early.reason), ("held", "TIME_ORDER"))
        gate_out = ingest_event(self.home, "T21", "native", time="2027-02-01T00:00:00Z",
                                transport_message_id="MSG-MODEL-GO-EARLY")
        self.assertEqual(gate_out.reason, "OUT_OF_ORDER")
        for event_id in ("T15", "T16", "T17"):
            ingest_event(self.home, event_id, "native", transport_message_id=f"MSG-MODEL-{event_id}-RETRY")
        reasons = {row["kind"]: (row["status"], row["reason"]) for row in self.home.evidence(ORDER)
                   if row["leg_id"] == "ocean" and row["status"] == "held"}
        self.assertEqual(reasons["gated_out"], ("held", "TIME_ORDER"))
        closed = [w for w in self.home.work_items(kind="OUT_OF_ORDER") if w["status"] == "closed"]
        self.assertEqual(closed[0]["resolution"], "reclassified as TIME_ORDER")

    def test_terminal_arrival_is_not_delivery(self) -> None:
        ingest(self.home, PICKUP_FIXTURES["portal"])
        result = ingest_event(self.home, "T10", "api_edi")
        self.assertEqual(result.disposition, "verified")
        self.assertEqual(self._status("terminal_arrived", "truck"), [("verified", None)])
        self.assertEqual(self._status("delivered", "dray"), [])
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual([m["kind"] for m in view["milestones"]], ["pickup_completed"])

    def test_gate_out_in_sequence_is_not_delivery(self) -> None:
        for event_id in (*OCEAN, "T21"):
            self.assertEqual(ingest_event(self.home, event_id, "native").disposition, "verified", event_id)
        self.assertEqual(self._status("gated_out", "ocean"), [("verified", None)])
        self.assertEqual(self._status("delivered", "dray"), [])

    def test_collection_waits_for_three_releases_then_promotes(self) -> None:
        early = ingest_event(self.home, "T22", "portal", leg="Drayage")
        self.assertEqual((early.disposition, early.reason), ("held", "RELEASE_MISSING"))
        item = self.home.work_items(kind="RELEASE_MISSING")[0]
        self.assertEqual(item["detail"], "missing releases: customs, line, terminal")
        self.assertEqual(item["owner_role"], "houston_import_desk")
        self.assertEqual(self._releases("T18", "T19"), ())
        self.assertEqual(self._releases("T20"), (early.evidence_id,))
        self.assertEqual(self._status("collected", "dray"), [("verified", None)])
        self.assertEqual(self.home.work_items(kind="RELEASE_MISSING")[0]["status"], "closed")
        self.assertEqual(self._status("delivered", "dray"), [])
        with self.assertRaises(ValueError):
            self.home.record_release(ORDER, kind="harbor", at="2027-02-04T12:00:00Z", reference="X", source="Y")

    def test_delivery_needs_last_mile_authorizer_and_pod(self) -> None:
        self._releases("T18", "T19", "T20")
        ingest_event(self.home, "T22", "portal")
        bare = ingest_event(self.home, "T23", "portal", authorizer=None, pod_id=None,
                            transport_message_id="MSG-MODEL-DLV-BARE")
        self.assertEqual((bare.disposition, bare.reason), ("held", "DELIVERY_UNVERIFIED"))
        wrong = ingest_event(self.home, "T23", "portal", authorizer="terminal", transport_message_id="MSG-MODEL-DLV-T",
                             time="2027-02-04T18:25:00Z")
        self.assertEqual(wrong.reason, "DELIVERY_UNVERIFIED")
        no_pod = ingest_event(self.home, "T23", "portal", pod_id=None, transport_message_id="MSG-MODEL-DLV-NOPOD",
                              time="2027-02-04T18:30:00Z")
        self.assertEqual((no_pod.disposition, no_pod.reason), ("held", "DELIVERY_UNVERIFIED"),
                         "a last-mile authorizer without a proof-of-delivery ID is not enough")
        proof = ingest_event(self.home, "T23", "portal")
        self.assertEqual((proof.disposition, proof.evidence_id), ("verified", bare.evidence_id))
        self.assertEqual(sorted(w["status"] for w in self.home.work_items(kind="DELIVERY_UNVERIFIED")),
                         ["closed", "open", "open"])
        self.assertEqual(self._status("delivered", "dray").count(("verified", None)), 1)
        self.assertEqual(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["milestones"], [])

    def test_upgraded_delivery_still_needs_its_collection(self) -> None:
        bare = ingest_event(self.home, "T23", "portal", authorizer=None, pod_id=None,
                            transport_message_id="MSG-MODEL-DLV-BARE")
        self.assertEqual(bare.reason, "DELIVERY_UNVERIFIED")
        proof = ingest_event(self.home, "T23", "portal")
        self.assertEqual((proof.disposition, proof.reason), ("held", "OUT_OF_ORDER"))
        self.assertEqual(self.home.work_items(kind="DELIVERY_UNVERIFIED")[0]["resolution"],
                         "reclassified as OUT_OF_ORDER")
        self._releases("T18", "T19", "T20")
        collected = ingest_event(self.home, "T22", "portal")
        self.assertEqual(collected.promoted, (bare.evidence_id,))

    def test_empty_feed_keeps_the_last_verified_record(self) -> None:
        ingest(self.home, PICKUP_FIXTURES["portal"])
        before = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertIsNone(self.home.note_feed("FEED-MODEL-BARGE", "empty", at="2027-01-14T00:00:00Z", affected=(ORDER,)))
        self.assertEqual(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER), before)
        replies = ("fail", "fail", "empty", "fail", "fail")
        outcomes = [self.home.note_feed("FEED-MODEL-BARGE", reply, at=f"2027-01-14T0{n}:00:00Z", affected=(ORDER,))
                    for n, reply in enumerate(replies, start=1)]
        self.assertEqual(outcomes, [None] * 5, "a valid empty reply resets the count of failures")
        self.assertEqual(self.home.work_items(), [])

    def test_failures_open_one_incident_at_the_threshold(self) -> None:
        ingest(self.home, PICKUP_FIXTURES["portal"])
        before = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        results = [self.home.note_feed("FEED-MODEL-BARGE", "fail", at=f"2027-01-14T0{n}:00:00Z", affected=(ORDER,))
                   for n in range(1, 5)]
        self.assertEqual(results[:2], [None, None])
        self.assertIsNotNone(results[2])
        self.assertEqual(results[3], results[2])
        incidents = self.home.work_items(kind="FEED_INCIDENT")
        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0]["owner_role"], "it")
        self.assertIn("PO-MODEL-8801", incidents[0]["detail"])
        self.assertEqual(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER), before)
        with self.assertRaises(ValueError):
            self.home.note_feed("FEED-MODEL-BARGE", "maybe", at="2027-01-14T06:00:00Z")

    def test_threshold_is_configurable(self) -> None:
        self.assertEqual(self.home.feed_failure_threshold, self.home.canon.parameter("feed_failure_threshold"))
        strict = HandoffHome(feed_failure_threshold=1)
        self.assertIsNotNone(strict.note_feed("FEED-MODEL-BARGE", "fail", at="2027-01-14T01:00:00Z"))
        strict.close()
        patient = HandoffHome(feed_failure_threshold=5)
        outcomes = [patient.note_feed("FEED-MODEL-BARGE", "fail", at=f"2027-01-14T0{n}:00:00Z") for n in range(1, 6)]
        self.assertEqual(outcomes[:4], [None] * 4)
        self.assertIsNotNone(outcomes[4])
        patient.close()

    def test_feed_recovery_closes_the_incident(self) -> None:
        for n in range(1, 4):
            incident = self.home.note_feed("FEED-MODEL-BARGE", "fail", at=f"2027-01-14T0{n}:00:00Z", affected=(ORDER,))
        self.assertIsNone(self.home.note_feed("FEED-MODEL-BARGE", "ok", at="2027-01-14T05:00:00Z"))
        item = self.home.work_items(kind="FEED_INCIDENT")[0]
        self.assertEqual((item["work_id"], item["status"], item["resolution"]), (incident, "closed", "feed answers again"))
        status = self.home.store.one("SELECT status FROM feed_incidents WHERE incident_id = ?", (incident,))["status"]
        self.assertEqual(status, "closed")
        for n in range(6, 9):
            second = self.home.note_feed("FEED-MODEL-BARGE", "fail", at=f"2027-01-14T0{n}:00:00Z")
        self.assertNotEqual(second, incident)
        self.assertEqual(len(self.home.work_items(kind="FEED_INCIDENT")), 2)

    def test_overdue_pickup_is_one_operations_item_and_closes(self) -> None:
        opened = self.home.flag_overdue_pickups(now="2027-01-13T05:00:00Z", window_minutes=720)
        self.assertEqual(len(opened), 1)
        self.assertEqual(self.home.flag_overdue_pickups(now="2027-01-13T05:30:00Z", window_minutes=720), opened)
        item = self.home.work_items(kind="PICKUP_OVERDUE")[0]
        self.assertEqual(item["owner_role"], "basel_export_desk")
        self.assertEqual(self.home.work_items(kind="FEED_INCIDENT"), [])
        self.assertEqual(self.home.flag_overdue_pickups(now="2027-01-12T20:00:00Z", window_minutes=720), [])
        ingest(self.home, PICKUP_FIXTURES["portal"])
        item = self.home.work_items(kind="PICKUP_OVERDUE")[0]
        self.assertEqual((item["status"], item["resolution"]), ("closed", "pickup verified"))
        self.assertEqual(self.home.flag_overdue_pickups(now="2027-01-14T00:00:00Z", window_minutes=720), [])

    def test_overdue_window_counts_from_the_planned_time(self) -> None:
        ingest(self.home, "fixtures/evidence/pickup_planned_PU-PORTAL-PLN.json")
        self.assertEqual(self.home.flag_overdue_pickups(now="2027-01-13T06:30:00Z", window_minutes=60), [])
        self.assertEqual(len(self.home.flag_overdue_pickups(now="2027-01-13T07:30:00Z", window_minutes=60)), 1)

    def test_overdue_pickup_waits_for_affected_feed_to_recover(self) -> None:
        for _ in range(self.home.feed_failure_threshold):
            incident = self.home.note_feed("FEED-MODEL-PICKUP", "fail", at="2027-01-13T04:00:00Z", affected=(ORDER,))
        self.assertIsNotNone(incident)
        self.assertEqual(self.home.flag_overdue_pickups(now="2027-01-13T05:00:00Z", window_minutes=720), [])
        self.assertEqual(self.home.work_items(kind="PICKUP_OVERDUE"), [])

        self.home.note_feed("FEED-MODEL-PICKUP", "empty", at="2027-01-13T05:20:00Z")
        self.assertEqual(len(self.home.flag_overdue_pickups(now="2027-01-13T05:30:00Z", window_minutes=720)), 1)

    def test_overdue_window_is_open_until_kinward_sets_it(self) -> None:
        self.assertIsNone(self.home.canon.parameter("pickup_overdue_window_minutes"))
        with self.assertRaises(ValueError):
            self.home.flag_overdue_pickups(now="2027-01-13T05:00:00Z")

    def test_lead_can_pause_and_resume_publication(self) -> None:
        sent: list[str] = []
        self.home.pause_publication("ORG-MODEL-RHEIN", by_role="integration_lead", at="2027-01-13T06:00:00Z",
                                    reason="model pause before the pickup")
        ingest(self.home, PICKUP_FIXTURES["portal"])
        self.assertEqual(self.home.dispatch(lambda t, m: sent.append(t), now="2027-01-13T06:20:00Z"), [])
        self.home.resume_publication("ORG-MODEL-RHEIN", by_role="integration_lead_deputy")
        released = self.home.dispatch(lambda t, m: sent.append(t), now="2027-01-13T06:21:00Z")
        self.assertEqual(len(released), 2)
        self.assertEqual(self.home.dispatch(lambda t, m: sent.append(t), now="2027-01-13T06:22:00Z"), [])
        self.assertEqual(sorted(sent), sorted(released))

    def test_pause_during_first_send_stops_remaining_notices(self) -> None:
        ingest(self.home, PICKUP_FIXTURES["portal"])
        now = "2027-01-13T06:20:00Z"
        first, second = [row["token"] for row in self.home.outbox()]
        sent: list[str] = []

        def send(token: str, message: dict) -> None:
            sent.append(token)
            if len(sent) == 1:
                self.home.pause_publication(ORDER.org_id, by_role="integration_lead", at=now, reason="model stop")

        self.assertEqual(self.home.dispatch(send, now=now), [first])
        self.assertEqual(sent, [first])
        pending = self.home.outbox()[1]
        self.assertEqual((pending["token"], pending["dispatched_at"], pending["attempts"]), (second, None, 0))
        self.home.resume_publication(ORDER.org_id, by_role="integration_lead_deputy")
        self.assertEqual(self.home.dispatch(send, now="2027-01-13T06:21:00Z"), [second])
        self.assertEqual(sent, [first, second])

    def test_decision_rights_hold(self) -> None:
        for role in ("account_manager", "finance", "basel_export_desk", "it"):
            with self.assertRaises(PermissionError):
                self.home.pause_publication("ORG-MODEL-RHEIN", by_role=role, at="2027-01-13T06:00:00Z", reason="x")
        with self.assertRaises(PermissionError):
            self.home.resume_publication("ORG-MODEL-RHEIN", by_role="account_manager")
        with self.assertRaises(PermissionError):
            self.home.accept_order(ORDER, by_role="integration_lead", quote_id="Q-MODEL-2207", quote_edition=1,
                                   at="2027-01-12T11:40:00Z")
        with self.assertRaises(PermissionError):
            self.home.confirm_booking(ORDER, leg_id="truck", partner_id="TRK-MODEL-ALB", booking_ref="BK-Z",
                                      at="2027-01-12T12:05:00Z", by_role="integration_lead")
        self.home.pause_publication("ORG-MODEL-RHEIN", by_role="sponsor", at="2027-01-13T06:00:00Z", reason="sponsor")
        self.assertEqual(self.home.dispatch(lambda t, m: None, now="2027-01-13T06:20:00Z"), [])

    def test_pause_applies_only_to_the_named_organization(self) -> None:
        submit(self.home, OTHER_ORDER_FIXTURE)
        received_at = fixture(OTHER_ORDER_FIXTURE)["envelope"]["received_at"]
        self.assertTrue(self.home.record_readback(readback_record(self.home, OTHER_ORDER, at=received_at)).authorized)
        now = "2027-01-13T06:20:00Z"
        self.home.pause_publication(ORDER.org_id, by_role="integration_lead", at=now, reason="model stop")
        notices = {row["org_id"]: row for row in self.home.outbox()}
        self.assertEqual(self.home.dispatch(lambda token, _: None, now=now), [notices[OTHER_ORDER.org_id]["token"]])
        remaining = {row["org_id"]: row for row in self.home.outbox()}[ORDER.org_id]
        self.assertEqual((remaining["attempts"], remaining["dispatched_at"]), (0, None))


if __name__ == "__main__":
    unittest.main()
