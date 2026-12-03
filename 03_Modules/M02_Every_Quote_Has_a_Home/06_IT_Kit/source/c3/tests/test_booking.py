from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from c2.archive import SimulatedArchive
from c2.journal import QuoteJournal
from c2.records import ArchiveState, CustomerState, Scope, VerifiedActor
from c2.workflow import QuoteWorkflow
from model.catalog import load_catalog
from model.pricing import MODEL_NOW, QuoteRequest

from c3.archive import SimulatedBookingArchive
from c3.records import (
    CapacityStatus, Channel, OrderRequest, OrderStatus, VerifiedCapacityEvent, VerifiedSource,
)
from c3.workflow import BookingWorkflow


ALPHA = Scope("MODEL-ALPHA", "MODEL-KINWARD-TEST")
BETA = Scope("MODEL-BETA", "MODEL-KINWARD-TEST")
GUEST = Scope("GUEST-0A1B2C3D4E5F", "MODEL-KINWARD-TEST")
OTHER_AREA = Scope(ALPHA.organization, "MODEL-OTHER-AREA")
FIRM = QuoteRequest(product="HAM-HOU-FCL-PORT", pickup="2026-12-15", units=2)
BUDGET = QuoteRequest(product="RUHR-HOU-PROJECT", pickup="2027-04-15", units=2)
RETENTION = timedelta(minutes=15)


class BookingTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.database = Path(scratch.name) / "workflow.sqlite"
        self.now = MODEL_NOW
        self.archive = SimulatedBookingArchive()
        self.quotes = QuoteWorkflow(QuoteJournal(self.database), SimulatedArchive(), load_catalog(), lambda: self.now)
        self.orders = self.restart()
        self.portal = VerifiedSource(ALPHA, Channel.PORTAL, "MODEL-CUSTOMER-1")
        self.edi = VerifiedSource(ALPHA, Channel.EDI, "MODEL-EDI-PARTNER-1")
        self.email = VerifiedSource(ALPHA, Channel.VERIFIED_EMAIL, "MODEL-MAIL-BINDING-1")

    def restart(self, delay=timedelta(0)):
        return BookingWorkflow(QuoteJournal(self.database), self.archive, lambda: self.now + delay, RETENTION)

    def quote(self, shipment=FIRM, scope=ALPHA, previous=None, publish=True):
        actor = VerifiedActor(scope, "customer")
        intention = self.quotes.start_reoffer(actor, previous) if previous else self.quotes.start_quote(actor)
        reference = self.quotes.submit(actor, intention.id, intention.id, shipment)
        if publish:
            for _ in range(4):
                state = self.quotes.archive_step(reference)
            self.assertEqual(state, ArchiveState.ARCHIVED_UNPUBLISHED)
            self.assertEqual(self.quotes.customer_view(actor, reference).state, CustomerState.PUBLISHED)
        return reference

    def order(self, quote, *, delivery="DELIVERY-01", version=1, po="PO-101", shipment=FIRM):
        return OrderRequest(delivery, shipment, quote, version, po)

    def booking(self, reference):
        self.assertEqual(self.orders.archive_step(reference).status, OrderStatus.PROCESSING)
        confirmed = self.orders.archive_step(reference)
        self.assertEqual(confirmed.status, OrderStatus.BOOKED)
        self.assertEqual(confirmed.capacity, CapacityStatus.PENDING)
        return confirmed

    def cutoff(self, quote):
        document = json.loads(self.quotes.pricing_document(VerifiedActor(ALPHA, "pricing"), quote))
        return datetime.fromisoformat(document["calculation"]["accept_by"])

    def assert_refusal(self, result, reason, status=OrderStatus.REVIEW_REQUIRED):
        self.assertEqual(result.status, status)
        self.assertEqual(result.reason, reason)
        self.assertIsNone(result.order_reference)
        self.assertIsNone(result.booking_number)
        self.assertIsNone(result.capacity)

    def test_b01_parallel_portal_and_edi_within_100_ms_share_one_booking(self):
        quote = self.quote()
        first = self.order(quote, delivery="PORTAL-EVENT")
        second = self.order(quote, delivery="EDI-EVENT")
        edi_worker = self.restart(delay=timedelta(milliseconds=70))
        barrier = Barrier(2)

        def deliver(service, source, request):
            barrier.wait(timeout=5)
            return service.receive(source, request)

        with ThreadPoolExecutor(max_workers=2) as pool:
            portal = pool.submit(deliver, self.orders, self.portal, first)
            edi = pool.submit(deliver, edi_worker, self.edi, second)
            accepted = portal.result(timeout=10)
            self.assertEqual(edi.result(timeout=10), accepted)
            work = [pool.submit(service.archive_step, accepted.order_reference)
                    for service in (self.orders, edi_worker)]
            self.assertEqual({task.result(timeout=10).status for task in work},
                             {OrderStatus.PROCESSING, OrderStatus.BOOKED})

        with self.orders.journal.transaction() as db:
            received = [datetime.fromisoformat(row["received_at"]) for row in db.execute(
                "SELECT received_at FROM order_delivery ORDER BY received_at",
            )]
        self.assertEqual(received[1] - received[0], timedelta(milliseconds=70))
        self.assertEqual(self.archive.writes, (accepted.order_reference,))
        portal_status = self.orders.delivery_status(self.portal, first.delivery_id)
        edi_status = self.orders.delivery_status(self.edi, second.delivery_id)
        self.assertEqual(portal_status, edi_status)
        self.assertIsNotNone(portal_status.booking_number)
        self.assertEqual(portal_status.capacity, CapacityStatus.PENDING)

    def test_b01_lost_ack_and_delayed_read_recover_existing_number_after_restart(self):
        quote = self.quote()
        accepted = self.orders.receive(self.portal, self.order(quote))
        self.archive.fail_next_write("lost_ack", unconfirmed_reads=1)
        self.assertEqual(self.orders.archive_step(accepted.order_reference).status, OrderStatus.PROCESSING)
        restarted = self.restart()
        self.assertEqual(restarted.pending_references(), (accepted.order_reference,))
        self.assertEqual(restarted.receive(self.edi, self.order(quote)), accepted)
        self.assertEqual(restarted.archive_step(accepted.order_reference).status, OrderStatus.PROCESSING)
        self.assertEqual(len(self.archive.writes), 1)
        self.assertIsNone(restarted.delivery_status(self.portal, "DELIVERY-01").booking_number)
        confirmed = restarted.archive_step(accepted.order_reference)
        self.assertEqual(confirmed.status, OrderStatus.BOOKED)
        self.assertEqual(confirmed, restarted.delivery_status(self.edi, "DELIVERY-01"))
        self.assertEqual(len(self.archive.read(accepted.order_reference).matches), 1)
        self.assertEqual(len(self.archive.writes), 1)
        self.assertEqual(restarted.pending_references(), ())

    def test_b01_crash_after_write_leaves_pending_reference_for_other_worker(self):
        accepted = self.orders.receive(self.portal, self.order(self.quote()))
        self.archive.fail_next_write("worker_crash", unconfirmed_reads=1)
        with self.assertRaisesRegex(RuntimeError, "Model restart"):
            self.orders.archive_step(accepted.order_reference)
        restarted = self.restart()
        self.assertEqual(restarted.pending_references(), (accepted.order_reference,))
        self.assertEqual(restarted.archive_step(accepted.order_reference).status, OrderStatus.PROCESSING)
        self.assertEqual(restarted.archive_step(accepted.order_reference).status, OrderStatus.BOOKED)
        self.assertEqual(len(self.archive.writes), 1)

    def test_b01_retry_write_requires_confirmed_absence(self):
        accepted = self.orders.receive(self.portal, self.order(self.quote()))
        self.archive.fail_next_write("before_write", unconfirmed_reads=1)
        self.orders.archive_step(accepted.order_reference)
        self.orders.archive_step(accepted.order_reference)
        self.assertEqual(len(self.archive.writes), 1)
        result = self.booking(accepted.order_reference)
        self.assertIsNotNone(result.booking_number)
        self.assertEqual(len(self.archive.writes), 2)
        self.assertEqual(len(self.archive.read(accepted.order_reference).matches), 1)

    def test_b01_multiple_remote_records_halt_the_booking(self):
        accepted = self.orders.receive(self.portal, self.order(self.quote()))
        self.orders.archive_step(accepted.order_reference)
        remote = self.archive.read(accepted.order_reference).matches[0]
        self.archive.create(remote.key)
        result = self.orders.archive_step(accepted.order_reference)
        self.assertEqual(result.status, OrderStatus.REVIEW_REQUIRED)
        self.assertIsNone(result.booking_number)
        self.assertEqual(result.reason, "BOOKING_READBACK_CONFLICT")
        self.assertEqual(self.orders.delivery_status(self.portal, "DELIVERY-01"), result)
        self.assertEqual(self.orders.archive_step(accepted.order_reference), result)
        self.assertEqual(len(self.archive.writes), 2)

    def test_b02_existing_po_binds_only_same_company_area_edition_and_scope(self):
        original = self.quote()
        accepted = self.orders.receive(self.portal, self.order(original))
        newer = self.quote(previous=original)
        different_area = self.quote(scope=OTHER_AREA)
        other_edi = replace(self.edi, scope=OTHER_AREA)
        variants = [
            (self.edi, self.order(original, delivery="D-2", version=2), "PURCHASE_ORDER_CONFLICT"),
            (self.edi, self.order(newer, delivery="D-3", version=2), "PURCHASE_ORDER_CONFLICT"),
            (other_edi, self.order(different_area, delivery="D-4"), "PURCHASE_ORDER_CONFLICT"),
            (self.edi, self.order(original, delivery="D-5", po="PO-NEW"), "PURCHASE_ORDER_CONFLICT"),
            (self.edi, self.order(original, delivery="D-6", shipment=FIRM.model_copy(update={"units": 3})),
             "SHIPMENT_SCOPE_CONFLICT"),
        ]
        for source, request, reason in variants:
            with self.subTest(delivery=request.delivery_id):
                self.assert_refusal(self.orders.receive(source, request), reason)
                self.assert_refusal(self.orders.delivery_status(source, request.delivery_id), reason)
        self.assertEqual(self.orders.pending_references(), (accepted.order_reference,))
        self.assertEqual(self.archive.writes, ())

    def test_b02_verified_email_resolves_the_bound_po_and_cannot_create_using_unknown_po(self):
        first = self.orders.receive(self.portal, self.order(self.quote(), po=" PO-101 "))
        confirmed = self.booking(first.order_reference)
        self.assertEqual(self.orders.receive(self.email, OrderRequest("MAIL-1", FIRM, purchase_order="PO-101")),
                         confirmed)
        self.assert_refusal(
            self.orders.receive(self.email, OrderRequest("MAIL-2", FIRM, purchase_order="PO-UNKNOWN")),
            "PURCHASE_ORDER_UNBOUND",
        )
        self.assertEqual(len(self.archive.writes), 1)

    def test_b02_exact_edition_accepts_without_po_and_preserves_the_original_binding(self):
        quote = self.quote()
        request = self.order(quote, po=None)
        first = self.orders.receive(self.portal, request)
        self.assertEqual(first, self.orders.receive(self.edi, request))
        self.assert_refusal(self.orders.receive(self.edi, self.order(quote, delivery="D-2")),
                            "PURCHASE_ORDER_CONFLICT")
        self.assertEqual(self.orders.pending_references(), (first.order_reference,))

    def test_b02_forged_payload_cannot_replace_verified_binding(self):
        quote = self.quote()
        request = self.order(quote)
        self.assert_refusal(self.orders.receive(self.edi, replace(request, claimed_organization=BETA.organization)),
                            "ORGANIZATION_BINDING_CONFLICT")
        self.assert_refusal(self.orders.receive(self.edi, replace(
            request, delivery_id="D-2", claimed_business_area=OTHER_AREA.business_area,
        )), "BUSINESS_AREA_BINDING_CONFLICT")
        other = replace(self.edi, scope=BETA)
        self.assert_refusal(self.orders.receive(other, request), "QUOTE_NOT_FOUND")
        self.assertEqual(self.orders.pending_references(), ())

    def test_b02_newer_published_binding_offer_sends_old_unaccepted_edition_to_review(self):
        old = self.quote()
        deadline = self.cutoff(old)
        self.now += timedelta(seconds=1)
        fresh = self.quote(previous=old)
        self.assert_refusal(self.orders.receive(self.portal, self.order(old)), "SUPERSEDED_EDITION")
        self.assertEqual(self.cutoff(old), deadline)
        result = self.orders.receive(self.portal, self.order(fresh, delivery="D-2", version=2))
        self.assertEqual(result.status, OrderStatus.PROCESSING)

    def test_b02_budget_explicitly_offers_requote_and_unpublished_firm_does_not_book(self):
        budget = self.quote(shipment=BUDGET)
        firm = self.quote(publish=False)
        self.assert_refusal(self.orders.receive(self.portal, self.order(budget, shipment=BUDGET)),
                            "BUDGET_QUOTE", OrderStatus.REQUOTE)
        self.assert_refusal(self.orders.receive(self.portal, self.order(firm, delivery="D-2")), "QUOTE_UNPUBLISHED")
        self.assertEqual(self.orders.pending_references(), ())

    def test_b02_same_delivery_id_with_changed_payload_does_not_supersede_receipt(self):
        quote = self.quote()
        original = self.order(quote)
        accepted = self.orders.receive(self.portal, original)
        same_end = FIRM.model_copy(update={"service_end": FIRM.pickup})
        self.assertEqual(self.orders.receive(self.portal, replace(original, shipment=same_end)), accepted)
        self.assert_refusal(self.orders.receive(self.portal, replace(original, quote_version=2)),
                            "DELIVERY_ID_CONFLICT")
        self.assertEqual(self.orders.delivery_status(self.portal, original.delivery_id), accepted)

    def test_b03_first_attempt_at_end_of_acceptance_period_requires_requote(self):
        quote = self.quote()
        self.now = self.cutoff(quote)
        self.assert_refusal(self.orders.receive(self.portal, self.order(quote)), "QUOTE_EXPIRED", OrderStatus.REQUOTE)
        self.assertEqual(self.archive.writes, ())
        self.assertEqual(self.orders.pending_references(), ())

    def test_b03_timely_acceptance_and_technical_retry_after_deadline_share_booking(self):
        quote = self.quote()
        self.now = self.cutoff(quote) - timedelta(seconds=1)
        request = self.order(quote)
        accepted = self.orders.receive(self.portal, request)
        self.now += timedelta(seconds=1)
        confirmed = self.booking(accepted.order_reference)
        self.assertEqual(self.orders.receive(self.portal, request), confirmed)
        self.assertEqual(self.orders.receive(self.edi, request), confirmed)

    def test_b03_after_receipt_retention_rechecks_original_booking_read_only(self):
        request = self.order(self.quote())
        accepted = self.orders.receive(self.portal, request)
        confirmed = self.booking(accepted.order_reference)
        self.now += RETENTION
        self.assertEqual(self.orders.expire_delivery_receipts(), 1)
        with self.assertRaises(LookupError):
            self.orders.delivery_status(self.portal, request.delivery_id)
        reads = len(self.archive.reads)
        self.assertEqual(self.orders.receive(self.portal, request), confirmed)
        self.assertEqual(self.archive.reads[reads:], (accepted.order_reference,))
        self.assertEqual(self.archive.writes, (accepted.order_reference,))

    def test_b03_unconfirmed_late_booking_and_old_unbound_delivery_never_create(self):
        request = self.order(self.quote())
        accepted = self.orders.receive(self.portal, request)
        self.booking(accepted.order_reference)
        self.now += RETENTION
        self.orders.expire_delivery_receipts()
        self.archive.delay_readback(accepted.order_reference, reads=1)
        delayed = replace(self.edi, issued_at=self.now - RETENTION)
        self.assert_refusal(self.orders.receive(delayed, request), "LATE_BOOKING_UNCONFIRMED")
        new_quote = self.quote()
        self.assert_refusal(self.orders.receive(delayed, self.order(new_quote, delivery="D-2", po="PO-NEXT")),
                            "LATE_DELIVERY_UNBOUND")
        self.assertEqual(self.orders.pending_references(), ())
        self.assertEqual(self.archive.writes, (accepted.order_reference,))

    def test_eq07_same_late_delivery_recovers_existing_booking_after_restart(self):
        request = self.order(self.quote())
        accepted = self.orders.receive(self.portal, request)
        confirmed = self.booking(accepted.order_reference)
        self.now += RETENTION + timedelta(seconds=1)
        self.assertEqual(self.orders.expire_delivery_receipts(), 1)
        self.archive.delay_readback(accepted.order_reference, reads=1)
        self.assert_refusal(self.orders.receive(self.portal, request), "LATE_BOOKING_UNCONFIRMED")

        restarted = self.restart()
        reads = len(self.archive.reads)
        self.assert_refusal(
            restarted.receive(self.portal, replace(request, quote_version=2)), "DELIVERY_ID_CONFLICT",
        )
        self.assert_refusal(
            restarted.receive(replace(self.portal, scope=BETA), request), "QUOTE_NOT_FOUND",
        )
        self.assertEqual(len(self.archive.reads), reads)
        self.assertEqual(restarted.receive(self.portal, request), confirmed)
        self.assertEqual(self.archive.reads[reads:], (accepted.order_reference,))
        self.assertEqual(restarted.delivery_status(self.portal, request.delivery_id), confirmed)

        repeated = restarted.receive(self.portal, replace(request, delivery_id="EQ07-TECH-RETRY"))
        self.assertEqual(repeated, confirmed)
        self.assertEqual(self.archive.writes, (accepted.order_reference,))

    def test_eq07_late_delivery_with_ambiguous_readback_stays_in_review(self):
        request = self.order(self.quote())
        accepted = self.orders.receive(self.portal, request)
        self.booking(accepted.order_reference)
        original_proof = self.archive.read(accepted.order_reference).matches[0]
        self.now += RETENTION + timedelta(seconds=1)
        self.orders.expire_delivery_receipts()
        self.archive.delay_readback(accepted.order_reference, reads=1)
        self.assert_refusal(self.orders.receive(self.portal, request), "LATE_BOOKING_UNCONFIRMED")

        self.archive.create(original_proof.key)
        writes = self.archive.writes
        reads = len(self.archive.reads)
        self.assert_refusal(self.orders.receive(self.portal, request), "LATE_BOOKING_UNCONFIRMED")
        self.assertEqual(self.archive.reads[reads:], (accepted.order_reference,))
        self.assertEqual(self.archive.writes, writes)

    def test_capacity_changes_only_on_separate_scoped_confirmed_event(self):
        accepted = self.orders.receive(self.portal, self.order(self.quote()))
        with self.assertRaises(LookupError):
            self.orders.confirm_capacity(VerifiedCapacityEvent(ALPHA, "MODEL-CW-BKG-000001", "CARRIER-STATUS-1"))
        booked = self.booking(accepted.order_reference)
        event = VerifiedCapacityEvent(ALPHA, booked.booking_number, "CARRIER-STATUS-1")
        with self.assertRaises(LookupError):
            self.orders.confirm_capacity(replace(event, scope=BETA))
        self.assertEqual(self.orders.delivery_status(self.portal, "DELIVERY-01").capacity, CapacityStatus.PENDING)
        self.orders.confirm_capacity(event)
        self.orders.confirm_capacity(event)
        self.assertEqual(self.orders.delivery_status(self.portal, "DELIVERY-01"),
                         replace(booked, capacity=CapacityStatus.CONFIRMED))
        with self.assertRaises(ValueError):
            self.orders.confirm_capacity(replace(event, evidence_reference="CONFLICTING-STATUS"))
        self.assertEqual(len(self.archive.writes), 1)

    def test_delivery_receipt_access_requires_same_verified_scope_and_source(self):
        request = self.order(self.quote())
        self.orders.receive(self.portal, request)
        for source in (replace(self.portal, scope=BETA), replace(self.portal, scope=OTHER_AREA),
                       replace(self.portal, principal="MODEL-OTHER-USER"), self.edi):
            with self.subTest(source=source), self.assertRaises(LookupError):
                self.orders.delivery_status(source, request.delivery_id)


    def test_w04_guest_books_only_after_onboarding(self):
        quote = self.quote(scope=GUEST)
        guest = VerifiedSource(GUEST, Channel.PORTAL, "MODEL-GUEST-SESSION")
        result = self.orders.receive(guest, self.order(quote))
        self.assertEqual((result.status, result.reason), (OrderStatus.REVIEW_REQUIRED, "ONBOARDING_REQUIRED"))
        self.assertIsNone(result.order_reference)
        self.assertEqual(self.orders.pending_references(), ())


if __name__ == "__main__":
    unittest.main()
