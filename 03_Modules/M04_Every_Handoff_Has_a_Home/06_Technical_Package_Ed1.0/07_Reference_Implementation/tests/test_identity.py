"""Order identity versus transport identity. MODEL data only."""

from __future__ import annotations

import json
import unittest

from handoff_home import HandoffHome, normalize_order
from handoff_home.journey import (
    ORDER,
    ORDER_FIXTURE,
    OTHER_ORDER,
    OTHER_ORDER_FIXTURE,
    first_proof,
    fixture,
    readback_record,
    submit,
)

EMAIL = "fixtures/orders/email_rhein_MAIL-MODEL-88.json"
PORTAL = "fixtures/orders/portal_rhein_PORTAL-MODEL-9.json"
AMENDMENT = "fixtures/orders/portal_rhein_PORTAL-MODEL-12_amendment.json"


class IdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = HandoffHome()

    def tearDown(self) -> None:
        self.home.close()

    def test_new_order_creates_one_order_and_one_technical_receipt(self) -> None:
        result = submit(self.home, ORDER_FIXTURE)
        self.assertEqual(result.disposition, "created")
        self.assertEqual(result.order, ORDER)
        self.assertEqual(len(self.home.orders()), 1)
        self.assertEqual(len(self.home.receipts()), 1)
        self.assertEqual(self.home.outbox(), [], "no notice before an authorized readback")

    def test_duplicate_message_is_one_receipt_and_no_new_notice(self) -> None:
        first = submit(self.home, ORDER_FIXTURE)
        self.home.record_readback(readback_record(self.home))
        second = submit(self.home, ORDER_FIXTURE, received_at="2027-01-12T07:16:00Z")
        self.assertEqual(second.disposition, "duplicate")
        self.assertEqual(second.receipt_id, first.receipt_id)
        self.assertEqual(second.order, ORDER)
        self.assertEqual(len(self.home.receipts()), 1)
        self.assertEqual(len(self.home.outbox()), 1)

    def test_reused_transport_id_with_new_content_is_held(self) -> None:
        submit(self.home, ORDER_FIXTURE)
        data = fixture(ORDER_FIXTURE)
        changed = {**data["payload"], "pickup": "MODEL-OTHER-YARD"}
        result = self.home.submit_order({**data["envelope"], "received_at": "2027-01-12T07:20:00Z"}, changed)
        self.assertEqual((result.disposition, result.reason), ("held", "TRANSPORT_ID_REUSED"))
        self.assertEqual(result.order, ORDER)
        stored = json.loads(self.home.orders()[0]["facts_json"])
        self.assertEqual(stored["pickup_place"], "KAISERAUGST-YARD")
        items = self.home.work_items(kind="TRANSPORT_ID_REUSED")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["owner_role"], "integration_lead")
        self.home.submit_order({**data["envelope"], "received_at": "2027-01-12T07:21:00Z"}, changed)
        self.assertEqual(len(self.home.work_items(kind="TRANSPORT_ID_REUSED")), 1, "a replay opens no second item")

    def test_copy_by_email_attaches_to_the_same_order(self) -> None:
        submit(self.home, ORDER_FIXTURE)
        self.home.record_readback(readback_record(self.home))
        result = submit(self.home, EMAIL)
        self.assertEqual(result.disposition, "copy")
        self.assertEqual(result.order, ORDER)
        self.assertEqual(len(self.home.orders()), 1)
        self.assertEqual(len(self.home.receipts()), 2)
        self.assertEqual([row["publication_kind"] for row in self.home.outbox()], ["customer_receipt"])

    def test_email_without_authorized_extraction_is_held_and_recovers(self) -> None:
        submit(self.home, ORDER_FIXTURE)
        held = submit(self.home, EMAIL, extraction={"extractor": "MSG-EXTRACTOR-MODEL", "authorized": False})
        self.assertEqual((held.disposition, held.reason), ("held", "EXTRACTION_NOT_AUTHORIZED"))
        self.assertIsNone(held.order)
        item = self.home.work_items(kind="EXTRACTION_NOT_AUTHORIZED")[0]
        self.assertEqual((item["owner_role"], item["deputy_role"]), ("message_pilot_owner", "it"))
        unlisted = submit(self.home, EMAIL, extraction={"extractor": "EXTRACTOR-NOT-LISTED", "authorized": True})
        self.assertEqual(unlisted.reason, "EXTRACTION_NOT_AUTHORIZED")
        recovered = submit(self.home, EMAIL)
        self.assertEqual((recovered.disposition, recovered.order), ("copy", ORDER))
        item = self.home.work_items(kind="EXTRACTION_NOT_AUTHORIZED")[0]
        self.assertEqual((item["status"], item["resolution"]), ("closed", "resubmitted and accepted"))

    def test_same_transport_id_in_second_org_keeps_both_orders(self) -> None:
        self.assertEqual(fixture(ORDER_FIXTURE)["envelope"]["transport_message_id"],
                         fixture(OTHER_ORDER_FIXTURE)["envelope"]["transport_message_id"])
        ours = submit(self.home, ORDER_FIXTURE)
        theirs = submit(self.home, OTHER_ORDER_FIXTURE)
        self.assertEqual((ours.disposition, theirs.disposition), ("created", "created"))
        self.assertEqual((ours.order, theirs.order), (ORDER, OTHER_ORDER))
        self.assertNotEqual(ours.receipt_id, theirs.receipt_id)
        self.assertEqual({row["org_id"] for row in self.home.orders()}, {"ORG-MODEL-RHEIN", "ORG-MODEL-OTHER"})
        again = submit(self.home, OTHER_ORDER_FIXTURE)
        self.assertEqual((again.disposition, again.order), ("duplicate", OTHER_ORDER))

    def test_same_po_from_second_org_is_a_separate_order(self) -> None:
        submit(self.home, ORDER_FIXTURE)
        result = submit(self.home, OTHER_ORDER_FIXTURE, transport_message_id="EDI-MODEL-OTHER-55")
        self.assertEqual(result.disposition, "created")
        self.assertEqual(result.order, OTHER_ORDER)
        self.assertEqual(len(self.home.orders()), 2)

    def test_payload_org_claim_must_match_verified_org(self) -> None:
        data = fixture(ORDER_FIXTURE)
        result = self.home.submit_order({**data["envelope"], "verified_org": "ORG-MODEL-OTHER"}, data["payload"])
        self.assertEqual((result.disposition, result.reason), ("held", "ORG_MISMATCH"))
        self.assertEqual(self.home.orders(), [])
        self.assertEqual(self.home.work_items(kind="ORG_MISMATCH")[0]["owner_role"], "it")

    def test_unregistered_channel_is_held_for_the_lead(self) -> None:
        result = submit(self.home, EMAIL, verified_org="ORG-MODEL-OTHER")
        self.assertEqual((result.disposition, result.reason), ("held", "CHANNEL_NOT_SUPPORTED"))
        self.assertEqual(self.home.work_items(kind="CHANNEL_NOT_SUPPORTED")[0]["owner_role"], "integration_lead")

    def test_unreadable_order_is_held_with_one_item(self) -> None:
        data = fixture(ORDER_FIXTURE)
        for change in ({"quote": "Q-MODEL-2207"}, {"equipment": []}, {"equipment": [{"type": "20GP", "id": "MODU4400018"}]},
                       {"equipment": [{"type": "40HC", "id": "NOT-A-UNIT"}]}):
            tmid = f"EDI-MODEL-BAD-{len(self.home.receipts())}"
            result = self.home.submit_order({**data["envelope"], "transport_message_id": tmid},
                                            {**data["payload"], **change})
            self.assertEqual((result.disposition, result.reason), ("held", "NORMALIZATION_FAILED"))
        portal = fixture(PORTAL)
        bad_edition = self.home.submit_order({**portal["envelope"], "transport_message_id": "PORTAL-MODEL-BAD"},
                                             {**portal["payload"], "quote_edition": "first"})
        self.assertEqual(bad_edition.reason, "NORMALIZATION_FAILED")
        missing = self.home.submit_order({**portal["envelope"], "transport_message_id": "PORTAL-MODEL-BAD-2"},
                                         {k: v for k, v in portal["payload"].items() if k != "po"})
        self.assertEqual(missing.reason, "NORMALIZATION_FAILED")
        self.assertEqual(self.home.orders(), [])
        self.assertEqual(len(self.home.work_items(kind="NORMALIZATION_FAILED")), 6)

    def test_order_facts_normalize_the_same_on_three_channels(self) -> None:
        hashes = set()
        for relative in (ORDER_FIXTURE, EMAIL, PORTAL):
            data = fixture(relative)
            submission = normalize_order(data["envelope"], data["payload"], self.home.canon)
            self.assertEqual(submission.key(), ORDER)
            hashes.add(submission.facts_hash)
        self.assertEqual(len(hashes), 1)
        data = fixture(ORDER_FIXTURE)
        from handoff_home import NormalizationError

        with self.assertRaises(NormalizationError):
            normalize_order({**data["envelope"], "channel": "fax"}, data["payload"], self.home.canon)
        with self.assertRaises(NormalizationError):
            normalize_order({**data["envelope"], "received_at": "2027-01-12 07:15"}, data["payload"], self.home.canon)

    def test_amendment_keeps_stored_facts_and_verified_pickup(self) -> None:
        first_proof(self.home, ("api_edi",))
        result = submit(self.home, AMENDMENT)
        self.assertEqual((result.disposition, result.order), ("amendment", ORDER))
        stored = json.loads(self.home.orders()[0]["facts_json"])
        self.assertEqual(stored["delivery_place"], "HOUSTON-CONSIGNEE")
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertTrue(view["change_in_review"])
        self.assertEqual([m["kind"] for m in view["milestones"]], ["pickup_completed"])
        self.assertEqual(self.home.work_items(kind="AMENDMENT")[0]["owner_role"], "basel_export_desk")


if __name__ == "__main__":
    unittest.main()
