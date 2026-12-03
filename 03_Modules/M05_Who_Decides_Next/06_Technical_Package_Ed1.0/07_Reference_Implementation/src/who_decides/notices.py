"""One operational voice per shipment.

The current Shipment Owner, or a deputy who has accepted the file, sends the
operational update: the last verified fact, the action underway and the time of
the next update. Price, scope and terms belong to the Account Owner. A second
draft on the same fact goes to review, and a retry never creates a second
customer fact. In the pilot a person approves every customer draft.
"""

from __future__ import annotations

import re

from dataclasses import dataclass
from datetime import datetime

from . import authority
from .roster import Roster

MONEY = re.compile(r"(?:USD|US\$|EUR|CHF|\$)\s?\d")


def record_fact(subject) -> str:
    """The fact the record supports: a shipment's last verified milestone, or an order's receipt state."""
    if hasattr(subject, "verified_fact"):
        return subject.verified_fact()
    return "RECEIVED_NOT_ACCEPTED" if subject.acceptance is None else "ACCEPTED"


@dataclass
class Notice:
    id: str
    shipment_id: str
    kind: str
    sender: str
    fact_key: str
    last_verified: str
    underway: str
    next_update_at: datetime | None
    recipient: str
    created: datetime
    state: str = "DRAFT"
    reason: str = ""
    sent_at: datetime | None = None

    @property
    def content(self) -> tuple:
        return (self.last_verified, self.underway, self.next_update_at)


class NoticeDesk:
    """Drafts, reviews and sends customer notices under the voice rules."""

    def __init__(self, roster: Roster):
        self.roster = roster
        self.notices: list = []

    def draft(self, shipment, sender: str, kind: str, last_verified: str, underway: str,
              next_update_at: datetime | None, recipient: str, at: datetime, commercial: bool = False) -> Notice:
        """Draft one notice. The state tells whether it may go out.

        The fact and the duplicate key come from the record, not from the drafter:
        the draft must state the record's fact, and two drafts on the same fact
        share one key.
        """
        verified_fact = record_fact(shipment)
        fact_key = f"{shipment.id}|{kind}|{verified_fact}"
        notice = Notice(f"NTC-{len(self.notices) + 1:03d}", shipment.id, kind,
                        sender, fact_key, last_verified, underway, next_update_at, recipient, at)
        for earlier in self.notices:
            if (earlier.shipment_id, earlier.kind, earlier.fact_key, earlier.recipient) == \
                    (notice.shipment_id, kind, fact_key, recipient) and earlier.state != "BLOCKED":
                if earlier.sender == sender and earlier.content == notice.content:
                    return earlier
                notice.state, notice.reason = "REVIEW", "second draft on the same fact"
                self.notices.append(notice)
                return notice
        notice.state, notice.reason = self._screen(shipment, sender, kind, last_verified, underway,
                                                    next_update_at, at, verified_fact, commercial)
        self.notices.append(notice)
        return notice

    def _screen(self, shipment, sender, kind, last_verified, underway, next_update_at, at,
                verified_fact, commercial) -> tuple:
        if kind == "RECEIPT":
            if not self.roster.holds(sender, "ORDER_INTAKE"):
                return "BLOCKED", "only intake sends a receipt notice"
            if last_verified != verified_fact:
                return "BLOCKED", "the receipt notice must state the order's own state"
            return "DRAFT", "receipt notice by intake"
        if commercial or MONEY.search(f"{last_verified} {underway}"):
            return "BLOCKED", "price, scope and terms go through the Account Owner"
        ruling = authority.check(self.roster, sender, "PUBLISH_OPERATIONAL_UPDATE", shipment=shipment)
        if not ruling.allowed:
            return "BLOCKED", ruling.reason
        if last_verified != verified_fact:
            return "BLOCKED", "the update must state the last verified fact"
        if next_update_at is None or next_update_at <= at:
            return "BLOCKED", "the update must name a future next-update time"
        return "DRAFT", "owner's operational update"

    def send(self, notice: Notice, approver: str, at: datetime) -> str:
        """A person approves and sends a draft. Sending twice changes nothing."""
        if notice.state == "SENT":
            return "ALREADY_SENT"
        if notice.state != "DRAFT":
            return notice.state
        if approver != notice.sender:
            return "NOT_APPROVED"
        notice.state, notice.sent_at = "SENT", at
        return "SENT"

    def customer_visible(self, shipment_id: str) -> list:
        return [n for n in self.notices if n.shipment_id == shipment_id and n.state == "SENT"]
