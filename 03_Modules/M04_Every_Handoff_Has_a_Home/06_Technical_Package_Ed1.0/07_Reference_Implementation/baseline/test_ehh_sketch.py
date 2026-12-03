"""Focused tests for the Every Handoff Has a Home sketch. MODEL data only."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from ehh_sketch import (
    Booking,
    Evidence,
    Facts,
    HandoffHome,
    OrderKey,
    Release,
    evidence_from_native,
    evidence_from_portal,
)

UTC = timezone.utc


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


FACTS = Facts(
    quote_id="Q-MODEL-2207",
    quote_edition=1,
    equipment="40HC",
    equipment_id="MODU4400018",
    pickup_place="KAISERAUGST-YARD",
    delivery_place="HOUSTON-DOOR",
    consignee="BAYOU-COMPOUNDING-MODEL",
)

KEY = OrderKey("ORG-MODEL-RHEIN", "PO", "PO-MODEL-8801")
OTHER = OrderKey("ORG-MODEL-OTHER", "PO", "PO-MODEL-8801")


def opened(home: HandoffHome, *, namespace: str = "PO", order_id: str = "PO-MODEL-8801", org: str = "ORG-MODEL-RHEIN") -> OrderKey:
    result = home.submit(
        org_id=org,
        namespace=namespace,
        customer_order_id=order_id,
        channel="edi",
        message_id="EDI-MODEL-1001",
        facts=FACTS,
        received_at=at("2027-01-12T07:15:00"),
        sender="shipper-edi",
    )
    key = result.key
    home.readback(key, at=at("2027-01-12T07:15:04"), matched=True, readback_ref="RB-MODEL-1001")
    return key


def ev(**kwargs: str) -> Evidence:
    base = dict(
        evidence_id="EV-X",
        source="TRK-MODEL-ALB",
        source_message_id="MSG-X",
        leg_id="truck",
        equipment_id="MODU4400018",
        kind="pickup_completed",
        place="KAISERAUGST-YARD",
        classifier="ACT",
        occurred_at="2027-01-13T06:10:00+00:00",
        path="api_edi",
    )
    base.update(kwargs)
    return evidence_from_native(base) if base["path"] == "native" else Evidence(
        evidence_id=base["evidence_id"],
        source=base["source"],
        source_message_id=base["source_message_id"],
        leg_id=base["leg_id"],
        equipment_id=base["equipment_id"],
        kind=base["kind"],
        place=base["place"],
        classifier=base["classifier"],
        occurred_at=datetime.fromisoformat(base["occurred_at"]),
        path=base["path"],
        authorizer=base.get("authorizer", ""),
        pod_id=base.get("pod_id", ""),
    )


class HandoffTests(unittest.TestCase):
    def test_duplicate_transport_key_is_one_receipt(self) -> None:
        home = HandoffHome()
        first = home.submit(
            org_id=KEY.org_id,
            namespace="PO",
            customer_order_id=KEY.customer_order_id,
            channel="edi",
            message_id="EDI-MODEL-1001",
            facts=FACTS,
            received_at=at("2027-01-12T07:15:00"),
            sender="shipper-edi",
        )
        second = home.submit(
            org_id=KEY.org_id,
            namespace="PO",
            customer_order_id=KEY.customer_order_id,
            channel="edi",
            message_id="EDI-MODEL-1001",
            facts=FACTS,
            received_at=at("2027-01-12T07:16:00"),
            sender="shipper-edi",
        )
        self.assertEqual(first.disposition, "created")
        self.assertEqual(second.disposition, "duplicate")
        self.assertEqual(second.technical_receipt_id, first.technical_receipt_id)
        self.assertEqual(len(home.orders), 1)
        self.assertEqual(len(home.publications), 0)

    def test_copy_and_readback_are_separate_states(self) -> None:
        home = HandoffHome()
        created = home.submit(
            org_id=KEY.org_id,
            namespace="PO",
            customer_order_id=KEY.customer_order_id,
            channel="edi",
            message_id="EDI-MODEL-1001",
            facts=FACTS,
            received_at=at("2027-01-12T07:15:00"),
            sender="shipper-edi",
        )
        self.assertIsNone(home.view(KEY.org_id, created.key, "shipping")["customer_receipt"])
        home.readback(created.key, at=at("2027-01-12T07:15:04"), matched=True, readback_ref="RB-MODEL-1001")
        copy = home.submit(
            org_id=KEY.org_id,
            namespace="PO",
            customer_order_id=KEY.customer_order_id,
            channel="email",
            message_id="MAIL-MODEL-88",
            facts=FACTS,
            received_at=at("2027-01-12T09:02:00"),
            sender="colleague",
        )
        order = home.orders[created.key.as_tuple()]
        self.assertEqual(copy.disposition, "copy")
        self.assertEqual(len(order.technical_receipts), 2)
        self.assertEqual(len(home.orders), 1)
        receipt_pubs = [item for item in home.publications if item.kind == "customer_receipt"]
        self.assertEqual(len(receipt_pubs), 1)
        self.assertNotEqual(order.customer_receipt.receipt_id, order.technical_receipts[0].receipt_id)

    def test_amendment_keeps_verified_pickup(self) -> None:
        home = HandoffHome()
        key = opened(home)
        self.assertEqual(home.ingest(key, ev(evidence_id="EV-PU", source_message_id="PU-1")), "verified")
        changed = Facts(
            quote_id=FACTS.quote_id,
            quote_edition=2,
            equipment=FACTS.equipment,
            equipment_id=FACTS.equipment_id,
            pickup_place=FACTS.pickup_place,
            delivery_place="HOUSTON-DOOR-B",
            consignee=FACTS.consignee,
        )
        result = home.submit(
            org_id=key.org_id,
            namespace=key.namespace,
            customer_order_id=key.customer_order_id,
            channel="portal",
            message_id="PORTAL-MODEL-9",
            facts=changed,
            received_at=at("2027-01-13T10:00:00"),
            sender="shipper-portal",
        )
        order = home.orders[key.as_tuple()]
        self.assertEqual(result.disposition, "amendment")
        self.assertEqual(order.facts.delivery_place, "HOUSTON-DOOR")
        self.assertEqual(order.verified[0].kind, "pickup_completed")
        self.assertTrue(home.view(key.org_id, key, "shipping")["amendment_in_review"])

    def test_acceptance_and_booking_are_not_milestones(self) -> None:
        home = HandoffHome()
        key = opened(home)
        home.accept(
            key,
            at=at("2027-01-12T11:40:00"),
            by="basel-export-desk",
            quote_id="Q-MODEL-2207",
            quote_edition=1,
        )
        home.book(
            key,
            Booking("truck", "TRK-MODEL-ALB", "BK-TRK-1", at("2027-01-12T12:05:00"), "api_edi"),
        )
        view = home.view(key.org_id, key, "shipping")
        self.assertTrue(view["accepted"])
        self.assertEqual(view["verified"], [])
        self.assertIsNone(view["delivered"])

    def test_out_of_order_gate_out_is_not_delivery(self) -> None:
        home = HandoffHome()
        key = opened(home)
        result = home.ingest(
            key,
            ev(
                evidence_id="EV-GO",
                source="OCN-MODEL-GULF",
                source_message_id="GO-1",
                leg_id="ocean",
                kind="gated_out",
                place="USHOU",
                occurred_at="2027-02-04T13:00:00+00:00",
                path="native",
            ),
        )
        order = home.orders[key.as_tuple()]
        self.assertEqual(result, "held")
        self.assertEqual(order.verified, [])
        self.assertIsNone(order.delivery)
        self.assertIsNone(home.view(key.org_id, key, "shipping")["delivered"])
        self.assertIn("OUT_OF_ORDER", [item.kind for item in home.work])

    def test_terminal_arrival_is_that_event_only(self) -> None:
        home = HandoffHome()
        key = opened(home)
        self.assertEqual(
            home.ingest(key, ev(evidence_id="EV-PU", source_message_id="PU-1")),
            "verified",
        )
        result = home.ingest(
            key,
            ev(
                evidence_id="EV-TA",
                source_message_id="TA-1",
                kind="terminal_arrived",
                place="DEDUI",
                occurred_at="2027-01-13T08:05:00+00:00",
            ),
        )
        view = home.view(key.org_id, key, "shipping")
        self.assertEqual(result, "verified")
        self.assertEqual([item["kind"] for item in view["verified"]], ["pickup_completed", "terminal_arrived"])
        self.assertIsNone(view["delivered"])

    def test_feed_empty_keeps_milestone_and_failures_open_one_incident(self) -> None:
        home = HandoffHome()
        key = opened(home)
        home.ingest(key, ev(evidence_id="EV-PU", source_message_id="PU-1"))
        before = list(home.orders[key.as_tuple()].verified)
        self.assertIsNone(home.note_feed("FEED-BARGE", (key,), "empty", at("2027-01-14T00:00:00")))
        self.assertEqual(home.orders[key.as_tuple()].verified, before)
        self.assertIsNone(home.note_feed("FEED-BARGE", (key,), "fail", at("2027-01-14T01:00:00")))
        self.assertIsNone(home.note_feed("FEED-BARGE", (key,), "fail", at("2027-01-14T02:00:00")))
        incident = home.note_feed("FEED-BARGE", (key,), "fail", at("2027-01-14T03:00:00"))
        again = home.note_feed("FEED-BARGE", (key,), "fail", at("2027-01-14T04:00:00"))
        self.assertIsNotNone(incident)
        self.assertEqual(again, incident)
        self.assertEqual(len([item for item in home.work if item.kind == "FEED_INCIDENT"]), 1)
        self.assertEqual(home.orders[key.as_tuple()].verified, before)

    def test_same_reference_from_two_organizations_stays_apart(self) -> None:
        home = HandoffHome()
        ours = opened(home)
        theirs = home.submit(
            org_id=OTHER.org_id,
            namespace="PO",
            customer_order_id=OTHER.customer_order_id,
            channel="edi",
            message_id="EDI-OTHER-1",
            facts=FACTS,
            received_at=at("2027-01-12T08:00:00"),
            sender="other-shipper",
        )
        home.readback(theirs.key, at=at("2027-01-12T08:00:05"), matched=True, readback_ref="RB-OTHER")
        self.assertNotEqual(ours.as_tuple(), theirs.key.as_tuple())
        self.assertIsNone(home.view(OTHER.org_id, ours, "shipping"))
        self.assertEqual(home.view(OTHER.org_id, theirs.key, "shipping")["org_id"], OTHER.org_id)
        self.assertEqual(len(home.orders), 2)

    def test_releases_do_not_deliver_and_pod_does(self) -> None:
        home = HandoffHome()
        key = opened(home)
        early = home.ingest(
            key,
            ev(
                evidence_id="EV-COL-EARLY",
                source="DRY-MODEL-GULF",
                source_message_id="COL-EARLY",
                leg_id="dray",
                kind="collected",
                place="USHOU",
                occurred_at="2027-02-03T15:00:00+00:00",
                path="portal",
            ),
        )
        self.assertEqual(early, "held")
        self.assertIn("RELEASE_MISSING", [item.kind for item in home.work])
        for kind, ref in (
            ("customs", "CUS-1"),
            ("line", "LIN-1"),
            ("terminal", "TRM-1"),
        ):
            home.record_release(key, Release(kind, at("2027-02-04T12:00:00"), ref, "MODEL"))
        collected = home.ingest(
            key,
            ev(
                evidence_id="EV-COL",
                source="DRY-MODEL-GULF",
                source_message_id="COL-1",
                leg_id="dray",
                kind="collected",
                place="USHOU",
                occurred_at="2027-02-04T13:30:00+00:00",
                path="portal",
            ),
        )
        self.assertEqual(collected, "verified")
        self.assertIsNone(home.view(key.org_id, key, "shipping")["delivered"])
        denied = home.ingest(
            key,
            ev(
                evidence_id="EV-DEL-NO",
                source="DRY-MODEL-GULF",
                source_message_id="DEL-NO",
                leg_id="dray",
                kind="delivered",
                place="HOUSTON-DOOR",
                occurred_at="2027-02-04T18:25:00+00:00",
                path="portal",
            ),
        )
        self.assertEqual(denied, "held")
        self.assertIsNone(home.orders[key.as_tuple()].delivery)
        accepted = home.ingest(
            key,
            ev(
                evidence_id="EV-DEL",
                source="DRY-MODEL-GULF",
                source_message_id="DEL-1",
                leg_id="dray",
                kind="delivered",
                place="HOUSTON-DOOR",
                occurred_at="2027-02-04T18:40:00+00:00",
                path="portal",
                authorizer="last_mile",
                pod_id="POD-MODEL-77",
            ),
        )
        self.assertEqual(accepted, "verified")
        self.assertEqual(home.view(key.org_id, key, "shipping")["delivered"], "EV-DEL")

    def test_gate_out_in_sequence_is_still_not_delivery(self) -> None:
        home = HandoffHome()
        key = opened(home)
        steps = (
            ("loaded", "NLRTM", "2027-01-18T14:20:00+00:00"),
            ("departed", "NLRTM", "2027-01-18T19:05:00+00:00"),
            ("arrived", "USHOU", "2027-02-02T11:40:00+00:00"),
            ("discharged", "USHOU", "2027-02-02T16:15:00+00:00"),
            ("gated_out", "USHOU", "2027-02-04T13:00:00+00:00"),
        )
        for kind, place, when in steps:
            result = home.ingest(
                key,
                ev(
                    evidence_id=f"EV-{kind}",
                    source="OCN-MODEL-GULF",
                    source_message_id=f"MSG-{kind}",
                    leg_id="ocean",
                    kind=kind,
                    place=place,
                    occurred_at=when,
                    path="native",
                ),
            )
            self.assertEqual(result, "verified", kind)
        view = home.view(key.org_id, key, "shipping")
        self.assertEqual(view["verified"][-1]["kind"], "gated_out")
        self.assertIsNone(view["delivered"])

    def test_native_and_portal_paths_share_the_publication_rule(self) -> None:
        native_raw = {
            "evidence_id": "EV-PU",
            "source": "TRK-MODEL-ALB",
            "source_message_id": "PU-NATIVE",
            "leg_id": "truck",
            "equipment_id": "MODU4400018",
            "kind": "pickup_completed",
            "place": "KAISERAUGST-YARD",
            "classifier": "ACT",
            "occurred_at": "2027-01-13T06:10:00+00:00",
        }
        portal_raw = {
            "capture_id": "EV-PU",
            "partner": "TRK-MODEL-ALB",
            "portal_entry": "PU-PORTAL",
            "leg": "truck",
            "unit": "MODU4400018",
            "event": "pickup_completed",
            "where": "KAISERAUGST-YARD",
            "class": "ACT",
            "when": "2027-01-13T06:10:00+00:00",
        }
        left = evidence_from_native(native_raw)
        right = evidence_from_portal(portal_raw)
        self.assertEqual((left.leg_id, left.kind, left.place, left.classifier), (right.leg_id, right.kind, right.place, right.classifier))
        self.assertEqual(left.path, "native")
        self.assertEqual(right.path, "portal")

        home_a = HandoffHome()
        home_b = HandoffHome()
        key_a = opened(home_a)
        key_b = opened(home_b)
        self.assertEqual(home_a.ingest(key_a, left), "verified")
        self.assertEqual(home_b.ingest(key_b, right), "verified")
        view_a = home_a.view(key_a.org_id, key_a, "shipping")["verified"]
        view_b = home_b.view(key_b.org_id, key_b, "shipping")["verified"]
        self.assertEqual(view_a, view_b)

    def test_shipping_contact_does_not_see_a_released_invoice(self) -> None:
        home = HandoffHome()
        key = opened(home)
        home.release_invoice(key, "INV-MODEL-300")
        self.assertIsNone(home.view(key.org_id, key, "shipping")["invoice_ref"])
        self.assertEqual(home.view(key.org_id, key, "billing")["invoice_ref"], "INV-MODEL-300")

    def test_republish_does_not_add_a_second_notice(self) -> None:
        home = HandoffHome()
        key = opened(home)
        evidence = ev(evidence_id="EV-PU", source_message_id="PU-1")
        self.assertEqual(home.ingest(key, evidence), "verified")
        self.assertEqual(home.ingest(key, evidence), "duplicate")
        milestones = [item for item in home.publications if item.kind.startswith("milestone:")]
        self.assertEqual(len(milestones), 1)


if __name__ == "__main__":
    unittest.main()
