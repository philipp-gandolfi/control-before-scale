"""A receipt is shown only after an authorized readback. MODEL data only."""

from __future__ import annotations

import unittest

from handoff_home import HandoffHome
from handoff_home.identity import notice_token
from handoff_home.journey import (
    ORDER, ORDER_FIXTURE, OTHER_ORDER, OTHER_ORDER_FIXTURE, PICKUP_FIXTURES, confirm_booking, first_proof,
    ingest, readback_record, submit,
)


class ReadbackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = HandoffHome()
        submit(self.home, ORDER_FIXTURE)

    def tearDown(self) -> None:
        self.home.close()

    def _refused(self, reason: str, **changes) -> None:
        result = self.home.record_readback(readback_record(self.home, **changes))
        self.assertFalse(result.authorized)
        self.assertEqual(result.reason, reason)
        self.assertIsNone(result.receipt_id)
        self.assertEqual(self.home.outbox(), [])
        self.assertIsNone(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["saved"])

    def test_no_receipt_before_readback(self) -> None:
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertIsNone(view["saved"])
        self.assertEqual(self.home.outbox(), [])

    def test_verified_pickup_waits_for_prebooking_receipt_before_publication(self) -> None:
        confirm_booking(self.home, "T05")
        pickup = ingest(self.home, PICKUP_FIXTURES["native"])
        self.assertEqual(pickup.disposition, "verified")
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertIsNone(view["saved"])
        self.assertEqual(view["milestones"], [])
        self.assertEqual(self.home.outbox(), [])

        readback = readback_record(self.home)
        receipt = self.home.record_readback(readback)
        self.assertTrue(receipt.authorized)
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual(view["saved"]["receipt_id"], receipt.receipt_id)
        self.assertEqual([row["evidence_id"] for row in view["milestones"]], [pickup.evidence_id])
        self.assertTrue(self.home.record_readback(readback).authorized)
        self.assertEqual(ingest(self.home, PICKUP_FIXTURES["api_edi"]).disposition, "coalesced")
        notices = self.home.outbox()
        self.assertEqual([row["publication_kind"] for row in notices], ["customer_receipt", "milestone"])
        evidence = self.home.evidence(ORDER)[0]
        subject = f"{evidence['leg_id']}:{evidence['kind']}:{evidence['equipment_id']}"
        self.assertEqual(notices[1]["token"], notice_token(ORDER, "milestone", subject))

    def test_readback_at_or_after_first_booking_is_refused(self) -> None:
        confirm_booking(self.home, "T06")
        booking = confirm_booking(self.home, "T05")
        for at in (booking["confirmed_at"], "2027-01-12T13:00:00Z"):
            with self.subTest(at=at):
                self._refused("READBACK_NOT_BEFORE_BOOKING", at=at, readback_ref=f"RB-MODEL-{at}")

    def test_prebooking_readback_authorizes_when_booking_is_already_stored(self) -> None:
        confirm_booking(self.home, "T05")
        receipt = self.home.record_readback(readback_record(self.home))
        self.assertTrue(receipt.authorized)
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual(view["saved"]["saved_at"], self.home.canon.timeline_event("T02")["at"])

    def test_existing_late_receipt_is_hidden_and_corrected_without_new_tokens(self) -> None:
        late = readback_record(self.home, at="2027-01-12T13:00:00Z", readback_ref="RB-MODEL-LATE")
        stored = self.home.record_readback(late)
        confirm_booking(self.home, "T05")
        ingest(self.home, PICKUP_FIXTURES["native"])

        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertIsNone(view["saved"])
        self.assertEqual(view["milestones"], [])
        dispatch_at = "2027-01-13T06:20:00Z"
        tokens = []
        self.assertEqual(self.home.dispatch(lambda token, _: tokens.append(token), now=dispatch_at), [])
        self.assertEqual(tokens, [])
        self.assertFalse(self.home.record_readback(late).authorized)

        correct = readback_record(self.home)
        verified = self.home.record_readback(correct)
        self.assertEqual((verified.authorized, verified.receipt_id), (True, stored.receipt_id))
        self.assertEqual(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["saved"]["saved_at"], correct["at"])
        notices = self.home.outbox()
        self.assertEqual(len(notices), 2)
        self.assertEqual(notices[0]["token"], notice_token(ORDER, "customer_receipt", "receipt"))
        self.assertIn(correct["at"], notices[0]["payload_json"])
        self.assertNotIn(late["at"], notices[0]["payload_json"])
        self.assertEqual(self.home.dispatch(lambda token, _: tokens.append(token), now=dispatch_at),
                         [row["token"] for row in notices])

    def test_authorized_matching_readback_creates_one_receipt(self) -> None:
        result = self.home.record_readback(readback_record(self.home))
        self.assertTrue(result.authorized)
        self.assertNotEqual(result.receipt_id, self.home.receipts()[0]["receipt_id"])
        later = self.home.record_readback(readback_record(self.home, readback_ref="RB-MODEL-1002",
                                                          at="2027-01-12T07:20:00Z"))
        self.assertEqual(later.receipt_id, result.receipt_id)
        replay = self.home.record_readback(readback_record(self.home))
        self.assertEqual((replay.authorized, replay.receipt_id), (True, result.receipt_id))
        self.assertEqual(len(self.home.outbox()), 1)
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual(view["saved"]["saved_at"], self.home.canon.timeline_event("T02")["at"])
        self.assertIsNone(self.home.shipping_view("CON-MODEL-OTHER-SHIP", ORDER))

    def test_receipt_is_saved_before_booking_in_the_model_journey(self) -> None:
        home = first_proof(HandoffHome(), ("api_edi",))
        saved = home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["saved"]["saved_at"]
        booked = home.store.one("SELECT MIN(confirmed_at) AS t FROM bookings")["t"]
        self.assertLess(saved, booked)
        home.close()

    def test_readback_in_another_org_scope_is_refused(self) -> None:
        self._refused("WRONG_ORG_SCOPE", view_org="ORG-MODEL-OTHER", entitlement="ENT-MODEL-OTHER-SHIPVIEW")
        item = self.home.work_items(kind="READBACK_FAILED")[0]
        self.assertEqual((item["owner_role"], item["status"]), ("it", "open"))

    def test_readback_without_entitlement_is_refused(self) -> None:
        self._refused("NOT_ENTITLED", entitlement="ENT-MODEL-RHEIN-BILLVIEW")

    def test_readback_with_changed_facts_or_other_po_is_refused(self) -> None:
        self._refused("FACTS_MISMATCH", readback_ref="RB-MODEL-F1", facts_hash="0" * 64)
        other = {**ORDER.as_dict(), "customer_order_id": "PO-MODEL-8802"}
        self._refused("ORDER_KEY_MISMATCH", readback_ref="RB-MODEL-F2", read_order=other)
        self._refused("BEFORE_RECEIPT", readback_ref="RB-MODEL-F3", at="2027-01-12T07:14:00Z")
        missing = self.home.record_readback({**readback_record(self.home), "readback_ref": "RB-MODEL-F4",
                                             "order": other, "read_order": other})
        self.assertEqual((missing.authorized, missing.reason), (False, "ORDER_NOT_FOUND"))
        self.assertEqual(len(self.home.work_items(kind="READBACK_FAILED")), 2, "one item per order")

    def test_readback_by_unlisted_reader_is_refused(self) -> None:
        self._refused("READER_NOT_LISTED", reader="SCRIPT-MODEL-UNLISTED")

    def test_readback_requires_the_observed_order_key(self) -> None:
        record = readback_record(self.home)
        del record["read_order"]
        result = self.home.record_readback(record)
        self.assertEqual((result.authorized, result.reason), (False, "ORDER_KEY_MISMATCH"))
        self.assertEqual(self.home.outbox(), [])

    def test_readback_reference_replays_only_the_same_check(self) -> None:
        first = readback_record(self.home)
        self.assertTrue(self.home.record_readback(first).authorized)
        submit(self.home, OTHER_ORDER_FIXTURE)
        other = self.home.record_readback(readback_record(
            self.home, OTHER_ORDER, readback_ref="RB-MODEL-SECOND-ORDER", at="2027-01-12T08:01:00Z"
        ))
        self.assertTrue(other.authorized)
        wrong_scope = readback_record(self.home, OTHER_ORDER, readback_ref=first["readback_ref"],
                                      at="2027-01-12T08:01:00Z")
        for record in (wrong_scope, {**first, "reader": "SCRIPT-MODEL-UNLISTED"}):
            with self.subTest(record=record):
                result = self.home.record_readback(record)
                self.assertEqual((result.authorized, result.receipt_id, result.reason),
                                 (False, None, "READBACK_REF_REUSED"))
        missing_observed_key = {name: value for name, value in first.items() if name != "read_order"}
        replay = self.home.record_readback(missing_observed_key)
        self.assertEqual((replay.authorized, replay.receipt_id, replay.reason),
                         (False, None, "ORDER_KEY_MISMATCH"))
        self.assertEqual(len(self.home.outbox()), 2)

    def test_failed_readback_recovers_and_closes_its_item(self) -> None:
        self._refused("WRONG_ORG_SCOPE", readback_ref="RB-MODEL-FAIL-1", view_org="ORG-MODEL-OTHER")
        replay = self.home.record_readback(readback_record(self.home, readback_ref="RB-MODEL-FAIL-1",
                                                           view_org="ORG-MODEL-OTHER"))
        self.assertEqual((replay.authorized, replay.reason), (False, "WRONG_ORG_SCOPE"))
        result = self.home.record_readback(readback_record(self.home))
        self.assertTrue(result.authorized)
        item = self.home.work_items(kind="READBACK_FAILED")[0]
        self.assertEqual((item["status"], item["resolution"]), ("closed", "authorized readback"))
        self.assertEqual(len(self.home.outbox()), 1)


if __name__ == "__main__":
    unittest.main()
