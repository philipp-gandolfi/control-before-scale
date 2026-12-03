"""Offline reference sketch for Every Handoff Has a Home.

PROPOSAL, not a CargoWise mapping. Invented MODEL data only.
CargoWise remains the proposed system of record. This module does not
call a network, write to CargoWise, or decide a live entitlement.

States kept apart:
technical receipt, customer-visible receipt, order acceptance,
per-leg booking, handoff evidence, customs/line/terminal release,
verified delivery.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

UTC = timezone.utc

# Per-leg sequences. A later event is not proof of a missing earlier one.
# Gate-out and terminal arrival are never delivery.
LEG_SEQUENCE: dict[str, tuple[str, ...]] = {
    "truck": ("pickup_completed", "terminal_arrived"),
    "barge": ("loaded", "departed", "arrived"),
    "ocean": ("loaded", "departed", "arrived", "discharged", "gated_out"),
    "dray": ("collected", "delivered"),
}

# PROPOSAL: Houston dray collection waits on three separate releases.
DRAY_RELEASES: tuple[str, ...] = ("customs", "line", "terminal")
FEED_FAILS_BEFORE_INCIDENT = 3


def require_utc(value: datetime, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError(f"{name} must be an aware UTC datetime")
    return value


@dataclass(frozen=True)
class OrderKey:
    org_id: str
    namespace: str
    customer_order_id: str

    def as_tuple(self) -> tuple[str, str, str]:
        return (self.org_id, self.namespace, self.customer_order_id)


@dataclass(frozen=True)
class Facts:
    quote_id: str
    quote_edition: int
    equipment: str
    equipment_id: str
    pickup_place: str
    delivery_place: str
    consignee: str


@dataclass(frozen=True)
class TechnicalReceipt:
    receipt_id: str
    channel: str
    message_id: str
    received_at: datetime
    sender: str
    disposition: str


@dataclass(frozen=True)
class CustomerReceipt:
    receipt_id: str
    published_at: datetime
    readback_ref: str


@dataclass(frozen=True)
class Acceptance:
    accepted_at: datetime
    accepted_by: str
    quote_id: str
    quote_edition: int


@dataclass(frozen=True)
class Booking:
    leg_id: str
    partner_id: str
    booking_ref: str
    confirmed_at: datetime
    path: str


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    source: str
    source_message_id: str
    leg_id: str
    equipment_id: str
    kind: str
    place: str
    classifier: str
    occurred_at: datetime
    path: str
    authorizer: str = ""
    pod_id: str = ""


@dataclass(frozen=True)
class Release:
    kind: str
    released_at: datetime
    reference: str
    source: str


@dataclass(frozen=True)
class Amendment:
    amendment_id: str
    proposed: Facts
    proposed_at: datetime
    status: str


@dataclass
class WorkItem:
    work_id: str
    kind: str
    order_key: OrderKey | None
    detail: str
    opened_at: datetime


@dataclass(frozen=True)
class Publication:
    publication_id: str
    order_key: OrderKey
    kind: str
    evidence_id: str
    at: datetime


@dataclass
class Order:
    key: OrderKey
    facts: Facts
    technical_receipts: list[TechnicalReceipt] = field(default_factory=list)
    customer_receipt: CustomerReceipt | None = None
    acceptance: Acceptance | None = None
    amendments: list[Amendment] = field(default_factory=list)
    bookings: dict[str, Booking] = field(default_factory=dict)
    verified: list[Evidence] = field(default_factory=list)
    held: list[Evidence] = field(default_factory=list)
    releases: dict[str, Release] = field(default_factory=dict)
    delivery: Evidence | None = None
    invoice_released: bool = False
    invoice_ref: str = ""


@dataclass(frozen=True)
class SubmitResult:
    key: OrderKey
    disposition: str
    technical_receipt_id: str
    customer_visible: bool


def _business_event_key(ev: Evidence) -> tuple[str, str, str, str, datetime]:
    return (ev.leg_id, ev.equipment_id, ev.kind, ev.place, ev.occurred_at)


class HandoffHome:
    """In-memory rules. One source of truth per status, keyed apart."""

    def __init__(self) -> None:
        self.orders: dict[tuple[str, str, str], Order] = {}
        self._transport: dict[tuple[str, str], tuple[str, str, str]] = {}
        self._source_messages: dict[tuple[str, str], str] = {}
        self.publications: list[Publication] = []
        self._published: set[tuple[tuple[str, str, str], str, str]] = set()
        self.work: list[WorkItem] = []
        self._feeds: dict[str, dict[str, object]] = {}
        self._seq = 0

    def _nid(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}-{self._seq:04d}"

    def _order(self, key: OrderKey) -> Order:
        try:
            return self.orders[key.as_tuple()]
        except KeyError as exc:
            raise KeyError(f"unknown order {key.customer_order_id}") from exc

    def submit(
        self,
        *,
        org_id: str,
        namespace: str,
        customer_order_id: str,
        channel: str,
        message_id: str,
        facts: Facts,
        received_at: datetime,
        sender: str,
    ) -> SubmitResult:
        received_at = require_utc(received_at, "received_at")
        key = OrderKey(org_id, namespace, customer_order_id.strip().upper())
        transport = (channel, message_id)
        if transport in self._transport:
            existing = self.orders[self._transport[transport]]
            prior = next(
                item
                for item in existing.technical_receipts
                if (item.channel, item.message_id) == transport
            )
            return SubmitResult(existing.key, "duplicate", prior.receipt_id, existing.customer_receipt is not None)

        if key.as_tuple() in self.orders:
            order = self.orders[key.as_tuple()]
            if order.facts == facts:
                disposition = "copy"
            else:
                disposition = "amendment"
                order.amendments.append(
                    Amendment(self._nid("AMD"), facts, received_at, "proposed")
                )
                self._work("AMENDMENT", key, "facts differ under the same reference", received_at)
        else:
            disposition = "created"
            order = Order(key=key, facts=facts)
            self.orders[key.as_tuple()] = order

        receipt = TechnicalReceipt(
            self._nid("TR"), channel, message_id, received_at, sender, disposition
        )
        order.technical_receipts.append(receipt)
        self._transport[transport] = key.as_tuple()
        return SubmitResult(key, disposition, receipt.receipt_id, order.customer_receipt is not None)

    def readback(self, key: OrderKey, *, at: datetime, matched: bool, readback_ref: str) -> CustomerReceipt | None:
        """Customer-visible receipt exists only after a readback for that organization."""
        at = require_utc(at, "at")
        order = self._order(key)
        if order.customer_receipt is not None:
            return order.customer_receipt
        if not matched:
            self._work("READBACK_FAILED", key, readback_ref, at)
            return None
        order.customer_receipt = CustomerReceipt(self._nid("CR"), at, readback_ref)
        self._publish(key, "customer_receipt", order.customer_receipt.receipt_id, at)
        return order.customer_receipt

    def accept(
        self,
        key: OrderKey,
        *,
        at: datetime,
        by: str,
        quote_id: str,
        quote_edition: int,
    ) -> Acceptance:
        at = require_utc(at, "at")
        order = self._order(key)
        if order.acceptance is not None:
            return order.acceptance
        if (quote_id, quote_edition) != (order.facts.quote_id, order.facts.quote_edition):
            raise ValueError("acceptance must name the quote edition on the order")
        order.acceptance = Acceptance(at, by, quote_id, quote_edition)
        self._publish(key, "order_accepted", self._nid("ACC"), at)
        return order.acceptance

    def book(self, key: OrderKey, booking: Booking) -> Booking:
        require_utc(booking.confirmed_at, "confirmed_at")
        if booking.leg_id not in LEG_SEQUENCE:
            raise ValueError(f"unknown leg {booking.leg_id}")
        order = self._order(key)
        order.bookings.setdefault(booking.leg_id, booking)
        self._publish(key, f"booking:{booking.leg_id}", booking.booking_ref, booking.confirmed_at)
        return order.bookings[booking.leg_id]

    def ingest(self, key: OrderKey, evidence: Evidence) -> str:
        """Return 'duplicate', 'verified', 'held', or 'rejected'."""
        require_utc(evidence.occurred_at, "occurred_at")
        if evidence.leg_id not in LEG_SEQUENCE:
            raise ValueError(f"unknown leg {evidence.leg_id}")
        if evidence.kind not in LEG_SEQUENCE[evidence.leg_id]:
            raise ValueError(f"{evidence.kind} is not a {evidence.leg_id} event")
        if evidence.classifier != "ACT":
            self._work("NOT_ACTUAL", key, evidence.evidence_id, evidence.occurred_at)
            return "rejected"

        source_key = (evidence.source, evidence.source_message_id)
        if source_key in self._source_messages:
            return "duplicate"

        order = self._order(key)
        if evidence.equipment_id != order.facts.equipment_id:
            self._work("UNBOUND", key, evidence.evidence_id, evidence.occurred_at)
            return "rejected"

        self._source_messages[source_key] = evidence.evidence_id
        if self._conflicts(order, evidence):
            order.held.append(evidence)
            self._work("CONFLICT", key, evidence.evidence_id, evidence.occurred_at)
            return "held"

        if evidence.kind == "delivered":
            return self._deliver(order, key, evidence)
        if evidence.kind == "collected" and not self._releases_ready(order):
            order.held.append(evidence)
            missing = [name for name in DRAY_RELEASES if name not in order.releases]
            self._work("RELEASE_MISSING", key, ",".join(missing), evidence.occurred_at)
            return "held"
        if not self._predecessors_verified(order, evidence):
            order.held.append(evidence)
            self._work("OUT_OF_ORDER", key, evidence.evidence_id, evidence.occurred_at)
            return "held"

        order.verified.append(evidence)
        self._publish(key, f"milestone:{evidence.leg_id}:{evidence.kind}", evidence.evidence_id, evidence.occurred_at)
        return "verified"

    def record_release(self, key: OrderKey, release: Release) -> Release:
        if release.kind not in DRAY_RELEASES:
            raise ValueError(f"unknown release {release.kind}")
        require_utc(release.released_at, "released_at")
        order = self._order(key)
        order.releases.setdefault(release.kind, release)
        return order.releases[release.kind]

    def note_feed(self, feed_id: str, affected: tuple[OrderKey, ...], result: str, at: datetime) -> str | None:
        """'empty' leaves milestones in place. Repeated 'fail' opens one incident for the feed."""
        at = require_utc(at, "at")
        if result not in {"ok", "empty", "fail"}:
            raise ValueError(result)
        state = self._feeds.setdefault(feed_id, {"streak": 0, "incident": None})
        if result == "fail":
            state["streak"] = int(state["streak"]) + 1
            if int(state["streak"]) >= FEED_FAILS_BEFORE_INCIDENT and state["incident"] is None:
                incident = self._nid("INC")
                state["incident"] = incident
                detail = feed_id + ":" + ",".join(item.customer_order_id for item in affected)
                self._work("FEED_INCIDENT", affected[0] if affected else None, detail, at)
                return incident
            return state["incident"] if isinstance(state["incident"], str) else None
        state["streak"] = 0
        return None

    def release_invoice(self, key: OrderKey, invoice_ref: str) -> None:
        order = self._order(key)
        order.invoice_released = True
        order.invoice_ref = invoice_ref

    def view(self, requester_org: str, key: OrderKey, role: str) -> dict[str, object] | None:
        order = self.orders.get(key.as_tuple())
        if order is None or requester_org != key.org_id:
            return None
        body: dict[str, object] = {
            "reference": key.customer_order_id,
            "org_id": key.org_id,
            "customer_receipt": None
            if order.customer_receipt is None
            else {
                "receipt_id": order.customer_receipt.receipt_id,
                "published_at": order.customer_receipt.published_at.isoformat(),
            },
            "accepted": order.acceptance is not None,
            "amendment_in_review": any(item.status == "proposed" for item in order.amendments),
            "verified": [
                {"leg": item.leg_id, "kind": item.kind, "place": item.place, "evidence_id": item.evidence_id}
                for item in order.verified
            ],
            "delivered": order.delivery.evidence_id if order.delivery else None,
            "releases": sorted(order.releases),
        }
        if role == "billing" and order.invoice_released:
            body["invoice_ref"] = order.invoice_ref
        else:
            body["invoice_ref"] = None
        return body

    def _conflicts(self, order: Order, evidence: Evidence) -> bool:
        """A second actual for a milestone already verified is a conflict. Held rows do not block a later valid one."""
        for prior in order.verified:
            same = (prior.leg_id, prior.equipment_id, prior.kind, prior.classifier) == (
                evidence.leg_id,
                evidence.equipment_id,
                evidence.kind,
                evidence.classifier,
            )
            if same and _business_event_key(prior) != _business_event_key(evidence):
                return True
        return False

    def _predecessors_verified(self, order: Order, evidence: Evidence) -> bool:
        sequence = LEG_SEQUENCE[evidence.leg_id]
        needed = sequence[: sequence.index(evidence.kind)]
        have = {
            item.kind
            for item in order.verified
            if item.leg_id == evidence.leg_id and item.equipment_id == evidence.equipment_id
        }
        return all(kind in have for kind in needed)

    def _releases_ready(self, order: Order) -> bool:
        return all(kind in order.releases for kind in DRAY_RELEASES)

    def _deliver(self, order: Order, key: OrderKey, evidence: Evidence) -> str:
        if evidence.authorizer != "last_mile" or not evidence.pod_id:
            order.held.append(evidence)
            self._work("DELIVERY_UNVERIFIED", key, evidence.evidence_id, evidence.occurred_at)
            return "held"
        if not self._predecessors_verified(order, evidence):
            order.held.append(evidence)
            self._work("OUT_OF_ORDER", key, evidence.evidence_id, evidence.occurred_at)
            return "held"
        order.verified.append(evidence)
        order.delivery = evidence
        self._publish(key, "delivery", evidence.evidence_id, evidence.occurred_at)
        return "verified"

    def _publish(self, key: OrderKey, kind: str, evidence_id: str, at: datetime) -> None:
        token = (key.as_tuple(), kind, evidence_id)
        if token in self._published:
            return
        self._published.add(token)
        self.publications.append(Publication(self._nid("PUB"), key, kind, evidence_id, at))

    def _work(self, kind: str, key: OrderKey | None, detail: str, at: datetime) -> None:
        self.work.append(WorkItem(self._nid("WRK"), kind, key, detail, at))


def evidence_from_native(raw: dict[str, str]) -> Evidence:
    """Normalize a fictional native payload. Field names are MODEL, not CargoWise."""
    return _evidence_from_map(raw, path="native")


def evidence_from_portal(raw: dict[str, str]) -> Evidence:
    """Normalize a fictional portal capture. Same contract as the native path."""
    renamed = {
        "evidence_id": raw["capture_id"],
        "source": raw["partner"],
        "source_message_id": raw["portal_entry"],
        "leg_id": raw["leg"],
        "equipment_id": raw["unit"],
        "kind": raw["event"],
        "place": raw["where"],
        "classifier": raw["class"],
        "occurred_at": raw["when"],
        "authorizer": raw.get("authorizer", ""),
        "pod_id": raw.get("pod_id", ""),
    }
    return _evidence_from_map(renamed, path="portal")


def _evidence_from_map(raw: dict[str, str], path: str) -> Evidence:
    return Evidence(
        evidence_id=raw["evidence_id"],
        source=raw["source"],
        source_message_id=raw["source_message_id"],
        leg_id=raw["leg_id"],
        equipment_id=raw["equipment_id"],
        kind=raw["kind"],
        place=raw["place"],
        classifier=raw["classifier"],
        occurred_at=datetime.fromisoformat(raw["occurred_at"]),
        path=path,
        authorizer=raw.get("authorizer", ""),
        pod_id=raw.get("pod_id", ""),
    )
