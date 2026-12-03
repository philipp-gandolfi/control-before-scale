"""OrderHome: the order rules of Every Order Has a Home, in memory.

Every public method takes the time explicitly. Nothing here reads a clock, a network or a file.
CargoWise remains the proposed authority for the operational record; this module states the
rules any implementation on the selected path must keep, so they can be tested before A0.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import view as views
from .keys import normalize_facts, normalize_order_id
from .model import (
    ARRIVAL_SIDE,
    EQUIPMENT_MILESTONES,
    MILESTONE_ORDER,
    Amendment,
    AmendmentStatus,
    BookingStatus,
    Channel,
    Classifier,
    DocKind,
    DocState,
    Document,
    Estimate,
    Evidence,
    EvidenceKind,
    Facts,
    FeedScope,
    Milestone,
    MilestoneFact,
    Notice,
    Order,
    OrderKey,
    OrderStatus,
    Principal,
    Receipt,
    ReceiptRecord,
    Shipment,
    WorkItem,
    WorkKind,
    require_utc,
)
from .quotes import QuoteBook
from .text import iso_utc, to_local


class WriteUncertain(Exception):
    """The store may have committed the write, for example a timeout after commit."""


def request_id(transport: tuple[str, str], key: OrderKey) -> tuple[str, str]:
    """The identity of one write: the message and the business key it carries. A resend reuses it."""
    return (f"{transport[0]}:{transport[1]}", f"{key.org_id}:{key.namespace}:{key.customer_order_id}")


class PagingInterrupted(Exception):
    """Processing stopped between pages; the saved checkpoint did not move."""


@dataclass(frozen=True)
class Assignee:
    role: str
    owner: str
    backup: str


@dataclass(frozen=True)
class Routing:
    intake: Assignee
    data_steward: Assignee
    integration: Assignee
    finance: Assignee
    pilot: Assignee
    due: dict[WorkKind, timedelta]


@dataclass(frozen=True)
class Directory:
    principals: dict[str, Principal]
    edi_partners: dict[str, str]
    email_senders: dict[str, str]

    def org_for(self, receipt: Receipt) -> str | None:
        if receipt.channel is Channel.EDI:
            return self.edi_partners.get(receipt.sender)
        if receipt.channel is Channel.EMAIL:
            return self.email_senders.get(receipt.sender.strip().lower())
        principal = self.principals.get(receipt.sender)
        return principal.org_id if principal else None


@dataclass(frozen=True)
class HomeConfig:
    branch_zone: str = "America/Chicago"
    zone_label: str = "CT"
    desk_name: str = "Houston ocean import desk"
    order_prefix: str = "EO-MODEL-"
    first_order_number: int = 241
    load_grace: timedelta = timedelta(hours=12)
    arrival_grace: timedelta = timedelta(hours=12)
    approved_locations: frozenset[str] = frozenset({"DEHAM", "USHOU"})
    location_aliases: dict[str, str] = field(default_factory=dict)
    place_names: dict[str, str] = field(default_factory=lambda: {"DEHAM": "Hamburg", "USHOU": "Houston"})
    delivery_sources: frozenset[str] = frozenset({"destination_operations"})


@dataclass(frozen=True)
class IntakeOutcome:
    disposition: str
    order_ref: str | None = None
    work_item: str | None = None
    amendment_id: str | None = None


@dataclass(frozen=True)
class PollOutcome:
    ok: bool
    applied: int
    incident: str | None
    restored: str | None = None


@dataclass(frozen=True)
class ReconciliationReport:
    at: datetime
    scope_id: str
    retrieval: str
    applied: int
    open_legs: int
    opened: tuple[str, ...]
    republished: int


class OrderStore:
    """Stands in for the system of record. It can commit a write and then report a timeout."""

    def __init__(self) -> None:
        self._by_ref: dict[str, Order] = {}
        self._by_key: dict[OrderKey, str] = {}
        self._requests: dict[tuple[str, str], str] = {}
        self.fail_after_commit = 0
        self.fail_before_commit = 0
        self.writes = 0

    def insert(self, order: Order, request_id: tuple[str, str]) -> None:
        if request_id in self._requests:
            return
        if self.fail_before_commit:
            self.fail_before_commit -= 1
            raise WriteUncertain(order.order_ref)
        if order.key in self._by_key:
            raise ValueError(f"business key {order.key} already has {self._by_key[order.key]}")
        self._by_ref[order.order_ref] = order
        self._by_key[order.key] = order.order_ref
        self._requests[request_id] = order.order_ref
        self.writes += 1
        if self.fail_after_commit:
            self.fail_after_commit -= 1
            raise WriteUncertain(order.order_ref)

    def find_by_key(self, key: OrderKey) -> Order | None:
        ref = self._by_key.get(key)
        return self._by_ref[ref] if ref else None

    def get(self, order_ref: str) -> Order:
        return self._by_ref[order_ref]

    def maybe(self, order_ref: str) -> Order | None:
        return self._by_ref.get(order_ref)

    def all(self) -> list[Order]:
        return [self._by_ref[ref] for ref in sorted(self._by_ref)]


class OrderHome:
    def __init__(self, config: HomeConfig, directory: Directory, quotes: QuoteBook, routing: Routing) -> None:
        self.config = config
        self.directory = directory
        self.quotes = quotes
        self.routing = routing
        self.store = OrderStore()
        self.feeds: dict[str, FeedScope] = {}
        self.notices: list[Notice] = []
        self.reports: list[ReconciliationReport] = []
        self.audit: list[tuple[datetime, str, str, str]] = []
        self.evidence_log: list[tuple[Evidence, str | None, str | None, str]] = []
        self.write_recoveries = 0
        self._number = config.first_order_number
        self._transport: dict[tuple[str, str], tuple[str, Facts]] = {}
        self._bindings: dict[tuple[str, str], tuple[str, str]] = {}
        self._evidence_seen: set[tuple[str, str]] = set()
        self._items: dict[str, WorkItem] = {}
        self._open_by_key: dict[str, str] = {}
        self._item_seq = 0
        self._published: dict[str, views.Snapshot] = {}
        self._paused: dict[str, str] = {}

    # ------------------------------------------------------------------ work items

    @property
    def items(self) -> list[WorkItem]:
        return list(self._items.values())

    def item(self, item_id: str) -> WorkItem:
        return self._items[item_id]

    def open_items(self, kind: WorkKind | None = None) -> list[WorkItem]:
        return [i for i in self._items.values() if i.status == "open" and (kind is None or i.kind is kind)]

    def _open(
        self,
        kind: WorkKind,
        assignee: Assignee,
        refs: Sequence[str],
        reason: str,
        next_action: str,
        at: datetime,
        dedup: str,
    ) -> tuple[WorkItem, bool]:
        existing = self._open_by_key.get(dedup)
        if existing is not None:
            return self._items[existing], False
        self._item_seq += 1
        item = WorkItem(
            item_id=f"WI-MODEL-{self._item_seq:04d}",
            kind=kind,
            owner_role=assignee.role,
            owner=assignee.owner,
            backup=assignee.backup,
            opened_at=at,
            due_at=at + self.routing.due[kind],
            refs=tuple(refs),
            reason=reason,
            next_action=next_action,
        )
        self._items[item.item_id] = item
        self._open_by_key[dedup] = item.item_id
        return item, True

    def _close(self, item_id: str, at: datetime, closure: str) -> None:
        item = self._items[item_id]
        if item.status != "open":
            return
        item.status = "closed"
        item.closed_at = at
        item.closure = closure
        for key, value in list(self._open_by_key.items()):
            if value == item_id:
                del self._open_by_key[key]

    def _close_key(self, dedup: str, at: datetime, closure: str) -> str | None:
        item_id = self._open_by_key.get(dedup)
        if item_id is not None:
            self._close(item_id, at, closure)
        return item_id

    def _owner_of(self, order: Order) -> Assignee:
        if order.owner and order.deputy:
            return Assignee("shipment owner", order.owner, order.deputy)
        return self.routing.intake

    def _audit(self, at: datetime, actor: str, action: str, ref: str) -> None:
        self.audit.append((at, actor, action, ref))

    def last_action(self, order_ref: str) -> tuple[datetime, str, str] | None:
        for at, actor, action, ref in reversed(self.audit):
            if ref == order_ref:
                return at, actor, action
        return None

    # ------------------------------------------------------------------ intake

    def _local_date(self, value: datetime) -> date:
        return to_local(value, self.config.branch_zone).date()

    def _allocate_ref(self) -> str:
        ref = f"{self.config.order_prefix}{self._number:04d}"
        self._number += 1
        return ref

    def receive(self, receipt: Receipt) -> IntakeOutcome:
        """Accept each order once: one business record per verified organization and order ID.

        A message key recognizes a resend only when it carries the same business key and the same
        facts as before. A reused key with another order is another message, and an input that
        could not be resolved is processed again when it is replayed after the fix.
        """
        require_utc(receipt.received_at, "received_at")
        transport = (receipt.channel.value, receipt.transport_key)
        label = f"{receipt.channel.value}:{receipt.transport_key}"
        org = self.directory.org_for(receipt)
        if org is None:
            return self._unresolved(receipt, label, "sender does not resolve to one verified organization")
        if not receipt.customer_order_id or receipt.facts is None:
            return self._unresolved(receipt, label, "customer order ID or order details missing")
        try:
            customer_order_id = normalize_order_id(receipt.customer_order_id)
            facts = normalize_facts(receipt.facts, self.config.location_aliases)
        except ValueError as exc:
            return self._unresolved(receipt, label, str(exc))
        unknown = [loc for loc in (facts.origin, facts.destination) if loc not in self.config.approved_locations]
        if unknown:
            outcome = self._unresolved(receipt, label, f"location not on the approved list: {', '.join(unknown)}")
            self._open(
                WorkKind.MASTER_DATA,
                self.routing.data_steward,
                (label, *unknown),
                "location code not on the approved list",
                "Correct the approved master or record the approved exception, then replay the input",
                receipt.received_at,
                dedup=f"mdm:{label}",
            )
            return outcome
        key = OrderKey(org, "PO", customer_order_id)
        existing = self.store.find_by_key(key)
        if existing is not None and self._transport.get(transport) == (existing.order_ref, facts):
            return IntakeOutcome("retry", order_ref=existing.order_ref)
        if existing is None:
            outcome = self._new_order(receipt, transport, key, facts)
        else:
            self._transport[transport] = (existing.order_ref, facts)
            outcome = self._repeat(existing, receipt, facts)
        for dedup in (f"intake:{label}", f"mdm:{label}"):
            self._close_key(dedup, receipt.received_at, f"input replayed: {outcome.disposition} on {outcome.order_ref}")
        return outcome

    def _unresolved(self, receipt: Receipt, label: str, reason: str) -> IntakeOutcome:
        """Nothing is recorded as processed: the same input is read again when it is replayed."""
        item, _ = self._open(
            WorkKind.INTAKE,
            self.routing.intake,
            (label,),
            reason,
            "Verify the mapping or ask the sender for the specific missing item; record the answer against the receipt",
            receipt.received_at,
            dedup=f"intake:{label}",
        )
        return IntakeOutcome("unresolved", work_item=item.item_id)

    def _new_order(self, receipt: Receipt, transport: tuple[str, str], key: OrderKey, facts: Facts) -> IntakeOutcome:
        reason = self.quotes.check(facts.quote_id, facts.quote_edition, key.org_id, self._local_date(receipt.received_at))
        order = Order(
            order_ref=self._allocate_ref(),
            key=key,
            received_at=receipt.received_at,
            status=OrderStatus.IN_CLARIFICATION if reason else OrderStatus.RECEIVED,
            facts=[facts],
            receipts=[ReceiptRecord(receipt, "new_order")],
            provisional_owner=self.routing.intake.owner,
            clarification=reason,
        )
        self._insert(order, request_id(transport, key))
        self._transport[transport] = (order.order_ref, facts)
        self._audit(receipt.received_at, f"{receipt.channel.value}:{receipt.sender}", "received", order.order_ref)
        if reason is None:
            return IntakeOutcome("new_order", order.order_ref)
        item, _ = self._open(
            WorkKind.INTAKE,
            self.routing.intake,
            (order.order_ref,),
            reason,
            "Ask the customer for the accepted quote edition and record the answer against the receipt",
            receipt.received_at,
            dedup=f"clarify:{order.order_ref}",
        )
        return IntakeOutcome("clarification", order.order_ref, item.item_id)

    def _insert(self, order: Order, request: tuple[str, str]) -> None:
        try:
            self.store.insert(order, request)
        except WriteUncertain:
            # Reconcile by the stable external reference before attempting another write.
            self.write_recoveries += 1
            if self.store.find_by_key(order.key) is None:
                self.store.insert(order, request)

    def _repeat(self, order: Order, receipt: Receipt, facts: Facts) -> IntakeOutcome:
        if facts == order.effective:
            order.receipts.append(ReceiptRecord(receipt, "duplicate"))
            return IntakeOutcome("duplicate", order.order_ref)
        pending = order.pending_amendment()
        if pending is not None and facts == pending.proposed:
            order.receipts.append(ReceiptRecord(receipt, "duplicate_of_amendment"))
            return IntakeOutcome("duplicate", order.order_ref, amendment_id=pending.amendment_id)
        at = receipt.received_at
        if pending is not None:
            pending.status = AmendmentStatus.DECLINED
            pending.decided_at = at
            pending.decided_by = "system"
            pending.reason = "superseded by a later change"
            assert pending.work_item is not None
            self._close(pending.work_item, at, "superseded by a later change")
        amendment = Amendment(
            amendment_id=f"{order.order_ref}-A{len(order.amendments) + 1}",
            proposed=facts,
            proposed_at=at,
            channel=receipt.channel,
            status=AmendmentStatus.PROPOSED,
            needs_verification=receipt.channel is Channel.EMAIL,
        )
        action = "Accept or decline the change against the accepted quote edition"
        if amendment.needs_verification:
            action = "Verify the change with the customer, then " + action[0].lower() + action[1:]
        item, _ = self._open(
            WorkKind.AMENDMENT,
            self._owner_of(order),
            (order.order_ref, amendment.amendment_id),
            "customer proposed a change to dates, locations, quantities or scope",
            action,
            at,
            dedup=f"amend:{amendment.amendment_id}",
        )
        amendment.work_item = item.item_id
        order.amendments.append(amendment)
        order.receipts.append(ReceiptRecord(receipt, "amendment_proposed"))
        self._audit(at, f"{receipt.channel.value}:{receipt.sender}", "proposed change", order.order_ref)
        self._publish(order, at)
        return IntakeOutcome("amendment_proposed", order.order_ref, item.item_id, amendment.amendment_id)

    def confirm_readback(self, order_ref: str, at: datetime) -> None:
        """The approved read path returned the saved record for the customer: show it."""
        require_utc(at, "at")
        order = self.store.get(order_ref)
        if order.visible_from is None:
            order.visible_from = at
        self._audit(at, "readback", "visible to customer", order_ref)
        self._publish(order, at)

    # ------------------------------------------------------------------ acceptance and bookings

    def accept(self, order_ref: str, at: datetime, by: str, owner: str, deputy: str) -> None:
        require_utc(at, "at")
        order = self.store.get(order_ref)
        if order.status is not OrderStatus.RECEIVED:
            raise ValueError(f"{order_ref} is {order.status.value}; only a received order can be accepted")
        facts = order.effective
        reason = self.quotes.check(facts.quote_id, facts.quote_edition, order.org_id, self._local_date(order.received_at))
        if reason is not None:
            raise ValueError(f"{order_ref} cannot bind to its quote: {reason}")
        assert facts.quote_id is not None and facts.quote_edition is not None
        order.status = OrderStatus.ACCEPTED
        order.accepted_at = at
        order.accepted_by = by
        order.quote = (facts.quote_id, facts.quote_edition)
        order.owner = owner
        order.deputy = deputy
        for line in facts.lines:
            ref = f"S{line.line_no}"
            order.shipments[ref] = Shipment(ref, line.line_no, line.containers, facts.origin, facts.destination)
        doc_id = f"{facts.quote_id}-E{facts.quote_edition}"
        order.documents[doc_id] = Document(
            doc_id, DocKind.QUOTE, facts.quote_edition, DocState.RELEASED, None, at, at, by
        )
        self._audit(at, by, "accepted", order_ref)
        self._publish(order, at)

    def request_booking(
        self,
        order_ref: str,
        shipment_ref: str,
        carrier: str,
        carrier_booking_ref: str,
        planned_departure: datetime,
        at: datetime,
        by: str,
    ) -> None:
        require_utc(at, "at")
        require_utc(planned_departure, "planned_departure")
        order = self.store.get(order_ref)
        if order.status is not OrderStatus.ACCEPTED:
            raise ValueError("bookings follow acceptance")
        shipment = self._leg(order, shipment_ref)
        if shipment.booking is BookingStatus.NONE:
            shipment.booking = BookingStatus.REQUESTED
        shipment.carrier = carrier
        shipment.carrier_booking_ref = carrier_booking_ref
        shipment.planned_departure = planned_departure
        self._bindings[(carrier, carrier_booking_ref)] = (order_ref, shipment_ref)
        self._audit(at, by, f"booking requested {carrier_booking_ref}", order_ref)
        self._publish(order, at)

    def decide_amendment(
        self, order_ref: str, amendment_id: str, accept: bool, at: datetime, by: str, reason: str = ""
    ) -> None:
        require_utc(at, "at")
        order = self.store.get(order_ref)
        amendment = next(a for a in order.amendments if a.amendment_id == amendment_id)
        if amendment.status is not AmendmentStatus.PROPOSED:
            raise ValueError(f"{amendment_id} is already {amendment.status.value}")
        if accept and order.status is OrderStatus.ACCEPTED:
            proposed = amendment.proposed
            if self.quotes.check(proposed.quote_id, proposed.quote_edition, order.org_id, self._local_date(at)):
                raise ValueError("an accepted change must still bind to an accepted, valid quote edition")
            problem = self._change_problem(order, proposed)
            if problem is not None:
                raise ValueError(f"{amendment_id} cannot be accepted: {problem}. Decline it and settle the line with the customer")
        amendment.decided_at = at
        amendment.decided_by = by
        amendment.reason = reason
        if not accept:
            amendment.status = AmendmentStatus.DECLINED
        else:
            amendment.status = AmendmentStatus.ACCEPTED
            changed = amendment.proposed.changed_lines(order.effective)
            order.facts.append(amendment.proposed)
            if order.status is OrderStatus.ACCEPTED:
                self._reconcile_legs(order, amendment.amendment_id, changed, at)
            if order.status is OrderStatus.IN_CLARIFICATION:
                facts = order.effective
                still = self.quotes.check(facts.quote_id, facts.quote_edition, order.org_id, self._local_date(order.received_at))
                if still is None:
                    order.status = OrderStatus.RECEIVED
                    order.clarification = None
                    self._close_key(f"clarify:{order_ref}", at, f"resolved by accepted change {amendment_id}")
                else:
                    order.clarification = still
        assert amendment.work_item is not None
        self._close(amendment.work_item, at, f"{amendment.status.value} by {by}" + (f": {reason}" if reason else ""))
        self._audit(at, by, f"change {amendment.status.value}", order_ref)
        self._publish(order, at)

    def _change_problem(self, order: Order, new: Facts) -> str | None:
        """A change may not rewrite what the carrier or destination operations have already reported."""
        old = order.effective
        for ref in sorted(order.shipments):
            shipment = order.shipments[ref]
            if not shipment.active:
                continue
            line = new.line(shipment.line_no)
            if line is None:
                if shipment.has_evidence(MILESTONE_ORDER):
                    return f"line {shipment.line_no} cannot be removed because {ref} already has carrier or delivery evidence"
                continue
            if new.origin != old.origin and shipment.has_evidence(MILESTONE_ORDER):
                return f"the origin cannot change because {ref} already has carrier evidence from {old.origin}"
            if new.destination != old.destination and shipment.has_evidence(ARRIVAL_SIDE):
                return f"the destination cannot change because {ref} has already reached {old.destination}"
            if line.containers < len(shipment.equipment):
                return f"line {shipment.line_no} cannot drop below the {len(shipment.equipment)} containers the carrier reported"
            if line.containers > shipment.containers and shipment.has_evidence(MILESTONE_ORDER[1:]):
                return f"line {shipment.line_no} cannot add containers because the vessel of {ref} has already left"
        return None

    def _reconcile_legs(self, order: Order, amendment_id: str, changed: tuple[int, ...], at: datetime) -> None:
        """Make the legs match the accepted lines: a new line gets a leg, a removed line loses it, a changed leg reopens."""
        facts = order.effective
        for line in facts.lines:
            ref = f"S{line.line_no}"
            shipment = order.shipments.get(ref)
            if shipment is None or not shipment.active:
                # A line that returns starts again; evidence for a booking it had before no longer binds to it.
                self._bindings = {k: v for k, v in self._bindings.items() if v != (order.order_ref, ref)}
                order.shipments[ref] = Shipment(ref, line.line_no, line.containers, facts.origin, facts.destination)
                continue
            shipment.containers = line.containers
            shipment.load_port, shipment.discharge_port = facts.origin, facts.destination
            self._settle_equipment(order, shipment, at, f"change {amendment_id} accepted")
            if line.line_no in changed and shipment.booking is not BookingStatus.NONE:
                # The old confirmation no longer covers the accepted scope: never show it as binding.
                shipment.booking = BookingStatus.CHANGE_PENDING
                shipment.change_accepted_at = at
        for ref in sorted(order.shipments):
            shipment = order.shipments[ref]
            if shipment.active and facts.line(shipment.line_no) is None:
                shipment.cancelled_at = at
                if shipment.booking is not BookingStatus.NONE:
                    self._open(
                        WorkKind.AMENDMENT,
                        self._owner_of(order),
                        (order.order_ref, ref, shipment.carrier_booking_ref or ""),
                        f"line {shipment.line_no} removed by accepted change {amendment_id}; the carrier booking is still open",
                        "Cancel the carrier booking and record the cancellation on the order",
                        at,
                        dedup=f"cancel:{order.order_ref}:{ref}",
                    )

    def _settle_equipment(self, order: Order, shipment: Shipment, at: datetime, closure: str) -> None:
        """After a change of container count, a container milestone holds only when every container has it."""
        for milestone in EQUIPMENT_MILESTONES:
            facts = [events[milestone] for events in shipment.equipment.values() if milestone in events]
            if len(facts) >= shipment.containers:
                shipment.milestones.setdefault(milestone, max(facts, key=lambda fact: (fact.at, fact.source)))
            else:
                shipment.milestones.pop(milestone, None)
        self._satisfy(order, shipment, at, closure)

    def _leg(self, order: Order, shipment_ref: str) -> Shipment:
        shipment = order.shipments[shipment_ref]
        if not shipment.active:
            raise ValueError(f"{order.order_ref}/{shipment_ref} was removed by an accepted change")
        return shipment

    # ------------------------------------------------------------------ carrier evidence

    def apply_evidence(self, evidence: Evidence, publish: bool = True) -> str:
        """Apply one carrier fact to the right leg once. Returns what happened, for the record."""
        require_utc(evidence.event_time, "event_time")
        require_utc(evidence.received_at, "received_at")
        if evidence.created_time is not None:
            require_utc(evidence.created_time, "created_time")
        seen = (evidence.publisher, evidence.event_id)
        if seen in self._evidence_seen:
            self.evidence_log.append((evidence, None, None, "duplicate"))
            return "duplicate"
        self._evidence_seen.add(seen)
        binding = self._bindings.get((evidence.publisher, evidence.carrier_booking_ref or ""))
        if binding is None:
            self._open(
                WorkKind.EVIDENCE_REVIEW,
                self.routing.integration,
                (f"{evidence.publisher}:{evidence.event_id}", evidence.carrier_booking_ref or "no booking reference"),
                "carrier evidence does not match a bound booking",
                "Check the booking binding and the reference filter in the carrier profile",
                evidence.received_at,
                dedup=f"unmatched:{evidence.publisher}:{evidence.event_id}",
            )
            self.evidence_log.append((evidence, None, None, "unmatched"))
            return "unmatched"
        order = self.store.get(binding[0])
        shipment = order.shipments[binding[1]]
        if shipment.active:
            outcome = self._apply(order, shipment, evidence)
        else:
            outcome = self._conflict(order, shipment, evidence, "evidence for a leg removed by an accepted change")
        self.evidence_log.append((evidence, order.order_ref, shipment.ref, outcome))
        if publish:
            self._publish(order, evidence.received_at)
        return outcome

    def _apply(self, order: Order, shipment: Shipment, ev: Evidence) -> str:
        kind, classifier = ev.kind, ev.classifier
        if kind is EvidenceKind.BOOKING_CONFIRMED:
            if classifier is not Classifier.ACTUAL:
                return "ignored_classifier"
            if shipment.booking in (BookingStatus.NONE, BookingStatus.REQUESTED):
                return self._confirm(shipment, ev)
            if shipment.booking is BookingStatus.CHANGE_PENDING:
                if ev.created_time is None:
                    self._open(
                        WorkKind.EVIDENCE_REVIEW,
                        self._owner_of(order),
                        (order.order_ref, shipment.ref, f"{ev.publisher}:{ev.event_id}"),
                        "booking confirmation without publisher creation time after an accepted change; it may predate the change",
                        "Confirm with the carrier that the booking covers the accepted change",
                        ev.received_at,
                        dedup=f"conf-notime:{ev.publisher}:{ev.event_id}",
                    )
                    return "held"
                assert shipment.change_accepted_at is not None
                if ev.created_time >= shipment.change_accepted_at:
                    return self._confirm(shipment, ev)
                return "stale_confirmation"
            return "repeat"
        if kind is EvidenceKind.DEPARTURE:
            if ev.location != shipment.load_port:
                return self._conflict(order, shipment, ev, "departure is not at the load port of this leg")
            if classifier is Classifier.PLANNED:
                shipment.planned_departure = ev.event_time
                return "applied"
            if classifier is Classifier.ACTUAL:
                return self._milestone(order, shipment, Milestone.DEPARTED, ev)
            return "ignored_classifier"
        if kind is EvidenceKind.ARRIVAL:
            if ev.location != shipment.discharge_port:
                return self._conflict(order, shipment, ev, "arrival is not at the discharge port of this leg")
            if classifier is Classifier.ESTIMATED:
                return self._estimate(order, shipment, ev)
            if classifier is Classifier.ACTUAL:
                return self._milestone(order, shipment, Milestone.ARRIVED, ev)
            return "ignored_classifier"
        if classifier is not Classifier.ACTUAL:
            return "ignored_classifier"
        expected_port = shipment.load_port if kind is EvidenceKind.LOADED else shipment.discharge_port
        if ev.location != expected_port:
            return self._conflict(order, shipment, ev, f"{kind.value} is not at the expected port of this leg")
        if not ev.equipment_refs:
            return self._conflict(order, shipment, ev, "equipment event without an equipment reference")
        milestone = Milestone(kind.value)
        known = set(shipment.equipment)
        new_refs = [ref for ref in ev.equipment_refs if ref not in known]
        if len(known) + len(new_refs) > shipment.containers:
            return self._conflict(order, shipment, ev, "more containers than the shipment carries")
        for ref in ev.equipment_refs:
            events = shipment.equipment.setdefault(ref, {})
            events.setdefault(
                milestone,
                MilestoneFact(milestone, ev.event_time, ev.location, f"{ev.publisher}:{ev.event_id}", ev.received_at),
            )
        if shipment.equipment_count(milestone) < shipment.containers:
            return "partial"
        # The shipment reaches the milestone with its last container, whatever order the events arrived in.
        last = max(
            (events[milestone] for events in shipment.equipment.values() if milestone in events),
            key=lambda fact: (fact.at, fact.source),
        )
        return self._milestone(order, shipment, milestone, ev, fact=last)

    def _confirm(self, shipment: Shipment, ev: Evidence) -> str:
        shipment.booking = BookingStatus.CONFIRMED
        shipment.confirmation_event = f"{ev.publisher}:{ev.event_id}"
        shipment.confirmed_at = ev.event_time
        return "applied"

    def _milestone(
        self, order: Order, shipment: Shipment, milestone: Milestone, ev: Evidence, fact: MilestoneFact | None = None
    ) -> str:
        if milestone in shipment.milestones:
            return "repeat"
        shipment.milestones[milestone] = fact or MilestoneFact(
            milestone, ev.event_time, ev.location, f"{ev.publisher}:{ev.event_id}", ev.received_at
        )
        self._satisfy(order, shipment, ev.received_at, f"evidence {ev.publisher}:{ev.event_id} received")
        return "applied"

    def _satisfy(self, order: Order, shipment: Shipment, at: datetime, closure: str) -> None:
        for expected in (Milestone.LOADED, Milestone.ARRIVED):
            if shipment.has_reached(expected):
                closed = self._close_key(f"missing:{order.order_ref}:{shipment.ref}:{expected.value}", at, closure)
                if closed is not None:
                    shipment.next_update_by = None

    def _estimate(self, order: Order, shipment: Shipment, ev: Evidence) -> str:
        if ev.created_time is None:
            self._open(
                WorkKind.EVIDENCE_REVIEW,
                self._owner_of(order),
                (order.order_ref, shipment.ref, f"{ev.publisher}:{ev.event_id}"),
                "estimate without publisher creation time; its order against other estimates is unknown",
                "Confirm the current estimate with the carrier before the customer sees it",
                ev.received_at,
                dedup=f"est-notime:{ev.publisher}:{ev.event_id}",
            )
            return "held"
        before = shipment.current_estimates()
        newest = before[0].created_time if before else None
        shipment.estimates.append(
            Estimate(ev.event_id, ev.publisher, ev.event_time, ev.created_time, ev.received_at, ev.location or "")
        )
        if newest is not None and ev.created_time < newest:
            return "older"
        if shipment.eta_in_review:
            # Equally new estimates that disagree: neither is shown until one is confirmed or a newer one arrives.
            self._open(
                WorkKind.EVIDENCE_REVIEW,
                self._owner_of(order),
                (order.order_ref, shipment.ref, f"{ev.publisher}:{ev.event_id}"),
                "estimates with the same creation time disagree; the customer sees no date until one is confirmed",
                "Confirm the current estimate with the carrier; a newer estimate also settles it",
                ev.received_at,
                dedup=f"est-tie:{order.order_ref}:{shipment.ref}:{iso_utc(ev.created_time)}",
            )
            return "held"
        if newest is not None and ev.created_time == newest:
            return "repeat"
        if newest is not None:
            self._close_key(
                f"est-tie:{order.order_ref}:{shipment.ref}:{iso_utc(newest)}",
                ev.received_at,
                f"settled by the newer estimate {ev.publisher}:{ev.event_id}",
            )
        return "applied"

    def _conflict(self, order: Order, shipment: Shipment, ev: Evidence, reason: str) -> str:
        self._open(
            WorkKind.EVIDENCE_REVIEW,
            self._owner_of(order),
            (order.order_ref, shipment.ref, f"{ev.publisher}:{ev.event_id}"),
            reason,
            "Check the route, leg and equipment relationship before applying the event",
            ev.received_at,
            dedup=f"conflict:{ev.publisher}:{ev.event_id}",
        )
        return "conflict"

    # ------------------------------------------------------------------ feed health and reconciliation

    def add_feed(self, scope: FeedScope) -> None:
        self.feeds[scope.scope_id] = scope

    def _open_legs(self, feed: FeedScope) -> list[str]:
        legs = []
        for order in self.store.all():
            for ref in sorted(order.shipments):
                s = order.shipments[ref]
                if s.active and s.carrier == feed.carrier and s.booking is not BookingStatus.NONE and not s.delivered:
                    legs.append(f"{order.order_ref}/{s.ref} {s.carrier_booking_ref}")
        return legs

    def poll(
        self,
        scope_id: str,
        at: datetime,
        ok: bool,
        events: Iterable[Evidence] = (),
        reason: str | None = None,
    ) -> PollOutcome:
        """Record one retrieval. A valid empty answer is a success; a failure is tracked by the feed.

        Results may be recorded out of order. A failure stamped at or before the last success says
        nothing about the feed now, and a success counts only from its own time onward.
        """
        require_utc(at, "at")
        feed = self.feeds[scope_id]
        if not ok:
            feed.failures.append((at, reason or "unknown"))
            if feed.last_success_at is not None and at <= feed.last_success_at:
                return PollOutcome(False, 0, feed.incident_id)
            failing = [when for when, _ in feed.failures if feed.last_success_at is None or when > feed.last_success_at]
            feed.consecutive_failures = len(failing)
            feed.first_failure_at = min(failing)
            if feed.incident_id is not None:
                self._items[feed.incident_id].updates.append(f"{iso_utc(at)} retrieval failed again: {reason}")
            elif max(failing) - feed.first_failure_at >= feed.failure_window:
                item, _ = self._open(
                    WorkKind.FEED_INCIDENT,
                    self.routing.integration,
                    self._open_legs(feed),
                    f"no successful retrieval since {iso_utc(feed.last_success_at)}; failing since "
                    f"{iso_utc(feed.first_failure_at)} ({feed.consecutive_failures} attempts)",
                    "Restore the path and reconcile from the safe checkpoint",
                    at,
                    dedup=f"feed:{scope_id}",
                )
                feed.incident_id = item.item_id
            return PollOutcome(False, 0, feed.incident_id)
        applied = 0
        for ev in sorted(events, key=lambda e: (e.created_time or e.event_time, e.event_id)):
            if self.apply_evidence(ev, publish=False) == "applied":
                applied += 1
        restored = self._record_success(feed, at)
        self._publish_all(at)
        return PollOutcome(True, applied, feed.incident_id, restored)

    def _record_success(self, feed: FeedScope, at: datetime) -> str | None:
        """Move the feed forward only for a newer answer; end an outage only with an answer from after it began."""
        if feed.last_success_at is not None and at <= feed.last_success_at:
            return None  # an older answer: its events still apply once, the health record stays as it is
        read_from = feed.checkpoint
        feed.last_success_at = at
        feed.checkpoint = at
        if feed.first_failure_at is not None and at < feed.first_failure_at:
            return None  # this answer came before the outage began: the outage continues
        feed.first_failure_at = None
        feed.consecutive_failures = 0
        restored = feed.incident_id
        if restored is not None:
            self._close(restored, at, f"retrieval restored {iso_utc(at)}; read from checkpoint {iso_utc(read_from)} with overlap")
            feed.incident_id = None
        return restored

    def process_pages(self, scope_id: str, pages: Sequence[Sequence[Evidence]], at: datetime, interrupt_after: int | None = None) -> int:
        """Apply paged results; move the checkpoint only after every page is processed."""
        require_utc(at, "at")
        feed = self.feeds[scope_id]
        applied = 0
        for index, page in enumerate(pages, start=1):
            for ev in page:
                if self.apply_evidence(ev, publish=False) == "applied":
                    applied += 1
            if interrupt_after is not None and index == interrupt_after:
                self._publish_all(at)
                raise PagingInterrupted(f"stopped after page {index}; checkpoint stays {iso_utc(feed.checkpoint)}")
        self._record_success(feed, at)
        self._publish_all(at)
        return applied

    def _expectations(self, shipment: Shipment) -> list[tuple[Milestone, datetime]]:
        out = []
        if shipment.booking in (BookingStatus.CONFIRMED, BookingStatus.CHANGE_PENDING) and shipment.planned_departure:
            out.append((Milestone.LOADED, shipment.planned_departure + self.config.load_grace))
        if shipment.eta is not None and shipment.has_reached(Milestone.LOADED):
            out.append((Milestone.ARRIVED, shipment.eta.eta + self.config.arrival_grace))
        return out

    def check_expected(self, scope_id: str, at: datetime) -> list[str]:
        """An expected milestone that is overdue while the feed answers belongs to Operations, not IT."""
        feed = self.feeds[scope_id]
        opened = []
        for order in self.store.all():
            if order.status is not OrderStatus.ACCEPTED:
                continue
            for ref in sorted(order.shipments):
                shipment = order.shipments[ref]
                if shipment.carrier != feed.carrier or not shipment.active:
                    continue
                for milestone, due in self._expectations(shipment):  # a delivered shipment has reached them all
                    if shipment.has_reached(milestone) or at < due:
                        continue
                    if feed.last_success_at is None or feed.last_success_at < due:
                        continue  # the feed has not answered since: feed health covers it
                    item, created = self._open(
                        WorkKind.MISSING_MILESTONE,
                        self._owner_of(order),
                        (order.order_ref, shipment.ref, shipment.carrier_booking_ref or ""),
                        f"{milestone.value} expected by {iso_utc(due)}; the feed answered at {iso_utc(feed.last_success_at)} without it",
                        "Verify the leg with the carrier, set the next customer update and record the disposition",
                        at,
                        dedup=f"missing:{order.order_ref}:{shipment.ref}:{milestone.value}",
                    )
                    if created:
                        opened.append(item.item_id)
        return opened

    def reconcile(
        self,
        scope_id: str,
        at: datetime,
        ok: bool,
        events: Iterable[Evidence] = (),
        reason: str | None = None,
    ) -> ReconciliationReport:
        """A scheduled reconciliation: repair drift, retrieve, then compare expected evidence."""
        republished = self._publish_all(at)  # the customer surface must match the record before anything new applies
        poll = self.poll(scope_id, at, ok, events, reason)
        opened = self.check_expected(scope_id, at) if ok else []
        feed = self.feeds[scope_id]
        report = ReconciliationReport(
            at=at,
            scope_id=scope_id,
            retrieval="ok" if ok else f"failed: {reason}",
            applied=poll.applied,
            open_legs=len(self._open_legs(feed)),
            opened=tuple(opened),
            republished=republished,
        )
        self.reports.append(report)
        return report

    def set_next_update(self, order_ref: str, shipment_ref: str, by_time: datetime, at: datetime, by: str) -> None:
        require_utc(by_time, "by_time")
        require_utc(at, "at")
        order = self.store.get(order_ref)
        shipment = self._leg(order, shipment_ref)
        shipment.next_update_by = by_time
        for item in self.open_items():
            if order_ref in item.refs and shipment_ref in item.refs:
                item.updates.append(f"{iso_utc(at)} {by}: customer informed, next update by {iso_utc(by_time)}")
        self._audit(at, by, f"next update promised for {shipment_ref}", order_ref)
        self._publish(order, at)

    # ------------------------------------------------------------------ delivery and documents

    def confirm_delivery(
        self,
        order_ref: str,
        shipment_ref: str,
        at: datetime,
        source: str,
        by: str,
        pod_doc_id: str | None = None,
        release_pod: bool = False,
    ) -> None:
        """Only an authorized last-mile source changes delivery state; a carrier gate-out never does."""
        require_utc(at, "at")
        if source not in self.config.delivery_sources:
            raise PermissionError("delivery evidence must come from an authorized last-mile source")
        order = self.store.get(order_ref)
        shipment = self._leg(order, shipment_ref)
        if Milestone.DELIVERED not in shipment.milestones:
            shipment.milestones[Milestone.DELIVERED] = MilestoneFact(Milestone.DELIVERED, at, None, f"{source}:{by}", at)
        self._satisfy(order, shipment, at, f"delivered, confirmed by {source}")
        if pod_doc_id:
            doc = order.documents.setdefault(
                pod_doc_id, Document(pod_doc_id, DocKind.POD, 1, DocState.DRAFT, shipment_ref, at)
            )
            if release_pod:
                doc.state = DocState.RELEASED
                doc.released_at = at
                doc.released_by = by
        self._audit(at, by, f"delivery confirmed for {shipment_ref}", order_ref)
        self._publish(order, at)

    def release_pod(self, order_ref: str, shipment_ref: str, at: datetime, by: str) -> None:
        require_utc(at, "at")
        order = self.store.get(order_ref)
        doc = next(d for d in order.documents.values() if d.kind is DocKind.POD and d.shipment_ref == shipment_ref)
        doc.state = DocState.RELEASED
        doc.released_at = at
        doc.released_by = by
        self._audit(at, by, f"POD released for {shipment_ref}", order_ref)
        self._publish(order, at)

    def draft_invoice(self, order_ref: str, doc_id: str, at: datetime, by: str) -> None:
        require_utc(at, "at")
        order = self.store.get(order_ref)
        current = order.documents.get(doc_id)
        version = current.version + 1 if current else 1
        order.documents[doc_id] = Document(doc_id, DocKind.INVOICE, version, DocState.DRAFT, None, at)
        self._audit(at, by, f"invoice {doc_id} drafted", order_ref)
        self._publish(order, at)

    def release_invoice(self, order_ref: str, doc_id: str, at: datetime, by: str) -> None:
        require_utc(at, "at")
        finance = self.routing.finance
        if by not in (finance.owner, finance.backup):
            raise PermissionError("only the Finance release owner or backup releases an invoice")
        order = self.store.get(order_ref)
        doc = order.documents[doc_id]
        doc.state = DocState.RELEASED
        doc.released_at = at
        doc.released_by = by
        self._audit(at, by, f"invoice {doc_id} released", order_ref)
        self._publish(order, at)

    # ------------------------------------------------------------------ publication and holds

    def pause_publication(self, order_ref: str, at: datetime, by: str, reason: str) -> str:
        require_utc(at, "at")
        self._paused[order_ref] = reason
        item, _ = self._open(
            WorkKind.PUBLICATION_HOLD,
            self.routing.pilot,
            (order_ref,),
            reason,
            "Direct the customer to the approved desk channel, reconcile the records and resume only with evidence and approval",
            at,
            dedup=f"hold:{order_ref}",
        )
        self._audit(at, by, f"publication paused: {reason}", order_ref)
        return item.item_id

    def resume_publication(self, order_ref: str, at: datetime, by: str, evidence: str) -> None:
        require_utc(at, "at")
        if not evidence.strip():
            raise ValueError("resuming publication needs recorded evidence and approval")
        self._paused.pop(order_ref, None)
        self._close_key(f"hold:{order_ref}", at, f"resumed by {by}: {evidence}")
        self._audit(at, by, "publication resumed", order_ref)
        self._publish(self.store.get(order_ref), at)

    def is_paused(self, order_ref: str) -> bool:
        return order_ref in self._paused

    def _principals_of(self, org_id: str) -> list[Principal]:
        return [p for p in sorted(self.directory.principals.values(), key=lambda p: p.principal_id) if p.org_id == org_id]

    def _snapshot(self, order: Order) -> views.Snapshot:
        return views.snapshot(order, self.config.branch_zone, self.config.place_names)

    def _publish(self, order: Order, at: datetime) -> bool:
        if order.visible_from is None or order.order_ref in self._paused:
            return False
        new = self._snapshot(order)
        old = self._published.get(order.order_ref)
        if new == old:
            return False
        self._published[order.order_ref] = new
        for subject, kinds in views.changes(old, new):
            for principal in self._principals_of(order.org_id):
                allowed = tuple(k for k in kinds if k in principal.notices and views.may_receive(principal, k))
                if allowed:
                    self.notices.append(Notice(principal.principal_id, order.order_ref, subject, allowed, at))
        return True

    def _publish_all(self, at: datetime) -> int:
        return sum(1 for order in self.store.all() if self._publish(order, at))

    # ------------------------------------------------------------------ what a customer can see

    def view(self, principal_id: str, order_ref: str) -> views.CustomerView | None:
        principal = self.directory.principals[principal_id]
        order = self.store.maybe(order_ref)
        if order is None or order.org_id != principal.org_id:
            return None
        snap = self._published.get(order_ref)
        if snap is None:
            return None
        return views.customer_view(snap, principal)

    def render(self, principal_id: str, order_ref: str) -> str | None:
        customer = self.view(principal_id, order_ref)
        if customer is None:
            return None
        return views.render(customer, self.config.branch_zone, self.config.zone_label, self.config.desk_name)

    def search(self, principal_id: str, text: str = "") -> list[str]:
        principal = self.directory.principals[principal_id]
        hits = []
        for ref, snap in sorted(self._published.items()):
            if snap.org_id == principal.org_id and text.upper() in ref.upper():
                hits.append(ref)
        return hits

    def notices_for(self, principal_id: str) -> list[Notice]:
        return [n for n in self.notices if n.principal_id == principal_id]
