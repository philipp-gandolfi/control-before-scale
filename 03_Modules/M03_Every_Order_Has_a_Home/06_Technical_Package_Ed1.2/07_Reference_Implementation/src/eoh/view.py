"""What the customer surface shows, and the notices that follow from a change.

The customer surface reads a published snapshot. A snapshot holds only released documents
and customer-safe states. Rights are applied when a principal reads it, so a second
organization never sees a reference, a title, a count, a document or a notice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from .model import (
    BookingStatus,
    DocKind,
    DocState,
    Milestone,
    Order,
    OrderStatus,
    Principal,
    Role,
    Shipment,
)
from .quotes import NEEDS
from .text import ap_clock, ap_date, to_local

MOVING = ("loaded", "departed", "arrived", "discharged", "gated_out")
STAGE_RANK = {
    "awaiting_booking": 0,
    "awaiting_confirmation": 1,
    "change_pending": 2,
    "booked": 3,
    "loaded": 4,
    "departed": 5,
    "arrived": 6,
    "discharged": 7,
    "gated_out": 8,
    "delivered": 9,
}
ETA_STAGES = ("booked", "loaded", "departed")


@dataclass(frozen=True)
class ShipSnap:
    ref: str
    stage: str
    place: str
    eta: date | None
    eta_as_of: date | None
    pod: str
    next_update_by: datetime | None
    progress: str | None = None
    change_pending: bool = False
    eta_review: bool = False


_PROGRESS = (
    (Milestone.GATED_OUT, "out of terminal"),
    (Milestone.DISCHARGED, "discharged"),
    (Milestone.LOADED, "loaded"),
)


def _progress(shipment: Shipment) -> str | None:
    """A container-level step the whole shipment has not reached yet: never shown as the shipment's status."""
    for milestone, label in _PROGRESS:
        count = shipment.equipment_count(milestone)
        if 0 < count < shipment.containers and not shipment.has_reached(milestone):
            return f"{count} of {shipment.containers} containers {label}"
    return None


@dataclass(frozen=True)
class DocSnap:
    doc_id: str
    kind: DocKind
    version: int
    shipment_ref: str | None


@dataclass(frozen=True)
class Snapshot:
    order_ref: str
    org_id: str
    status: OrderStatus
    received_at: datetime
    need: str | None
    shipments: tuple[ShipSnap, ...]
    change_in_review: bool
    decided: frozenset[str]
    documents: tuple[DocSnap, ...]


@dataclass(frozen=True)
class CustomerView:
    order_ref: str
    status: OrderStatus
    headline: str
    received_at: datetime
    need: str | None
    shipments: tuple[ShipSnap, ...]
    change_in_review: bool
    documents: tuple[DocSnap, ...]


def _stage(shipment: Shipment) -> str:
    latest = shipment.latest_milestone()
    if latest is not None:
        return latest.value
    return {
        BookingStatus.NONE: "awaiting_booking",
        BookingStatus.REQUESTED: "awaiting_confirmation",
        BookingStatus.CHANGE_PENDING: "change_pending",
        BookingStatus.CONFIRMED: "booked",
    }[shipment.booking]


def snapshot(order: Order, zone: str, place_names: dict[str, str]) -> Snapshot:
    ships = []
    for ref in sorted(order.shipments):
        shipment = order.shipments[ref]
        if not shipment.active:
            continue  # a leg removed by an accepted change is no longer part of the order
        stage = _stage(shipment)
        eta = shipment.eta
        pod = "none"
        if shipment.delivered:
            pod = "pending"
            for doc in order.documents.values():
                if doc.kind is DocKind.POD and doc.shipment_ref == ref and doc.state is DocState.RELEASED:
                    pod = "available"
        ships.append(
            ShipSnap(
                ref=ref,
                stage=stage,
                place=place_names.get(shipment.discharge_port, shipment.discharge_port),
                eta=to_local(eta.eta, zone).date() if eta and stage in ETA_STAGES else None,
                eta_as_of=to_local(eta.created_time, zone).date() if eta and stage in ETA_STAGES else None,
                pod=pod,
                next_update_by=shipment.next_update_by,
                progress=_progress(shipment),
                change_pending=shipment.booking is BookingStatus.CHANGE_PENDING,
                eta_review=stage in ETA_STAGES and shipment.eta_in_review,
            )
        )
    kind_order = {DocKind.QUOTE: 0, DocKind.POD: 1, DocKind.INVOICE: 2}
    documents = tuple(
        DocSnap(doc.doc_id, doc.kind, doc.version, doc.shipment_ref)
        for doc in sorted(order.documents.values(), key=lambda d: (kind_order[d.kind], d.shipment_ref or "", d.doc_id))
        if doc.state is DocState.RELEASED
    )
    pending = order.pending_amendment()
    return Snapshot(
        order_ref=order.order_ref,
        org_id=order.org_id,
        status=order.status,
        received_at=order.received_at,
        need=NEEDS.get(order.clarification or "", "the missing details") if order.clarification else None,
        shipments=tuple(ships),
        change_in_review=pending is not None,
        decided=frozenset(a.amendment_id for a in order.amendments if a.decided_at is not None),
        documents=documents,
    )


def headline(snap: Snapshot) -> str:
    if snap.status is OrderStatus.RECEIVED:
        return "Received"
    if snap.status is OrderStatus.IN_CLARIFICATION:
        return "In clarification"
    total = len(snap.shipments)
    delivered = sum(1 for s in snap.shipments if s.stage == "delivered")
    moving = any(s.stage in MOVING for s in snap.shipments)
    booked = sum(1 for s in snap.shipments if STAGE_RANK[s.stage] >= STAGE_RANK["booked"])
    if total and delivered == total:
        return "Delivered"
    if delivered:
        return f"Partly delivered ({delivered} of {total})"
    if moving:
        return "In transit"
    if total and booked == total:
        return "Booked"
    if booked:
        return f"Partly booked ({booked} of {total})"
    return "Accepted by Kinward Freight"


def _may_see(principal: Principal, kind: DocKind) -> bool:
    if kind is DocKind.INVOICE:
        return Role.BILLING in principal.roles
    return bool(principal.roles & {Role.SHIPPING, Role.BILLING})


def customer_view(snap: Snapshot, principal: Principal) -> CustomerView | None:
    if principal.org_id != snap.org_id:
        return None
    return CustomerView(
        order_ref=snap.order_ref,
        status=snap.status,
        headline=headline(snap),
        received_at=snap.received_at,
        need=snap.need,
        shipments=snap.shipments,
        change_in_review=snap.change_in_review,
        documents=tuple(d for d in snap.documents if _may_see(principal, d.kind)),
    )


def _phrase(ship: ShipSnap, zone: str, zone_label: str) -> str:
    base = {
        "awaiting_booking": "awaiting carrier booking",
        "awaiting_confirmation": "awaiting carrier confirmation",
        "change_pending": "change awaiting carrier confirmation",
        "booked": "booked",
        "loaded": "loaded",
        "departed": "departed",
        "arrived": f"arrived at {ship.place}",
        "discharged": f"discharged at {ship.place}",
        "gated_out": f"out of terminal at {ship.place}",
        "delivered": "delivered",
    }[ship.stage]
    if ship.progress is not None:
        base += f" ({ship.progress})"
    if ship.change_pending and ship.stage != "change_pending":
        base += ", change awaiting carrier confirmation"
    if ship.eta is not None and ship.eta_as_of is not None:
        base += f", ETA {ap_date(ship.eta)} (carrier, {ap_date(ship.eta_as_of)})"
    elif ship.eta_review:
        base += ", ETA under review"
    if ship.stage == "delivered":
        base += ", POD available" if ship.pod == "available" else ", POD pending"
    if ship.next_update_by is not None:
        local = to_local(ship.next_update_by, zone)
        base += f", next update by {ap_date(local.date())}, {ap_clock(local)} {zone_label}"
    return base


def _doc_label(doc: DocSnap) -> str:
    if doc.kind is DocKind.QUOTE:
        return f"quote ed. {doc.version}"
    if doc.kind is DocKind.POD:
        return f"POD {doc.shipment_ref}"
    return f"invoice {doc.doc_id} v{doc.version}"


def render(view: CustomerView, zone: str, zone_label: str, desk_name: str) -> str:
    """One line for the trace and the tests. The customer surface may lay the same facts out differently."""
    if view.status is OrderStatus.RECEIVED:
        received = to_local(view.received_at, zone)
        parts = [f"Received at {ap_clock(received)} {zone_label}", f"{desk_name} is checking the order"]
    elif view.status is OrderStatus.IN_CLARIFICATION:
        parts = ["In clarification", f"Kinward Freight needs {view.need}"]
    else:
        parts = [view.headline] + [f"{s.ref}: {_phrase(s, zone, zone_label)}" for s in view.shipments]
    if view.change_in_review:
        parts.append("Change in review")
    text = ". ".join(parts) + "."
    if view.documents:
        text += " Docs: " + ", ".join(_doc_label(d) for d in view.documents) + "."
    return text


def _eta_statement(ship: ShipSnap) -> tuple[date | None, bool] | None:
    """What the leg says about arrival: a date, "under review", or nothing at all."""
    if ship.eta is None and not ship.eta_review:
        return None
    return ship.eta, ship.eta_review


def changes(old: Snapshot | None, new: Snapshot) -> list[tuple[str, tuple[str, ...]]]:
    """Business changes between two published snapshots, grouped by subject.

    One publication gives at most one notice per subject, so a repeated or older fact,
    which leaves the snapshot unchanged, gives none.
    """
    out: list[tuple[str, tuple[str, ...]]] = []
    order_kinds: list[str] = []
    if old is None:
        order_kinds.append(
            {
                OrderStatus.RECEIVED: "received",
                OrderStatus.IN_CLARIFICATION: "in_clarification",
                OrderStatus.ACCEPTED: "accepted",
            }[new.status]
        )
    else:
        if new.status is not old.status:
            order_kinds.append(
                {
                    OrderStatus.RECEIVED: "clarification_resolved",
                    OrderStatus.IN_CLARIFICATION: "in_clarification",
                    OrderStatus.ACCEPTED: "accepted",
                }[new.status]
            )
        if new.decided - old.decided:
            order_kinds.append("change_decided")
    if order_kinds:
        out.append(("order", tuple(order_kinds)))
    previous = {s.ref: s for s in old.shipments} if old else {}
    for ship in new.shipments:
        before = previous.get(ship.ref)
        kinds: list[str] = []
        rank_now = STAGE_RANK[ship.stage]
        rank_before = STAGE_RANK[before.stage] if before else -1
        if ship.stage == "booked" and (before is None or rank_before < STAGE_RANK["booked"]):
            kinds.append("booked")
        elif before is not None and before.change_pending and not ship.change_pending:
            kinds.append("booked")  # the carrier confirmed an accepted change on a leg that is already moving
        for stage in ("loaded", "arrived", "delivered"):
            if rank_now >= STAGE_RANK[stage] > rank_before:
                kinds.append(stage)
        eta_before = _eta_statement(before) if before is not None else None
        eta_now = _eta_statement(ship)
        if eta_before is not None and eta_now is not None and eta_now != eta_before and "loaded" not in kinds:
            kinds.append("eta_changed")
        if ship.pod == "available" and (before is None or before.pod != "available"):
            kinds.append("pod")
        if ship.next_update_by is not None and (before is None or before.next_update_by != ship.next_update_by):
            kinds.append("update_promised")
        if kinds:
            out.append((ship.ref, tuple(kinds)))
    old_docs = {d.doc_id for d in old.documents} if old else set()
    for doc in new.documents:
        if doc.kind is DocKind.INVOICE and doc.doc_id not in old_docs:
            out.append((doc.doc_id, ("invoice",)))
    return out


def may_receive(principal: Principal, kind: str) -> bool:
    if kind == "invoice":
        return Role.BILLING in principal.roles
    return bool(principal.roles & {Role.SHIPPING, Role.BILLING})


__all__ = [
    "CustomerView",
    "DocSnap",
    "Milestone",
    "ShipSnap",
    "Snapshot",
    "changes",
    "customer_view",
    "headline",
    "may_receive",
    "render",
    "snapshot",
]
