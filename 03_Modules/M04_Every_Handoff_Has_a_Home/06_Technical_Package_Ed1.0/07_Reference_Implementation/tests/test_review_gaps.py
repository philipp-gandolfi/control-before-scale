"""Reproduces each gap on the unchanged review sketch in baseline/ before it is fixed in src/.

These tests pass while the gap exists in the baseline. They document observed
behavior, not desired behavior. The fix tests named in canon/gaps.json prove
the corrected behavior in the reference implementation.
"""

from __future__ import annotations

import inspect
import unittest
from datetime import datetime, timezone

import ehh_sketch as sketch

UTC = timezone.utc
FACTS = sketch.Facts("Q-MODEL-2207", 1, "40HC", "MODU4400018", "KAISERAUGST-YARD", "HOUSTON-CONSIGNEE",
                     "ORG-MODEL-CNE-HOU")


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def opened(home: sketch.HandoffHome, org: str = "ORG-MODEL-RHEIN", message_id: str = "EDI-MODEL-1001"):
    result = home.submit(org_id=org, namespace="PO", customer_order_id="PO-MODEL-8801", channel="edi",
                         message_id=message_id, facts=FACTS, received_at=at("2027-01-12T07:15:00"), sender=org)
    home.readback(result.key, at=at("2027-01-12T07:15:04"), matched=True, readback_ref="RB-MODEL-1001")
    return result


def native(**changes: str) -> sketch.Evidence:
    raw = {"evidence_id": "EV-N", "source": "TRK-MODEL-ALB", "source_message_id": "PU-NATIVE-1", "leg_id": "truck",
           "equipment_id": "MODU4400018", "kind": "pickup_completed", "place": "KAISERAUGST-YARD",
           "classifier": "ACT", "occurred_at": "2027-01-13T06:10:00+00:00"}
    raw.update(changes)
    return sketch.evidence_from_native(raw)


class ReviewGapTests(unittest.TestCase):
    def test_gap01_second_org_same_transport_id_is_swallowed(self) -> None:
        home = sketch.HandoffHome()
        opened(home)
        second = home.submit(org_id="ORG-MODEL-OTHER", namespace="PO", customer_order_id="PO-MODEL-8801",
                             channel="edi", message_id="EDI-MODEL-1001", facts=FACTS,
                             received_at=at("2027-01-12T08:00:00"), sender="ORG-MODEL-OTHER")
        self.assertEqual(second.disposition, "duplicate")
        self.assertEqual(second.key.org_id, "ORG-MODEL-RHEIN")
        self.assertEqual(len(home.orders), 1)

    def test_gap02_cross_channel_pickup_notifies_twice(self) -> None:
        home = sketch.HandoffHome()
        key = opened(home).key
        portal = sketch.evidence_from_portal({
            "capture_id": "EV-P", "partner": "TRK-MODEL-ALB", "portal_entry": "PU-PORTAL-1", "leg": "truck",
            "unit": "MODU4400018", "event": "pickup_completed", "where": "KAISERAUGST-YARD", "class": "ACT",
            "when": "2027-01-13T06:10:00+00:00"})
        self.assertEqual((home.ingest(key, native()), home.ingest(key, portal)), ("verified", "verified"))
        notices = [p for p in home.publications if p.kind.startswith("milestone:")]
        self.assertEqual(len(notices), 2)

    def test_gap03_unassigned_source_at_other_facility_is_verified(self) -> None:
        home = sketch.HandoffHome()
        key = opened(home).key
        result = home.ingest(key, native(source="TRK-MODEL-SPARE", place="MODEL-OTHER-YARD"))
        self.assertEqual(result, "verified")

    def test_gap04_shipping_view_carries_a_null_invoice_field(self) -> None:
        home = sketch.HandoffHome()
        key = opened(home).key
        home.release_invoice(key, "INV-MODEL-300")
        view = home.view("ORG-MODEL-RHEIN", key, "shipping")
        self.assertIn("invoice_ref", view)
        self.assertIsNone(view["invoice_ref"])

    def test_gap05_identity_lives_in_memory_only(self) -> None:
        first = sketch.HandoffHome()
        opened(first)
        restarted = sketch.HandoffHome()
        self.assertEqual(restarted.orders, {})
        again = opened(restarted)
        self.assertEqual(again.disposition, "created", "a replay after a restart is a new order")

    def test_gap06_no_api_edi_normalizer_and_partial_parity(self) -> None:
        self.assertFalse(hasattr(sketch, "evidence_from_api_edi"))
        source = inspect.getsource(sketch)
        self.assertNotIn("hash", source.replace("_business_event_key", ""))

    def test_gap07_local_offset_time_raises(self) -> None:
        home = sketch.HandoffHome()
        key = opened(home).key
        with self.assertRaises(ValueError):
            home.ingest(key, native(occurred_at="2027-01-13T07:10:00+01:00"))

    def test_gap08_partner_input_error_raises(self) -> None:
        home = sketch.HandoffHome()
        key = opened(home).key
        with self.assertRaises(ValueError):
            home.ingest(key, native(leg_id="rail"))
        with self.assertRaises(ValueError):
            home.ingest(key, native(kind="gated_out", source_message_id="X-2"))

    def test_gap09_readback_has_no_authorization(self) -> None:
        parameters = set(inspect.signature(sketch.HandoffHome.readback).parameters)
        self.assertEqual(parameters, {"self", "key", "at", "matched", "readback_ref"})
        home = sketch.HandoffHome()
        result = home.submit(org_id="ORG-MODEL-RHEIN", namespace="PO", customer_order_id="PO-MODEL-8801",
                             channel="edi", message_id="EDI-MODEL-1001", facts=FACTS,
                             received_at=at("2027-01-12T07:15:00"), sender="anyone")
        receipt = home.readback(result.key, at=at("2027-01-12T07:15:04"), matched=True, readback_ref="ANY")
        self.assertIsNotNone(receipt)


if __name__ == "__main__":
    unittest.main()
