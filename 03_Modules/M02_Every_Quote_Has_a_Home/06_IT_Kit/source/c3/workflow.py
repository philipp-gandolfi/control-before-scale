"""Resolve verified channel orders to a single, recoverable booking."""

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import sqlite3
from uuid import uuid4

from c2.archive import ArchiveOutcomeUnknown
from c2.documents import canonical_json, digest
from c2.journal import QuoteJournal
from c2.records import ArchiveState, Scope, normalized_input
from model.catalog import is_guest

from .archive import BookingArchive, BookingRead
from .journal import DELIVERY_KEY_WHERE, QUOTE_LOOKUP, initialize_bookings
from .records import (
    BookingConfirmation, BookingKey, BookingState, CapacityStatus, Channel,
    OrderRequest, OrderResult, OrderStatus, VerifiedCapacityEvent, VerifiedSource,
)


PENDING = (BookingState.PENDING, BookingState.ARCHIVE_UNKNOWN)


class BookingWorkflow:
    def __init__(
        self, journal: QuoteJournal, archive: BookingArchive,
        clock: Callable[[], datetime], delivery_retention: timedelta,
    ):
        if delivery_retention <= timedelta(0):
            raise ValueError("Technical delivery receipts need a positive retention period")
        self.journal = journal
        self.archive = archive
        self.clock = clock
        self.retention = delivery_retention
        initialize_bookings(journal)

    def receive(self, source: VerifiedSource, request: OrderRequest) -> OrderResult:
        now = self._now()
        issued_at = self._utc(source.issued_at) if source.issued_at is not None else None
        if issued_at is not None and issued_at > now:
            raise ValueError("The verified send time is in the future")
        request = replace(
            request, delivery_id=self._reference(request.delivery_id) or "",
            purchase_order=self._reference(request.purchase_order),
            quote_reference=self._reference(request.quote_reference),
        )
        key = self._delivery_key(source, request.delivery_id)
        shipment = digest(canonical_json(normalized_input(request.shipment)))
        payload = digest(canonical_json({
            "shipment_sha256": shipment,
            "quote_reference": request.quote_reference,
            "quote_version": request.quote_version,
            "purchase_order": request.purchase_order,
            "claimed_organization": request.claimed_organization,
            "claimed_business_area": request.claimed_business_area,
        }))
        cutoff = now - self.retention
        with self.journal.transaction() as db:
            prior = db.execute("SELECT * FROM order_delivery " + DELIVERY_KEY_WHERE, key).fetchone()
            if prior is not None:
                if prior["payload_sha256"] != payload:
                    return self._refuse("DELIVERY_ID_CONFLICT")
                temporary_readback = (
                    prior["order_reference"] is None and prior["reason"] == "LATE_BOOKING_UNCONFIRMED"
                )
                if datetime.fromisoformat(prior["received_at"]) > cutoff and not temporary_readback:
                    return self._delivery_view(db, prior)
                db.execute("DELETE FROM order_delivery " + DELIVERY_KEY_WHERE, key)

            delayed = prior is not None or (issued_at is not None and issued_at <= cutoff)
            result = self._resolve(db, source.scope, request, shipment, now, delayed)
            db.execute(
                """
                INSERT INTO order_delivery (
                    organization, business_area, channel, principal, delivery_id, payload_sha256,
                    received_at, order_reference, refusal_status, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*key, payload, self._iso(now), result.order_reference,
                 result.status if result.order_reference is None else None,
                 result.reason if result.order_reference is None else None),
            )
            return result

    def delivery_status(self, source: VerifiedSource, delivery_id: str) -> OrderResult:
        key = self._delivery_key(source, self._reference(delivery_id) or "")
        cutoff = self._iso(self._now() - self.retention)
        with self.journal.transaction() as db:
            row = db.execute(
                "SELECT * FROM order_delivery " + DELIVERY_KEY_WHERE + " AND received_at > ?",
                (*key, cutoff),
            ).fetchone()
            if row is None:
                raise LookupError("Delivery not found")
            return self._delivery_view(db, row)

    def expire_delivery_receipts(self) -> int:
        cutoff = self._iso(self._now() - self.retention)
        with self.journal.transaction() as db:
            return db.execute("DELETE FROM order_delivery WHERE received_at <= ?", (cutoff,)).rowcount

    def pending_references(self) -> tuple[str, ...]:
        with self.journal.transaction() as db:
            rows = db.execute(
                "SELECT reference FROM order_booking WHERE state IN (?, ?) ORDER BY accepted_at, reference",
                PENDING,
            )
            return tuple(row["reference"] for row in rows)

    def archive_step(self, reference: str) -> OrderResult:
        # receive commits the canonical reference before any external write.
        # The SQLite lock serializes the workers of this model.
        with self.journal.transaction() as db:
            row = self._booking(db, reference)
            if row["state"] not in PENDING:
                return self._view(row)
            key = self._booking_key(row)
            try:
                evidence = self.archive.read(reference)
                if not evidence.confirmed:
                    return self._set_state(db, reference, BookingState.ARCHIVE_UNKNOWN)
                if not evidence.matches:
                    self.archive.create(key)
                    return self._set_state(db, reference, BookingState.PENDING)
            except ArchiveOutcomeUnknown:
                return self._set_state(db, reference, BookingState.ARCHIVE_UNKNOWN)

            proof = self._matching_proof(evidence, key)
            if proof is None:
                return self._set_state(db, reference, BookingState.REVIEW_REQUIRED)
            return self._confirm(db, row, proof)

    def confirm_capacity(self, event: VerifiedCapacityEvent) -> None:
        evidence = self._reference(event.evidence_reference)
        if evidence is None:
            raise ValueError("A capacity event needs evidence")
        with self.journal.transaction() as db:
            row = db.execute(
                """
                SELECT * FROM order_booking WHERE booking_number = ? AND organization = ? AND business_area = ?
                """,
                (event.booking_number, *event.scope.parameters()),
            ).fetchone()
            if row is None or row["state"] != BookingState.CONFIRMED:
                raise LookupError("Confirmed booking not found")
            if row["capacity_evidence"] is not None and row["capacity_evidence"] != evidence:
                raise ValueError("Conflicting capacity evidence for a confirmed event")
            db.execute("UPDATE order_booking SET capacity_evidence = ? WHERE reference = ?",
                       (evidence, row["reference"]))

    def _resolve(
        self, db: sqlite3.Connection, scope: Scope, request: OrderRequest,
        shipment: str, now: datetime, delayed: bool,
    ) -> OrderResult:
        if is_guest(scope.organization):
            return self._refuse("ONBOARDING_REQUIRED")
        if request.claimed_organization is not None and request.claimed_organization != scope.organization:
            return self._refuse("ORGANIZATION_BINDING_CONFLICT")
        if request.claimed_business_area is not None and request.claimed_business_area != scope.business_area:
            return self._refuse("BUSINESS_AREA_BINDING_CONFLICT")
        reference, version, po = request.quote_reference, request.quote_version, request.purchase_order
        if (reference is None) != (version is None) or (
            version is not None and (type(version) is not int or version < 1)
        ):
            return self._refuse("QUOTE_KEY_INCOMPLETE")
        if reference is None and po is None:
            return self._refuse("ORDER_KEY_MISSING")

        by_po = None
        if po is not None:
            by_po = db.execute(
                "SELECT * FROM order_booking WHERE organization = ? AND purchase_order = ?",
                (scope.organization, po),
            ).fetchone()
        if by_po is not None and (by_po["business_area"] != scope.business_area or (
            reference is not None and (by_po["quote_reference"], by_po["quote_version"]) != (reference, version)
        )):
            return self._refuse("PURCHASE_ORDER_CONFLICT")

        existing = by_po
        if existing is None and reference is not None:
            existing = db.execute(
                "SELECT * FROM order_booking WHERE quote_reference = ? AND organization = ? AND business_area = ?",
                (reference, *scope.parameters()),
            ).fetchone()
        if existing is not None:
            if version is not None and version != existing["quote_version"]:
                return self._refuse("QUOTE_VERSION_CONFLICT")
            if shipment != existing["shipment_sha256"]:
                return self._refuse("SHIPMENT_SCOPE_CONFLICT")
            if po is not None and po != existing["purchase_order"]:
                return self._refuse("PURCHASE_ORDER_CONFLICT")
            return self._existing_result(db, existing, now, delayed)

        if delayed:
            return self._refuse("LATE_DELIVERY_UNBOUND")
        if reference is None:
            return self._refuse("PURCHASE_ORDER_UNBOUND")
        quote = db.execute(QUOTE_LOOKUP, (reference, *scope.parameters())).fetchone()
        if quote is None:
            return self._refuse("QUOTE_NOT_FOUND")
        if version != quote["version"]:
            return self._refuse("QUOTE_VERSION_CONFLICT")
        if shipment != quote["input_sha256"]:
            return self._refuse("SHIPMENT_SCOPE_CONFLICT")
        if quote["kind"] == "budget":
            return self._refuse("BUDGET_QUOTE", OrderStatus.REQUOTE)
        if quote["kind"] != "firm" or quote["accept_by"] is None:
            return self._refuse("FIRM_QUOTE_REQUIRED")
        if now >= datetime.fromisoformat(quote["accept_by"]):
            return self._refuse("QUOTE_EXPIRED", OrderStatus.REQUOTE)
        if (quote["state"] != ArchiveState.PUBLISHED or quote["archived_at"] is None
                or quote["published_at"] is None or datetime.fromisoformat(quote["published_at"]) > now):
            return self._refuse("QUOTE_UNPUBLISHED")

        newer = db.execute(
            """
            SELECT published_at FROM edition
            WHERE family_id = ? AND version > ? AND kind = 'firm' AND state = ? AND archived_at IS NOT NULL
            """,
            (quote["family_id"], version, ArchiveState.PUBLISHED),
        )
        if any(datetime.fromisoformat(row["published_at"]) <= now for row in newer):
            return self._refuse("SUPERSEDED_EDITION")

        order_ref = f"EQ-BKG-{uuid4().hex.upper()}"
        db.execute(
            """
            INSERT INTO order_booking (
                reference, quote_reference, quote_version, organization, business_area,
                shipment_sha256, purchase_order, accepted_at, state
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (order_ref, reference, version, *scope.parameters(), shipment, po,
             self._iso(now), BookingState.PENDING),
        )
        return OrderResult(OrderStatus.PROCESSING, order_reference=order_ref)

    def _existing_result(
        self, db: sqlite3.Connection, row: sqlite3.Row, now: datetime, delayed: bool,
    ) -> OrderResult:
        late_booking = now - datetime.fromisoformat(row["accepted_at"]) >= self.retention
        if row["state"] == BookingState.REVIEW_REQUIRED or not (delayed or late_booking):
            return self._view(row)
        key = self._booking_key(row)
        try:
            evidence = self.archive.read(key.reference)
        except ArchiveOutcomeUnknown:
            return self._refuse("LATE_BOOKING_UNCONFIRMED")
        proof = self._matching_proof(evidence, key)
        if proof is None or (row["booking_number"] is not None and proof.booking_number != row["booking_number"]):
            return self._refuse("LATE_BOOKING_UNCONFIRMED")
        if row["state"] == BookingState.CONFIRMED:
            return self._view(row)
        return self._confirm(db, row, proof)

    @staticmethod
    def _delivery_key(source: VerifiedSource, delivery_id: str) -> tuple[str, ...]:
        if not source.principal.strip() or not isinstance(source.channel, Channel) or not delivery_id:
            raise ValueError("A delivery needs a verified channel, sender and delivery ID")
        return *source.scope.parameters(), source.channel, source.principal, delivery_id

    @staticmethod
    def _reference(value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if len(value) > 128:
            raise ValueError("References in the model may have at most 128 characters")
        return value or None

    @staticmethod
    def _booking(db: sqlite3.Connection, reference: str) -> sqlite3.Row:
        row = db.execute("SELECT * FROM order_booking WHERE reference = ?", (reference,)).fetchone()
        if row is None:
            raise LookupError("Order record not found")
        return row

    def _delivery_view(self, db: sqlite3.Connection, delivery: sqlite3.Row) -> OrderResult:
        if delivery["order_reference"] is None:
            return OrderResult(OrderStatus(delivery["refusal_status"]), reason=delivery["reason"])
        return self._view(self._booking(db, delivery["order_reference"]))

    @staticmethod
    def _booking_key(row: sqlite3.Row) -> BookingKey:
        return BookingKey(
            row["reference"], Scope(row["organization"], row["business_area"]),
            row["quote_reference"], row["quote_version"], row["shipment_sha256"], row["purchase_order"],
        )

    @staticmethod
    def _matching_proof(evidence: BookingRead, key: BookingKey) -> BookingConfirmation | None:
        if not evidence.confirmed or len(evidence.matches) != 1:
            return None
        proof = evidence.matches[0]
        if proof.key != key or not proof.booking_number.strip():
            return None
        return proof

    def _confirm(self, db: sqlite3.Connection, row: sqlite3.Row, proof: BookingConfirmation) -> OrderResult:
        duplicate = db.execute(
            "SELECT reference FROM order_booking WHERE booking_number = ? AND reference <> ?",
            (proof.booking_number, row["reference"]),
        ).fetchone()
        if duplicate is not None:
            return self._set_state(db, row["reference"], BookingState.REVIEW_REQUIRED)
        db.execute(
            "UPDATE order_booking SET state = ?, booking_number = ? WHERE reference = ?",
            (BookingState.CONFIRMED, proof.booking_number, row["reference"]),
        )
        return self._view(self._booking(db, row["reference"]))

    def _set_state(self, db: sqlite3.Connection, reference: str, state: BookingState) -> OrderResult:
        db.execute("UPDATE order_booking SET state = ? WHERE reference = ?", (state, reference))
        return self._view(self._booking(db, reference))

    @staticmethod
    def _refuse(reason: str, status: OrderStatus = OrderStatus.REVIEW_REQUIRED) -> OrderResult:
        return OrderResult(status, reason=reason)

    @staticmethod
    def _view(row: sqlite3.Row) -> OrderResult:
        ref = row["reference"]
        if row["state"] == BookingState.REVIEW_REQUIRED:
            return OrderResult(OrderStatus.REVIEW_REQUIRED, order_reference=ref, reason="BOOKING_READBACK_CONFLICT")
        if row["state"] == BookingState.CONFIRMED:
            capacity = CapacityStatus.CONFIRMED if row["capacity_evidence"] else CapacityStatus.PENDING
            return OrderResult(OrderStatus.BOOKED, ref, row["booking_number"], capacity)
        return OrderResult(OrderStatus.PROCESSING, order_reference=ref)

    def _now(self) -> datetime:
        return self._utc(self.clock())

    @staticmethod
    def _utc(moment: datetime) -> datetime:
        if moment.utcoffset() is None:
            raise ValueError("Acceptance and delivery need a time zone")
        return moment.astimezone(UTC)

    @staticmethod
    def _iso(moment: datetime) -> str:
        return moment.isoformat(timespec="microseconds")
