"""Records and states of Every Order Has a Home.

The names describe business records, not CargoWise objects. The CargoWise administrator maps
each record to a supported object, field and operation at A0 (05_Working_Files/CargoWise_Mapping.csv).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from enum import StrEnum

UTC = timezone.utc


def require_utc(value: datetime, name: str) -> datetime:
    """Reject naive and non-UTC times. Every stored time is UTC; display converts to the branch zone."""
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError(f"{name} must be an aware UTC datetime, got {value!r}")
    return value


class Channel(StrEnum):
    PORTAL = "portal"
    EDI = "edi"
    EMAIL = "email"


class Role(StrEnum):
    SHIPPING = "shipping"
    BILLING = "billing"


class OrderStatus(StrEnum):
    RECEIVED = "received"
    IN_CLARIFICATION = "in_clarification"
    ACCEPTED = "accepted"


class BookingStatus(StrEnum):
    NONE = "none"
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    CHANGE_PENDING = "change_pending"


class Milestone(StrEnum):
    LOADED = "loaded"
    DEPARTED = "departed"
    ARRIVED = "arrived"
    DISCHARGED = "discharged"
    GATED_OUT = "gated_out"
    DELIVERED = "delivered"


MILESTONE_ORDER: tuple[Milestone, ...] = (
    Milestone.LOADED,
    Milestone.DEPARTED,
    Milestone.ARRIVED,
    Milestone.DISCHARGED,
    Milestone.GATED_OUT,
    Milestone.DELIVERED,
)
EQUIPMENT_MILESTONES: tuple[Milestone, ...] = (Milestone.LOADED, Milestone.DISCHARGED, Milestone.GATED_OUT)
VESSEL_MILESTONES: tuple[Milestone, ...] = (Milestone.DEPARTED, Milestone.ARRIVED)
ARRIVAL_SIDE: tuple[Milestone, ...] = (Milestone.ARRIVED, Milestone.DISCHARGED, Milestone.GATED_OUT, Milestone.DELIVERED)


class Classifier(StrEnum):
    ACTUAL = "ACT"
    ESTIMATED = "EST"
    PLANNED = "PLN"
    REQUESTED = "REQ"


class EvidenceKind(StrEnum):
    BOOKING_CONFIRMED = "booking_confirmed"
    DEPARTURE = "departure"
    ARRIVAL = "arrival"
    LOADED = "loaded"
    DISCHARGED = "discharged"
    GATED_OUT = "gated_out"


class DocKind(StrEnum):
    QUOTE = "quote"
    POD = "pod"
    INVOICE = "invoice"


class DocState(StrEnum):
    DRAFT = "draft"
    RELEASED = "released"


class WorkKind(StrEnum):
    INTAKE = "intake"
    MASTER_DATA = "master_data"
    AMENDMENT = "amendment"
    MISSING_MILESTONE = "missing_milestone"
    EVIDENCE_REVIEW = "evidence_review"
    FEED_INCIDENT = "feed_incident"
    INVOICE = "invoice"
    PUBLICATION_HOLD = "publication_hold"


class AmendmentStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    DECLINED = "declined"


@dataclass(frozen=True)
class OrderLine:
    line_no: int
    containers: int
    equipment: str
    ready_date: date
    pickup: str


@dataclass(frozen=True)
class Facts:
    """The material facts of an order. Two receipts with equal facts are the same business order."""

    quote_id: str | None
    quote_edition: int | None
    origin: str
    destination: str
    delivery_to: str
    lines: tuple[OrderLine, ...]

    @property
    def containers(self) -> int:
        return sum(line.containers for line in self.lines)

    def line(self, line_no: int) -> OrderLine | None:
        for item in self.lines:
            if item.line_no == line_no:
                return item
        return None

    def changed_lines(self, other: Facts) -> tuple[int, ...]:
        """Lines whose material facts differ. A header change affects every line."""
        header_changed = (self.quote_id, self.quote_edition, self.origin, self.destination, self.delivery_to) != (
            other.quote_id,
            other.quote_edition,
            other.origin,
            other.destination,
            other.delivery_to,
        )
        numbers = sorted({line.line_no for line in self.lines} | {line.line_no for line in other.lines})
        if header_changed:
            return tuple(numbers)
        return tuple(n for n in numbers if self.line(n) != other.line(n))


@dataclass(frozen=True)
class OrderKey:
    """Business identity: verified organization, an agreed namespace and the customer order ID."""

    org_id: str
    namespace: str
    customer_order_id: str


@dataclass(frozen=True)
class Receipt:
    channel: Channel
    transport_key: str
    received_at: datetime
    sender: str
    customer_order_id: str | None
    facts: Facts | None
    note: str = ""


@dataclass
class ReceiptRecord:
    receipt: Receipt
    disposition: str


@dataclass
class Amendment:
    amendment_id: str
    proposed: Facts
    proposed_at: datetime
    channel: Channel
    status: AmendmentStatus
    needs_verification: bool
    work_item: str | None = None
    decided_at: datetime | None = None
    decided_by: str | None = None
    reason: str = ""


@dataclass(frozen=True)
class Estimate:
    event_id: str
    publisher: str
    eta: datetime
    created_time: datetime
    received_at: datetime
    location: str


@dataclass(frozen=True)
class MilestoneFact:
    milestone: Milestone
    at: datetime
    location: str | None
    source: str
    received_at: datetime


@dataclass
class Shipment:
    ref: str
    line_no: int
    containers: int
    load_port: str
    discharge_port: str
    booking: BookingStatus = BookingStatus.NONE
    carrier: str | None = None
    carrier_booking_ref: str | None = None
    planned_departure: datetime | None = None
    confirmation_event: str | None = None
    confirmed_at: datetime | None = None
    change_accepted_at: datetime | None = None
    cancelled_at: datetime | None = None
    milestones: dict[Milestone, MilestoneFact] = field(default_factory=dict)
    equipment: dict[str, dict[Milestone, MilestoneFact]] = field(default_factory=dict)
    estimates: list[Estimate] = field(default_factory=list)
    next_update_by: datetime | None = None

    @property
    def active(self) -> bool:
        """False once an accepted change removed the line this leg carries."""
        return self.cancelled_at is None

    def equipment_count(self, milestone: Milestone) -> int:
        """Containers of this shipment with an actual equipment event for the milestone."""
        return sum(1 for events in self.equipment.values() if milestone in events)

    def has_evidence(self, milestones: tuple[Milestone, ...]) -> bool:
        """True when any of these milestones was reported, for the shipment or for any one container."""
        wanted = set(milestones)
        return bool(wanted & set(self.milestones)) or any(wanted & set(events) for events in self.equipment.values())

    def _sailing_covers_all(self) -> bool:
        """A vessel departure or arrival speaks for the shipment only when every container was loaded before it."""
        loads = [events[Milestone.LOADED].at for events in self.equipment.values() if Milestone.LOADED in events]
        if len(loads) < self.containers:
            return False
        first_call = min(self.milestones[m].at for m in VESSEL_MILESTONES if m in self.milestones)
        return max(loads) <= first_call

    def counts(self, milestone: Milestone) -> bool:
        """A recorded milestone counts for the shipment; a vessel event counts only for a fully loaded shipment."""
        if milestone not in self.milestones:
            return False
        if milestone in VESSEL_MILESTONES:
            return self._sailing_covers_all()
        return True

    def latest_milestone(self) -> Milestone | None:
        reached = [m for m in MILESTONE_ORDER if self.counts(m)]
        return reached[-1] if reached else None

    def has_reached(self, milestone: Milestone) -> bool:
        """True when the milestone or any later one counts for the shipment."""
        index = MILESTONE_ORDER.index(milestone)
        return any(self.counts(m) for m in MILESTONE_ORDER[index:])

    def current_estimates(self) -> list[Estimate]:
        """The newest estimates for the current discharge port: one date, or several that disagree."""
        pool = [e for e in self.estimates if e.location == self.discharge_port]
        if not pool:
            return []
        newest = max(e.created_time for e in pool)
        return [e for e in pool if e.created_time == newest]

    @property
    def eta(self) -> Estimate | None:
        """The estimate the customer sees, or None while none exists or two equally new ones disagree."""
        current = self.current_estimates()
        return current[0] if len({e.eta for e in current}) == 1 else None

    @property
    def eta_in_review(self) -> bool:
        return len({e.eta for e in self.current_estimates()}) > 1

    @property
    def delivered(self) -> bool:
        return Milestone.DELIVERED in self.milestones


@dataclass
class Document:
    doc_id: str
    kind: DocKind
    version: int
    state: DocState
    shipment_ref: str | None = None
    created_at: datetime | None = None
    released_at: datetime | None = None
    released_by: str | None = None


@dataclass
class Order:
    order_ref: str
    key: OrderKey
    received_at: datetime
    status: OrderStatus
    facts: list[Facts]
    receipts: list[ReceiptRecord]
    provisional_owner: str
    clarification: str | None = None
    visible_from: datetime | None = None
    accepted_at: datetime | None = None
    accepted_by: str | None = None
    quote: tuple[str, int] | None = None
    owner: str | None = None
    deputy: str | None = None
    shipments: dict[str, Shipment] = field(default_factory=dict)
    amendments: list[Amendment] = field(default_factory=list)
    documents: dict[str, Document] = field(default_factory=dict)

    @property
    def org_id(self) -> str:
        return self.key.org_id

    @property
    def effective(self) -> Facts:
        return self.facts[-1]

    def pending_amendment(self) -> Amendment | None:
        for amendment in self.amendments:
            if amendment.status is AmendmentStatus.PROPOSED:
                return amendment
        return None


@dataclass(frozen=True)
class Evidence:
    """One normalized carrier fact, with the publisher's identity and times kept separately."""

    publisher: str
    event_id: str
    kind: EvidenceKind
    classifier: Classifier
    event_time: datetime
    created_time: datetime | None
    received_at: datetime
    carrier_booking_ref: str | None
    location: str | None = None
    equipment_refs: tuple[str, ...] = ()
    source_format: str = "DCSA-TNT-2.2.0"


@dataclass
class WorkItem:
    item_id: str
    kind: WorkKind
    owner_role: str
    owner: str
    backup: str
    opened_at: datetime
    due_at: datetime
    refs: tuple[str, ...]
    reason: str
    next_action: str
    status: str = "open"
    closed_at: datetime | None = None
    closure: str | None = None
    updates: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Notice:
    principal_id: str
    order_ref: str
    subject: str
    kinds: tuple[str, ...]
    at: datetime


@dataclass(frozen=True)
class Principal:
    principal_id: str
    org_id: str
    roles: frozenset[Role]
    notices: frozenset[str]


@dataclass(frozen=True)
class QuoteEdition:
    quote_id: str
    edition: int
    org_id: str
    state: str
    valid_until: date


@dataclass
class FeedScope:
    """Liveness of one carrier connection, tracked apart from any shipment."""

    scope_id: str
    carrier: str
    failure_window: timedelta
    last_success_at: datetime | None = None
    first_failure_at: datetime | None = None
    consecutive_failures: int = 0
    incident_id: str | None = None
    checkpoint: datetime | None = None
    failures: list[tuple[datetime, str]] = field(default_factory=list)
