"""Run the synthetic portal, EDI and verified-email booking example."""

import argparse
from dataclasses import asdict
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from c2.archive import SimulatedArchive
from c2.journal import QuoteJournal
from c2.records import CustomerState, Scope, VerifiedActor
from c2.workflow import QuoteWorkflow
from model.catalog import load_catalog
from model.pricing import MODEL_NOW, QuoteRequest

from .archive import SimulatedBookingArchive
from .records import (
    CapacityStatus, Channel, OrderRequest, OrderStatus, VerifiedCapacityEvent, VerifiedSource,
)
from .workflow import BookingWorkflow


def simulate() -> dict:
    now = MODEL_NOW
    scope = Scope("MODEL-ALPHA", "MODEL-KINWARD-TEST")
    customer = VerifiedActor(scope, "customer")
    portal = VerifiedSource(scope, Channel.PORTAL, "MODEL-PORTAL")
    edi = VerifiedSource(scope, Channel.EDI, "MODEL-EDI")
    email = VerifiedSource(scope, Channel.VERIFIED_EMAIL, "MODEL-EMAIL")
    shipment = QuoteRequest(product="HAM-HOU-FCL-PORT", pickup="2026-12-15", units=2)
    retention = timedelta(minutes=15)
    gap = timedelta(milliseconds=70)
    archive = SimulatedBookingArchive()

    with TemporaryDirectory() as directory:
        journal = QuoteJournal(Path(directory) / "journal.sqlite")
        quotes = QuoteWorkflow(journal, SimulatedArchive(), load_catalog(), lambda: now)
        intention = quotes.start_quote(customer)
        quote = quotes.submit(customer, intention.id, "C3-QUOTE", shipment)
        for _ in range(4):
            quotes.archive_step(quote)
        if quotes.customer_view(customer, quote).state != CustomerState.PUBLISHED:
            raise RuntimeError("C3 needs a published quote from C2")

        orders = BookingWorkflow(journal, archive, lambda: now, retention)
        portal_request = OrderRequest("C3-PORTAL-01", shipment, quote, 1, "PO-MODEL-01")
        edi_request = OrderRequest("C3-EDI-01", shipment, quote, 1, "PO-MODEL-01")
        first = orders.receive(portal, portal_request)
        now += gap
        second = orders.receive(edi, edi_request)
        if first != second or first.order_reference is None:
            raise RuntimeError("The two channels were matched to different orders")

        reference = first.order_reference
        archive.fail_next_write("lost_ack", unconfirmed_reads=1)
        lost_ack = orders.archive_step(reference)
        restarted = BookingWorkflow(QuoteJournal(journal.path), archive, lambda: now, retention)
        open_after_restart = restarted.pending_references()
        unknown = restarted.archive_step(reference)
        confirmed = restarted.archive_step(reference)
        if (
            open_after_restart != (reference,)
            or lost_ack.status != OrderStatus.PROCESSING
            or unknown.status != OrderStatus.PROCESSING
            or confirmed.status != OrderStatus.BOOKED
            or confirmed.booking_number is None
            or confirmed.capacity != CapacityStatus.PENDING
        ):
            raise RuntimeError("Booking or restart returned an unexpected state")

        email_status = restarted.receive(email, OrderRequest("C3-EMAIL-01", shipment, purchase_order="PO-MODEL-01"))
        channel_statuses = {
            "portal": asdict(restarted.delivery_status(portal, portal_request.delivery_id)),
            "edi": asdict(restarted.delivery_status(edi, edi_request.delivery_id)),
            "verified_email": asdict(email_status),
        }
        if any(status != asdict(confirmed) for status in channel_statuses.values()):
            raise RuntimeError("The confirmed booking number differs between channels")
        restarted.confirm_capacity(VerifiedCapacityEvent(scope, confirmed.booking_number, "MODEL-SPACE-01"))
        capacity = restarted.delivery_status(portal, portal_request.delivery_id).capacity

        now += retention
        expired = restarted.expire_delivery_receipts()
        previous_reads = len(archive.reads)
        late = restarted.receive(portal, portal_request)
        if (
            expired != 3 or archive.reads[previous_reads:] != (reference,)
            or late.booking_number != confirmed.booking_number or capacity != CapacityStatus.CONFIRMED
        ):
            raise RuntimeError("The restart after the delivery receipts expired failed")
        entries = archive.read(reference)
        if not entries.confirmed or len(entries.matches) != 1 or archive.writes != (reference,):
            raise RuntimeError("Expected one booking record from exactly one write")

    return {
        "environment": "synthetic",
        "quote_reference": quote,
        "quote_version": 1,
        "portal_edi_arrival_gap_ms": gap // timedelta(milliseconds=1),
        "order_reference": reference,
        "first_archive_ack_lost": True,
        "first_read_after_restart": unknown.status,
        "archive_write_count": len(archive.writes),
        "archive_record_count": len(entries.matches),
        "status_after_booking_by_channel": channel_statuses,
        "capacity_after_separate_event": capacity,
        "expired_technical_receipts": expired,
        "late_original_booking_number": late.booking_number,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthetic C3 run across Portal, EDI and verified email")
    parser.add_argument("--output", type=Path, required=True, help="New JSON evidence file")
    args = parser.parse_args()
    payload = simulate()
    with args.output.open("x", encoding="utf-8") as target:
        json.dump(payload, target, ensure_ascii=False, indent=2)
        target.write("\n")


if __name__ == "__main__":
    main()
