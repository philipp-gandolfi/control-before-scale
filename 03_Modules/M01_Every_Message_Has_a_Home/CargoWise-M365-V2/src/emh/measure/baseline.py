"""The pre-period baseline from Message Trace (Design 6.2; C6 v2): transport volume only, as aggregates.

Message Trace shows when a message was received, its sender and recipient, the first 256 characters of its subject
and its delivery status, but no body and no handling history (F16). So the baseline can say how much mail reached the
pilot mailboxes, never how many status inquiries, owners or touches there were; those are `unknown` for the pre-period
and are measured in the `report` and `shadow` weeks.

Per day in the branch zone, mailbox code, team code and category it counts:
- `messages`: distinct messages (the Message-ID is hashed in memory and dropped), `legs`: recipient rows, which are not
  emails; a group expansion row (`Expanded`) is counted apart and never added to the member deliveries;
- `outcomes` by delivery status, and `unknown` for a row whose status says nothing yet;
- `mixed`: messages that also went to recipients outside the pilot mailboxes. A message to two pilot mailboxes counts
  in both, so the totals across mailboxes are not additive, and the output says so.
Coverage: every day of the queried range is listed, a day without rows with zeros, because it was queried; a day
outside the range is missing, never zero. A day that ends within the ingestion lag of the query is provisional and
is queried again. Categories: `inbound_external`, `inbound_internal` (from one of Kinward Freight's own domains), `outbound`.

Addresses, subjects, domains, IPs and message IDs are read in memory only; none of them, and no hash of one, is in
the output. The time of the query is the operator's (no clock, O13).
"""

import csv
import datetime as dt
import hashlib
import io
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from emh.domain import window

LAG = dt.timedelta(hours=24)  # Message Trace's ingestion lag: a younger day is provisional
OUTCOMES = {"delivered": "delivered", "failed": "failed", "pending": "pending", "quarantined": "quarantined",
            "filteredasspam": "filtered_as_spam", "expanded": "expanded"}  # fmt: skip
UNKNOWN = frozenset({"", "none", "gettingstatus"})
COLUMNS = ("received", "senderaddress", "recipientaddress", "status", "messageid")


class TraceError(ValueError):
    """A trace file without the columns the baseline needs."""


@dataclass(slots=True)
class _Cell:
    messages: set[str] = field(default_factory=set)
    mixed: set[str] = field(default_factory=set)
    legs: int = 0
    expanded: int = 0
    unknown: int = 0
    outcomes: Counter[str] = field(default_factory=Counter)

    def doc(self) -> dict[str, Any]:
        return {"messages": len(self.messages), "legs": self.legs, "expanded": self.expanded, "unknown": self.unknown,
                "mixed": len(self.mixed), "outcomes": dict(sorted(self.outcomes.items()))}  # fmt: skip


def read(text: str) -> list[dict[str, str]]:
    """The rows of a Message Trace CSV with its column names folded; the columns the baseline needs must be there."""
    rows = list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))
    names = {k.strip().casefold() for k in (rows[0] if rows else {})}
    if rows and not set(COLUMNS) <= names:
        raise TraceError(f"the trace lacks {', '.join(sorted(set(COLUMNS) - names))}")
    return [{k.strip().casefold(): (v or "").strip() for k, v in row.items() if k} for row in rows]


def _domain(address: str) -> str:
    return address.rsplit("@", 1)[-1].casefold() if "@" in address else ""


def _received(value: str) -> dt.datetime | None:
    try:
        at = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return at.replace(tzinfo=dt.UTC) if at.tzinfo is None else at  # Message Trace answers in UTC (F16)


def aggregate(
    rows: Iterable[Mapping[str, str]],
    *,
    mailboxes: Mapping[str, str],  # address, folded -> mailbox code
    teams: Mapping[str, str],  # mailbox code -> team code
    internal: frozenset[str],  # Kinward Freight's own domains
    zone_name: str,
    first: dt.date,
    last: dt.date,
    queried_at: dt.datetime,
) -> dict[str, Any]:
    zone = window.zone(zone_name)
    boxes = {a.casefold(): c for a, c in mailboxes.items()}
    cells: dict[tuple[str, str, str], _Cell] = {}
    recipients: dict[str, set[bool]] = {}  # hashed message -> whether each recipient is a pilot mailbox
    unread = outside = unrelated = 0
    for row in rows:
        at = _received(row.get("received", ""))
        if at is None:
            unread += 1
            continue
        day = at.astimezone(zone).date()
        if not first <= day <= last:
            outside += 1
            continue
        sender, recipient = row.get("senderaddress", "").casefold(), row.get("recipientaddress", "").casefold()
        message = hashlib.sha256(row.get("messageid", "").encode("utf-8")).hexdigest()  # in memory, never written
        status = row.get("status", "").replace(" ", "").casefold()
        if status != "expanded":  # a group expansion row is no delivery and no recipient (Design 6.2; EM23 G-F102)
            recipients.setdefault(message, set()).add(recipient in boxes)
        targets = []
        if recipient in boxes:
            targets.append((boxes[recipient], "inbound_internal" if _domain(sender) in internal else "inbound_external"))
        if sender in boxes:
            targets.append((boxes[sender], "outbound"))
        if not targets:
            unrelated += 1
        for code, category in targets:
            cell = cells.setdefault((day.isoformat(), code, category), _Cell())
            if status == "expanded":
                cell.expanded += 1
                continue
            cell.messages.add(message)
            cell.legs += 1
            if status in UNKNOWN:
                cell.unknown += 1
            else:
                cell.outcomes[OUTCOMES.get(status, "other")] += 1
    for cell in cells.values():
        cell.mixed = {m for m in cell.messages if recipients.get(m) == {True, False}}
    days = [first + dt.timedelta(days=i) for i in range((last - first).days + 1)]
    out: list[dict[str, Any]] = []
    for day in days:
        end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time(), tzinfo=zone)
        provisional = end > queried_at - LAG
        for code in sorted(set(boxes.values())):
            for category in ("inbound_external", "inbound_internal", "outbound"):
                cell = cells.get((day.isoformat(), code, category), _Cell())
                out.append({"day": day.isoformat(), "mailbox_code": code, "team_code": teams.get(code), "category": category,
                            "provisional": provisional, **cell.doc()})  # fmt: skip
    return {
        "zone": zone_name,
        "coverage": {"first": first.isoformat(), "last": last.isoformat(), "days": len(days)},
        "rows": {"unreadable_time": unread, "outside_coverage": outside, "not_a_pilot_mailbox": unrelated},
        "additive": False,  # a message to two pilot mailboxes counts in both
        "unknown_measures": ["status_inquiries", "owners", "touches"],
        "cells": out,
    }
