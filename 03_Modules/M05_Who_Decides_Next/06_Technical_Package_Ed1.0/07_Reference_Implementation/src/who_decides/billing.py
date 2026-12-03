"""Invoice events, billing readiness and Finance release.

A shipment can have several invoice events. Each event has its own evidence:
freight charges after a verified departure, destination charges after a
verified delivery and a verified proof of delivery. Billing-ready creates a
task for Finance, never an invoice. Only a Finance Approver who did not operate
the file releases an event, once, to the authorized billing contact.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from . import authority
from .roster import Roster

PREREQUISITES = {
    "FREIGHT": ("ORDER_ACCEPTED", "DEPARTED"),
    "DESTINATION": ("DELIVERED", "POD_VERIFIED"),
}


@dataclass
class InvoiceEvent:
    id: str
    kind: str
    shipment_id: str
    charges: tuple
    state: str = "OPEN"
    ready_at: datetime | None = None
    released_at: datetime | None = None
    released_by: str | None = None
    recipient: str | None = None

    @property
    def amount(self) -> int:
        return sum(c.amount for c in self.charges)


def missing_prerequisites(event: InvoiceEvent, shipment) -> list:
    """Evidence still missing for this event."""
    have = set(shipment.milestones)
    if shipment.order_accepted:
        have.add("ORDER_ACCEPTED")
    if shipment.pod_state in ("VERIFIED", "RELEASED"):
        have.add("POD_VERIFIED")
    return [p for p in PREREQUISITES[event.kind] if p not in have]


def accruals_matched(accruals: dict, codes) -> bool:
    """Every charge that carries a supplier cost has an accrual, matched within tolerance."""
    for code in codes:
        line = accruals.get(code)
        if not line or abs(line["invoiced"] - line["accrued"]) > line["tolerance_usd"]:
            return False
    return True


class Billing:
    """Keeps invoice events and their release audit."""

    def __init__(self, roster: Roster, queue, finance_desk: str = "HOU-FIN"):
        self.roster = roster
        self.queue = queue
        self.finance_desk = finance_desk
        self.events: dict = {}
        self.audit: list = []
        self.shipments: dict = {}
        self.scope: dict = {}

    def open_events(self, shipment, quote, invoice_ids: dict) -> list:
        """One event per invoice kind on the accepted quote."""
        created = []
        for kind in PREREQUISITES:
            charges = quote.charges_for(kind)
            event = InvoiceEvent(invoice_ids[kind], kind, shipment.id, charges)
            self.events[event.id] = event
            self.shipments[shipment.id] = shipment
            self.scope[event.id] = {(c.code, c.amount) for c in charges}
            created.append(event)
        return created

    def mark_ready(self, actor: str, event: InvoiceEvent, shipment, accruals: dict,
                   at: datetime, due: datetime) -> str:
        ruling = authority.check(self.roster, actor, "MARK_BILLING_READY")
        if not ruling.allowed:
            return "DENIED"
        if shipment is not self.shipments.get(event.shipment_id) or missing_prerequisites(event, shipment):
            return "NOT_READY"
        if any((c.code, c.amount) not in self.scope[event.id] for c in event.charges):
            return "NOT_READY"
        if not accruals_matched(accruals, [c.code for c in event.charges if c.accrual]):
            return "ACCRUAL_MISMATCH"
        if event.state != "OPEN":
            return event.state
        event.state, event.ready_at = "READY", at
        approver = self.roster.holder_or_deputy("FINANCE_RELEASE", "branch:HOU")
        deputy = self.roster.mandate_deputy(approver, "FINANCE_RELEASE", "branch:HOU")
        self.queue.open("RELEASE_INVOICE", shipment.id, self.finance_desk, approver, deputy, due, at,
                        dedupe_key=f"release|{event.id}")
        return "READY"

    def release(self, actor: str, event: InvoiceEvent, shipment, recipient: str,
                billing_contacts, at: datetime) -> str:
        if event.state == "RELEASED":
            return "ALREADY_RELEASED"
        own = self.shipments.get(event.shipment_id)
        if shipment is not own:
            self.audit.append((at, actor, event.id, recipient, "DENIED", "the shipment is not the event's own"))
            return "DENIED"
        if missing_prerequisites(event, own):
            self.audit.append((at, actor, event.id, recipient, "DENIED", "the event's evidence is missing"))
            return "DENIED"
        ruling = authority.check(self.roster, actor, "RELEASE_INVOICE", shipment=own, event=event,
                                 recipient=recipient, billing_contacts=billing_contacts)
        self.audit.append((at, actor, event.id, recipient, ruling.outcome, ruling.reason))
        if not ruling.allowed:
            return "DENIED"
        event.state, event.released_at, event.released_by, event.recipient = "RELEASED", at, actor, recipient
        return "RELEASED"
