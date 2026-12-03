"""One engine behind the customer door: C1 prices, C2 archives, C3 books, C6 mails.

The order never changes. The price is calculated, frozen and archived. The
archive is read back. Only then does the customer see the price, and only
then is the email queued. A guest gets the standard tariff and becomes a lead
for sales; a guest books only after onboarding.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import os
from pathlib import Path
import secrets
from threading import Event, Thread
import time
from typing import Callable

from c2.archive import QuoteArchive, SimulatedArchive
from c2.journal import QuoteJournal
from c2.records import ArchiveState, CustomerState, CustomerView, QuoteNotFound, Scope, VerifiedActor
from c2.workflow import PENDING, QuoteWorkflow
from c3.archive import BookingArchive, SimulatedBookingArchive
from c3.records import Channel, OrderRequest, OrderStatus, VerifiedSource
from c3.workflow import BookingWorkflow
from model.catalog import shifted_catalog
from model.pricing import MODEL_NOW, QuoteRequest

from .folder_archive import FolderBookingArchive, FolderQuoteArchive
from .identity import Identity, Limits, Session
from .mail import Attachment, FileSink, Message, Outbox, Sink, SmtpSink, enqueue
from .store import PortalStore


PACKAGE = Path(__file__).resolve().parent
ACCOUNTS = PACKAGE / "data" / "accounts.json"
MODEL_NOTE = "Prototype with synthetic test data. No real shipment, price or booking."


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    as_of: date = MODEL_NOW.date()
    archive: str = "folder"
    mail_dir: Path | None = None
    smtp: str | None = None
    sender: str = "Every Quote Has a Home <quotes@kinward-model.example>"
    sales_mailbox: str = "model-sales@kinward-model.example"
    quote_deadline: float = 8.0
    session_lifetime: timedelta = timedelta(hours=4)
    guest_retention: timedelta = timedelta(days=30)
    limits: Limits = field(default_factory=Limits)
    allowed_origins: tuple[str, ...] = ()


def model_clock(as_of: date) -> Callable[[], datetime]:
    """The model day at noon UTC, then real time: same prices on every run."""
    start = MODEL_NOW + timedelta(days=(as_of - MODEL_NOW.date()).days)
    started = time.monotonic()
    return lambda: start + timedelta(seconds=time.monotonic() - started)


def load_secret(path: Path) -> bytes:
    if not path.exists():
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as file:
            file.write(secrets.token_bytes(32))
    return path.read_bytes()


def money(currency: str, minor: int | None) -> str:
    return "" if minor is None else f"{currency} {minor // 100:,}.{minor % 100:02d}"


class QuotePortal:
    def __init__(
        self, settings: Settings, *, clock: Callable[[], datetime] | None = None,
        quote_archive: QuoteArchive | None = None, booking_archive: BookingArchive | None = None,
        sink: Sink | None = None,
    ):
        self.settings = settings
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.catalog = shifted_catalog((settings.as_of - MODEL_NOW.date()).days)
        self.clock = clock or model_clock(settings.as_of)
        database = settings.data_dir / "portal.sqlite"
        journal = QuoteJournal(database)
        self.store = PortalStore(database)
        # The door writes its Idempotency-Key and the C2 intention in one transaction; both need one file.
        if self.store.path != journal.path:
            raise RuntimeError("The portal store and the quote journal must share one database")
        folder = settings.archive == "folder"
        self.quote_archive = quote_archive or (
            FolderQuoteArchive(settings.data_dir / "archive" / "quotes") if folder else SimulatedArchive())
        self.booking_archive = booking_archive or (
            FolderBookingArchive(settings.data_dir / "archive" / "bookings") if folder else SimulatedBookingArchive())
        self.quotes = QuoteWorkflow(journal, self.quote_archive, self.catalog, self.clock)
        self.bookings = BookingWorkflow(journal, self.booking_archive, self.clock, timedelta(days=1))
        if sink is None:
            if settings.smtp:
                host, _, port = settings.smtp.rpartition(":")
                sink = SmtpSink(host or "localhost", int(port))
            else:
                sink = FileSink(settings.mail_dir or settings.data_dir / "mail")
        self.outbox = Outbox(self.store, sink, settings.sender, self.clock, self._attachment)
        self.identity = Identity(
            self.store, load_secret(settings.data_dir / "secret.key"), self.clock, sender_note=MODEL_NOTE,
            session_lifetime=settings.session_lifetime, limits=settings.limits,
        )
        self.identity.load_accounts(ACCOUNTS)
        self.outbox.recover()
        self._stop = Event()
        self._worker: Thread | None = None
        self._last_purge = 0.0

    # ---- public reads -------------------------------------------------------------

    def context(self) -> dict:
        now = self.clock()
        return {
            "environment": "prototype", "model": True, "today": now.date().isoformat(),
            "catalog_revision": self.catalog.revision, "note": MODEL_NOTE,
        }

    def products(self) -> list[dict]:
        return [
            {
                "code": code, "name": product.name, "scope": product.scope, "unit": product.unit,
                "max_units": product.max_units, "project": product.budget is not None,
            }
            for code, product in sorted(self.catalog.products.items(), key=lambda item: item[1].name + item[0])
        ]

    # ---- quotes -------------------------------------------------------------------

    def quote(self, session: Session, key: str, request: QuoteRequest) -> dict:
        actor = VerifiedActor(session.scope, "customer")
        return self._submit(session, key, request, lambda db: self.quotes.start_quote_in(db, actor))

    def reoffer(self, session: Session, source: str, key: str, request: QuoteRequest) -> dict:
        actor = VerifiedActor(session.scope, "customer")
        return self._submit(session, key, request, lambda db: self.quotes.start_reoffer_in(db, actor, source))

    def view(self, session: Session, reference: str) -> dict:
        actor = VerifiedActor(session.scope, "customer")
        if self.quotes.customer_view(actor, reference).state == CustomerState.PROCESSING:
            self._settle(reference, deadline=0)
            self._release(reference)
        return self._present(session, self.quotes.customer_view(actor, reference))

    def document(self, session: Session, reference: str) -> bytes:
        view = self.quotes.customer_view(VerifiedActor(session.scope, "customer"), reference)
        if view.state != CustomerState.PUBLISHED or view.pdf is None:
            raise QuoteNotFound("No released document for this quote")
        return view.pdf

    def accept(self, session: Session, reference: str, key: str, purchase_order: str | None) -> dict:
        actor = VerifiedActor(session.scope, "customer")
        view = self.quotes.customer_view(actor, reference)
        if view.state == CustomerState.EXPIRED_REQUOTE:
            return self._accepted("REQUOTE", reason="QUOTE_EXPIRED")
        if view.state != CustomerState.PUBLISHED or view.terms is None or view.request is None:
            return self._accepted("REVIEW_REQUIRED", reason="QUOTE_NOT_RELEASED")
        request = view.request
        shipment = QuoteRequest(product=request["product"], pickup=request["pickup"],
                                service_end=request["service_end"], units=request["units"])
        source = VerifiedSource(session.scope, Channel.PORTAL, session.email)
        result = self.bookings.receive(source, OrderRequest(
            key, shipment, reference, view.version, purchase_order or None,
        ))
        if result.reason == "ONBOARDING_REQUIRED":
            self._onboarding(session, reference)
            return self._accepted("ONBOARDING_REQUIRED", reason=result.reason)
        if result.order_reference is not None:
            with self.store.transaction() as db:
                db.execute(
                    """
                    INSERT OR IGNORE INTO portal_accept (order_reference, quote_reference, organization,
                        business_area, email, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (result.order_reference, reference, *session.scope.parameters(), session.email,
                     self.clock().isoformat()),
                )
            deadline = time.monotonic() + self.settings.quote_deadline
            while result.status == OrderStatus.PROCESSING and time.monotonic() < deadline:
                result = self.bookings.archive_step(result.order_reference)
                if result.status == OrderStatus.PROCESSING:
                    time.sleep(0.05)
            if result.status == OrderStatus.BOOKED:
                self._booking_mail(result.order_reference)
        return self._accepted(
            result.status.value, order_reference=result.order_reference, booking_number=result.booking_number,
            capacity=result.capacity.value if result.capacity else None, reason=result.reason,
        )

    # ---- background work ----------------------------------------------------------

    def work_once(self) -> None:
        for reference in self.quotes.pending_references():
            self.quotes.archive_step(reference)
        for reference in self._waiting_releases():
            self._release(reference)
        for reference in self.bookings.pending_references():
            if self.bookings.archive_step(reference).status == OrderStatus.BOOKED:
                self._booking_mail(reference)
        self.outbox.deliver()
        if time.monotonic() - self._last_purge > 3600:
            self.identity.purge(self.settings.guest_retention)
            self._last_purge = time.monotonic()

    def start(self, interval: float = 0.25) -> None:
        if self._worker is not None:
            return
        self._stop.clear()

        def loop():
            while not self._stop.wait(interval):
                try:
                    self.work_once()
                except Exception:  # noqa: BLE001 - the worker keeps running; the states say what happened
                    pass

        self._worker = Thread(target=loop, name="every-quote-worker", daemon=True)
        self._worker.start()

    def stop(self) -> None:
        self._stop.set()
        if self._worker is not None:
            self._worker.join(timeout=5)
            self._worker = None

    # ---- internals ----------------------------------------------------------------

    def _submit(self, session: Session, key: str, request: QuoteRequest, intention: Callable) -> dict:
        organization, area = session.scope.parameters()
        # One key, one intention (GB-EQ09-01): the key check, the new family and intention and the stored
        # key share one write transaction (BEGIN IMMEDIATE on the shared database). A second request with
        # the same new key waits for that transaction and then finds the key with its intention.
        with self.store.transaction() as db:
            row = db.execute(
                "SELECT * FROM portal_quote_request WHERE organization = ? AND business_area = ? AND idempotency_key = ?",
                (organization, area, key),
            ).fetchone()
            if row is None:
                created = intention(db)
                db.execute(
                    """
                    INSERT INTO portal_quote_request (organization, business_area, idempotency_key,
                        intention_id, door, email, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (organization, area, key, created.id, session.door, session.email, self.clock().isoformat()),
                )
                row = db.execute(
                    "SELECT * FROM portal_quote_request WHERE organization = ? AND business_area = ? AND idempotency_key = ?",
                    (organization, area, key),
                ).fetchone()
        actor = VerifiedActor(session.scope, "customer")
        reference = self.quotes.submit(actor, row["intention_id"], key, request)
        with self.store.transaction() as db:
            db.execute(
                "UPDATE portal_quote_request SET reference = ? WHERE organization = ? AND business_area = ? "
                "AND idempotency_key = ? AND reference IS NULL",
                (reference, organization, area, key),
            )
        self._settle(reference, deadline=self.settings.quote_deadline)
        self._release(reference)
        self.outbox.deliver()
        return self._present(session, self.quotes.customer_view(actor, reference))

    def _settle(self, reference: str, deadline: float) -> ArchiveState:
        stop = time.monotonic() + deadline
        while True:
            state = self.quotes.archive_step(reference)
            if state not in PENDING or time.monotonic() >= stop:
                return state
            if state == ArchiveState.ARCHIVE_UNKNOWN:
                time.sleep(0.1)

    def _owner(self, reference: str):
        with self.store.transaction() as db:
            return db.execute("SELECT * FROM portal_quote_request WHERE reference = ?", (reference,)).fetchone()

    def _release(self, reference: str) -> None:
        """Release an archived edition and queue its emails, once."""
        owner = self._owner(reference)
        if owner is None:
            return
        actor = VerifiedActor(self._scope(owner), "customer")
        view = self.quotes.customer_view(actor, reference)
        product = view.request and self.catalog.products.get(view.request["product"])
        now = self.clock()
        with self.store.transaction() as db:
            if view.state == CustomerState.PUBLISHED and view.terms["kind"] in {"firm", "budget"}:
                enqueue(db, Message(
                    key=f"QUOTE:{reference}", kind="QUOTE", recipient=owner["email"],
                    subject=f"Your quote {reference}" + (f" · {product.name}" if product else ""),
                    body=self._quote_body(view, product), reference=reference,
                    organization=owner["organization"], business_area=owner["business_area"],
                ), now)
            if owner["door"] == "guest" and view.state in {CustomerState.PUBLISHED, CustomerState.UNAVAILABLE}:
                guest = db.execute("SELECT * FROM portal_guest WHERE id = ?", (owner["organization"],)).fetchone()
                inserted = db.execute(
                    "INSERT OR IGNORE INTO portal_lead (reference, kind, guest_id, created_at) VALUES (?, 'QUOTE', ?, ?)",
                    (reference, owner["organization"], now.isoformat()),
                ).rowcount
                if inserted and guest is not None:
                    enqueue(db, Message(
                        key=f"LEAD:{reference}", kind="LEAD", recipient=self.settings.sales_mailbox,
                        subject=f"Guest quote {reference} · {guest['company']}",
                        body=self._lead_body(view, product, guest), reference=reference,
                    ), now)

    def _waiting_releases(self) -> list[str]:
        with self.store.transaction() as db:
            rows = db.execute(
                """
                SELECT r.reference FROM portal_quote_request AS r JOIN edition AS e ON e.reference = r.reference
                WHERE e.state = 'ARCHIVED_UNPUBLISHED'
                   OR (e.state = 'PUBLISHED' AND e.kind IN ('firm', 'budget')
                       AND NOT EXISTS (SELECT 1 FROM portal_outbox AS o WHERE o.id = 'QUOTE:' || r.reference))
                   OR (r.door = 'guest' AND e.state IN ('PUBLISHED', 'UNAVAILABLE')
                       AND NOT EXISTS (SELECT 1 FROM portal_lead AS l WHERE l.reference = r.reference))
                """
            ).fetchall()
        return [row["reference"] for row in rows]

    def _attachment(self, row) -> Attachment | None:
        if row["organization"] is None:
            return None
        owner = self._owner(row["reference"])
        if owner is None:
            return None
        view = self.quotes.customer_view(VerifiedActor(self._scope(owner), "customer"), row["reference"])
        if view.state != CustomerState.PUBLISHED or view.pdf is None:
            return None
        return Attachment(f"Quote_{row['reference']}.pdf", view.pdf)

    def _onboarding(self, session: Session, reference: str) -> None:
        now = self.clock()
        with self.store.transaction() as db:
            guest = db.execute("SELECT * FROM portal_guest WHERE id = ?", (session.scope.organization,)).fetchone()
            inserted = db.execute(
                "INSERT OR IGNORE INTO portal_lead (reference, kind, guest_id, created_at) VALUES (?, 'ONBOARDING', ?, ?)",
                (reference, session.scope.organization, now.isoformat()),
            ).rowcount
            if inserted and guest is not None:
                enqueue(db, Message(
                    key=f"ONBOARDING:{reference}", kind="ONBOARDING", recipient=self.settings.sales_mailbox,
                    subject=f"Guest wants to book {reference} · {guest['company']}",
                    body=(
                        f"{guest['name']} ({guest['company']}, {guest['email']}) wants to book quote {reference}.\n\n"
                        "Open the customer account first: credit check and sanctions screening. "
                        "The guest books after onboarding, with the customer code.\n\n" + MODEL_NOTE
                    ),
                    reference=reference,
                ), now)
        self.outbox.deliver()

    def _booking_mail(self, order_reference: str) -> None:
        with self.store.transaction() as db:
            accepted = db.execute("SELECT * FROM portal_accept WHERE order_reference = ?", (order_reference,)).fetchone()
            booking = db.execute("SELECT * FROM order_booking WHERE reference = ?", (order_reference,)).fetchone()
            if accepted is None or booking is None or booking["booking_number"] is None:
                return
            enqueue(db, Message(
                key=f"BOOKING:{order_reference}", kind="BOOKING", recipient=accepted["email"],
                subject=f"Booking {booking['booking_number']} confirmed",
                body=(
                    f"Thank you. Booking {booking['booking_number']} is confirmed for quote "
                    f"{accepted['quote_reference']}.\n\nCarrier space is confirmed in a separate step; "
                    "we will tell you when it is.\n\n" + MODEL_NOTE
                ),
                reference=accepted["quote_reference"],
            ), self.clock())

    def _present(self, session: Session, view: CustomerView) -> dict:
        email = None
        if view.state == CustomerState.PUBLISHED and view.terms["kind"] in {"firm", "budget"}:
            state = self.outbox.state(f"QUOTE:{view.reference}")
            email = {"PENDING": "queued", "SENDING": "queued", "SENT": "sent"}.get(state, "review")
        terms = dict(view.terms) if view.terms else None
        alternative = None
        if view.coverage and view.coverage.alternative_product:
            alternative = {"product": view.coverage.alternative_product, "scope": view.coverage.alternative_scope}
        return {
            "reference": view.reference,
            "version": view.version,
            "state": view.state.value,
            "door": session.door,
            "request": view.request,
            "terms": terms,
            "summary": view.coverage.summary if view.coverage else None,
            "alternative": alternative,
            "document_url": f"/api/v1/quotes/{view.reference}/document" if view.state == CustomerState.PUBLISHED else None,
            "email": email,
            "can_accept": bool(terms and terms["kind"] == "firm"),
        }

    @staticmethod
    def _accepted(status: str, **fields) -> dict:
        messages = {
            "BOOKED": "Booking confirmed. Carrier space is confirmed in a separate step.",
            "PROCESSING": "Your booking is being confirmed. You will receive an email.",
            "ONBOARDING_REQUIRED": (
                "To book, Kinward Freight first opens a customer account for you. Our sales team has your request "
                "and will contact you. Your quote stays valid until the date shown."
            ),
            "REQUOTE": "This price can no longer be booked. Request a new quote.",
            "REVIEW_REQUIRED": "We could not complete the booking online. A colleague will check it.",
        }
        return {"status": status, "order_reference": None, "booking_number": None, "capacity": None,
                "reason": None, **fields, "message": messages[status]}

    @staticmethod
    def _scope(row) -> Scope:
        return Scope(row["organization"], row["business_area"])

    def _quote_body(self, view: CustomerView, product) -> str:
        terms, request = view.terms, view.request
        lines = [
            "Thank you for your request. Your quote is attached as a PDF; it is the archived version.",
            "",
            f"Reference: {view.reference}, edition {view.version}",
        ]
        if product:
            lines.append(f"Scope: {product.name}, {product.scope}")
        lines.append(f"Pickup: {request['pickup']} · Units: {request['units']}")
        if terms["kind"] == "firm":
            lines += [f"Price: {money(terms['currency'], terms['amount'])}", f"Valid for acceptance until: {terms['accept_by']}"]
        else:
            lines += [
                f"Budget range: {money(terms['currency'], terms['low'])} to {money(terms['currency'], terms['high'])}",
                "A budget range is not a bookable price. Kinward Freight confirms a firm price after review.",
            ]
        lines += ["", MODEL_NOTE]
        return "\n".join(lines)

    def _lead_body(self, view: CustomerView, product, guest) -> str:
        lines = [
            f"Guest: {guest['name']}, {guest['company']}, {guest['email']}",
            f"Quote: {view.reference} · Result: {view.state.value}",
        ]
        if product:
            lines.append(f"Scope: {product.name}, {product.scope}")
        if view.terms:
            lines.append(f"Kind: {view.terms['kind']} · Amount: {money(view.terms['currency'], view.terms['amount'])}")
        if view.coverage:
            lines.append(f"Reason: {view.coverage.summary}")
        lines += ["", "Standard tariff only. The guest books after onboarding.", MODEL_NOTE]
        return "\n".join(lines)
