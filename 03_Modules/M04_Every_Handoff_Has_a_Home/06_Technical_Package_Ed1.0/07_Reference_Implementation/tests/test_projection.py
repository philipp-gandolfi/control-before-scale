"""Shipping and billing projections. The shipping projection has no invoice field. MODEL data only."""

from __future__ import annotations

import json
import unittest

from handoff_home import HandoffHome
from handoff_home.journey import (
    ORDER,
    ORDER_FIXTURE,
    OTHER_ORDER,
    OTHER_ORDER_FIXTURE,
    first_proof,
    full_journey,
    readback_record,
    submit,
)

SHIPPING_KEYS = {"purchase_order_reference", "organization", "saved", "milestones", "change_in_review"}


class ProjectionTests(unittest.TestCase):
    def test_shipping_projection_has_no_invoice_field_after_release(self) -> None:
        home = full_journey(HandoffHome())
        view = home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual(set(view), SHIPPING_KEYS)
        text = json.dumps(view)
        self.assertNotIn("invoice", text.casefold())
        self.assertNotIn("INV-MODEL-300", text)
        lead_view = home.shipping_view("CON-MODEL-RHEIN-LOG", ORDER)
        self.assertEqual(lead_view, view)
        home.close()

    def test_billing_view_shows_invoice_only_after_finance_release(self) -> None:
        home = first_proof(HandoffHome(), ("api_edi",))
        self.assertEqual(home.billing_view("CON-MODEL-RHEIN-BILL", ORDER)["invoices"], [])
        invoice = home.canon.timeline_event("T24")
        home.release_invoice(ORDER, invoice_ref=invoice["invoice_ref"], by_role="finance", at=invoice["at"])
        billing = home.billing_view("CON-MODEL-RHEIN-BILL", ORDER)
        self.assertEqual(billing["invoices"], [{"invoice_ref": "INV-MODEL-300", "released_at": invoice["at"]}])
        self.assertIsNone(home.billing_view("CON-MODEL-RHEIN-SHIP", ORDER), "the shipping contact has no billing view")
        self.assertIsNone(home.shipping_view("CON-MODEL-RHEIN-BILL", ORDER), "billing does not use the shipping card")
        self.assertIsNone(home.billing_view("CON-MODEL-OTHER-BILL", ORDER))
        home.close()

    def test_only_finance_can_release_an_invoice(self) -> None:
        home = first_proof(HandoffHome(), ("api_edi",))
        for role in ("integration_lead", "account_manager", "basel_export_desk", "sponsor", "it"):
            with self.assertRaises(PermissionError):
                home.release_invoice(ORDER, invoice_ref="INV-MODEL-301", by_role=role, at="2027-02-05T10:00:00Z")
        self.assertEqual(home.billing_view("CON-MODEL-RHEIN-BILL", ORDER)["invoices"], [])
        home.close()

    def test_other_org_contact_reads_nothing(self) -> None:
        home = HandoffHome()
        submit(home, ORDER_FIXTURE)
        submit(home, OTHER_ORDER_FIXTURE)
        home.record_readback(readback_record(home))
        early = home.record_readback(readback_record(home, OTHER_ORDER))
        self.assertEqual(early.reason, "BEFORE_RECEIPT", "the other order arrived at 8 a.m. UTC")
        home.record_readback(readback_record(home, OTHER_ORDER, readback_ref="RB-MODEL-OTHER-2",
                                             at="2027-01-12T08:00:05Z"))
        self.assertIsNone(home.shipping_view("CON-MODEL-OTHER-SHIP", ORDER))
        self.assertIsNone(home.shipping_view("CON-MODEL-RHEIN-SHIP", OTHER_ORDER))
        theirs = home.shipping_view("CON-MODEL-OTHER-SHIP", OTHER_ORDER)
        ours = home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual((theirs["organization"], ours["organization"]), ("ORG-MODEL-OTHER", "ORG-MODEL-RHEIN"))
        self.assertNotEqual(theirs["saved"]["receipt_id"], ours["saved"]["receipt_id"])
        self.assertIsNone(home.shipping_view("CON-MODEL-NOBODY", ORDER))
        missing = type(ORDER)("ORG-MODEL-RHEIN", "PO", "PO-MODEL-0000")
        self.assertIsNone(home.shipping_view("CON-MODEL-RHEIN-SHIP", missing))
        home.close()

    def test_shipping_view_shows_only_the_pilot_facts(self) -> None:
        home = full_journey(HandoffHome())
        verified = [row["kind"] for row in home.evidence(ORDER) if row["status"] == "verified"]
        self.assertEqual(len(verified), 12)
        self.assertIn("delivered", verified)
        view = home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual([m["kind"] for m in view["milestones"]], ["pickup_completed"])
        self.assertEqual({row["publication_kind"] for row in home.outbox()}, {"customer_receipt", "milestone"})
        self.assertEqual(len(home.outbox()), 2)
        home.close()

    def test_card_at_freeze_time_matches_canon(self) -> None:
        home = full_journey(HandoffHome())
        canon = home.canon
        frozen = canon["promises"]["card"]["frozen_at"]
        reader = canon["promises"]["card"]["reader"]
        card = home.shipping_view(reader, ORDER, as_of=frozen)
        self.assertEqual(card["saved"]["saved_at"], canon.timeline_event("T02")["at"])
        pickup = canon.timeline_event("T09")
        self.assertEqual([(m["label"], m["occurred_at"], m["evidence_id"]) for m in card["milestones"]],
                         [("Picked up", pickup["at"], pickup["evidence_id"])])
        early = home.shipping_view(reader, ORDER, as_of="2027-01-12T07:15:00Z")
        self.assertIsNone(early["saved"])
        before_pickup = home.shipping_view(reader, ORDER, as_of="2027-01-13T06:00:00Z")
        self.assertEqual(before_pickup["milestones"], [])
        home.close()


if __name__ == "__main__":
    unittest.main()
