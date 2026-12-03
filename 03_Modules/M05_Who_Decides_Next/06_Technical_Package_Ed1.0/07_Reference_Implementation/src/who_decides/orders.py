"""Quotes, receipts and order acceptance.

Received is not accepted, and accepted is not booked. Every submission becomes
a receipt linked to one order candidate. A material difference between two
submissions opens a conflict, and an open conflict blocks acceptance. A PO
match alone never accepts anything.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from . import authority, canon

MATERIAL_FIELDS = ("incoterm", "named_place", "equipment", "quote_id", "quote_version")


@dataclass(frozen=True)
class Charge:
    code: str
    text: str
    amount: int
    event: str
    accrual: bool = True


@dataclass(frozen=True)
class QuoteVersion:
    quote_id: str
    version: int
    kind: str
    status: str
    author: str | None
    approver: str | None
    price_exception: bool
    calculation_ref: str | None
    read_back: bool
    valid_through: date | None
    charges: tuple
    missing_charges: tuple
    incoterm: str
    named_place: str
    equipment: str
    currency: str

    @property
    def total(self) -> int:
        return sum(c.amount for c in self.charges)

    def charges_for(self, event: str) -> tuple:
        return tuple(c for c in self.charges if c.event == event)


def quote_book_from_canon() -> dict:
    """Every version of the MODEL quote, keyed by (quote id, version)."""
    case = canon.load("case")
    quote = case["quote"]
    all_charges = tuple(Charge(**c) for c in quote["charges"])
    book = {}
    for raw in quote["versions"]:
        omitted = tuple(raw.get("charges_omitted", ()))
        charges = tuple(c for c in all_charges if c.code not in omitted)
        missing = tuple(code for code in quote["required_charges"]
                        if code not in {c.code for c in charges})
        book[(quote["id"], raw["version"])] = QuoteVersion(
            quote_id=quote["id"], version=raw["version"], kind=raw["kind"], status=raw["status"],
            author=raw.get("author"), approver=raw.get("approver"),
            price_exception=raw.get("price_exception", False),
            calculation_ref=raw.get("calculation_ref"), read_back=raw.get("read_back", False),
            valid_through=date.fromisoformat(raw["valid_through"]) if raw.get("valid_through") else None,
            charges=charges, missing_charges=missing,
            incoterm=quote["incoterm"], named_place=quote["named_place"], equipment=case["equipment"],
            currency=quote["currency"],
        )
    return book


@dataclass
class Receipt:
    id: str
    channel: str
    customer: str
    po: str
    fields: dict
    text: str
    received_at: datetime


@dataclass
class Conflict:
    field: str
    values: tuple
    resolved_by: str | None = None


@dataclass
class Acceptance:
    by: str
    at: datetime
    quote_id: str
    quote_version: int
    scope: dict


@dataclass
class OrderCandidate:
    id: str
    customer: str
    po: str
    fields: dict
    receipts: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)
    acceptance: Acceptance | None = None

    @property
    def open_conflicts(self) -> list:
        return [c for c in self.conflicts if c.resolved_by is None]

    @property
    def state(self) -> str:
        if self.acceptance:
            return "ACCEPTED"
        return "CONFLICT" if self.open_conflicts else "RECEIVED"


def receipt_from_canon(step_id: str, received_at: datetime) -> Receipt:
    raw = canon.load("case")["receipts"][step_id]
    return Receipt(id=raw["id"], channel=raw["channel"], customer=raw["customer"], po=raw["po"],
                   fields=dict(raw["fields"]), text=raw["text"], received_at=received_at)


class Intake:
    """Links every submission to one candidate per customer and PO."""

    def __init__(self, order_ids: dict | None = None):
        self.candidates: dict = {}
        self._order_ids = order_ids or {}

    def receive(self, receipt: Receipt) -> tuple:
        """Link a receipt. Returns (candidate, outcome)."""
        key = (receipt.customer, receipt.po)
        candidate = self.candidates.get(key)
        if candidate is None:
            order_id = self._order_ids.get(key, f"O-{receipt.customer}-{receipt.po}")
            candidate = OrderCandidate(order_id, receipt.customer, receipt.po, dict(receipt.fields))
            candidate.receipts.append(receipt)
            self.candidates[key] = candidate
            return candidate, "CANDIDATE_OPENED"
        if any(r.id == receipt.id for r in candidate.receipts):
            return candidate, "ALREADY_LINKED"
        candidate.receipts.append(receipt)
        if receipt.channel == "CONFIRMATION":
            return candidate, self._apply_confirmation(candidate, receipt)
        if candidate.acceptance is not None:
            return candidate, "LINKED_AFTER_ACCEPTANCE"
        opened = False
        for name in MATERIAL_FIELDS:
            if name not in receipt.fields or name not in candidate.fields:
                continue
            ours, theirs = candidate.fields[name], receipt.fields[name]
            if ours != theirs and not any(c.field == name and c.resolved_by is None
                                          for c in candidate.conflicts):
                candidate.conflicts.append(Conflict(name, (ours, theirs)))
                opened = True
        return candidate, "CONFLICT" if opened else "LINKED_DUPLICATE"

    @staticmethod
    def _apply_confirmation(candidate: OrderCandidate, receipt: Receipt) -> str:
        resolved = 0
        for conflict in candidate.open_conflicts:
            value = receipt.fields.get(conflict.field)
            if value in conflict.values:
                candidate.fields[conflict.field] = value
                conflict.resolved_by = receipt.id
                resolved += 1
        if candidate.open_conflicts:
            return "PARTLY_RESOLVED" if resolved else "NOT_RESOLVED"
        return "RESOLVED"


def accept(roster, candidate: OrderCandidate, actor: str, at: datetime, quote: QuoteVersion | None,
           local_day: date, desk: str) -> authority.Ruling:
    """Accept an order against an exact quote version, if the rules allow."""
    ruling = authority.check(roster, actor, "ACCEPT_ORDER", order=candidate, quote=quote,
                             local_day=local_day, desk=desk)
    if ruling.allowed:
        candidate.acceptance = Acceptance(
            by=actor, at=at, quote_id=quote.quote_id, quote_version=quote.version,
            scope={f: candidate.fields.get(f) for f in ("incoterm", "named_place", "equipment")},
        )
    return ruling
