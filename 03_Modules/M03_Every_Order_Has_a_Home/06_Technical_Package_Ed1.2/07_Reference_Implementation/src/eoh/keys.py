"""Identity and normalization: one business order per verified organization, namespace and order ID."""

from __future__ import annotations

import re
from collections.abc import Mapping

from .model import Facts, OrderKey, OrderLine

_ORDER_ID = re.compile(r"[A-Z0-9][A-Z0-9\-/._]{0,34}")
_LOCODE = re.compile(r"[A-Z]{2}[A-Z2-9]{3}")
_QUOTE_ID = re.compile(r"[A-Z0-9][A-Z0-9\-]{0,34}")


def normalize_order_id(raw: str) -> str:
    """Upper case, no whitespace, printable ASCII only. Message IDs are never used here."""
    value = re.sub(r"\s+", "", raw.strip().upper())
    if not _ORDER_ID.fullmatch(value):
        raise ValueError(f"customer order ID {raw!r} is empty or has unsupported characters")
    return value


def normalize_locode(raw: str, aliases: Mapping[str, str] | None = None) -> str:
    """UN/LOCODE: two-letter country code and three characters, after the approved alias list."""
    value = re.sub(r"\s+", "", raw.strip().upper())
    if aliases and value in aliases:
        value = aliases[value]
    if not _LOCODE.fullmatch(value):
        raise ValueError(f"location {raw!r} is not a UN/LOCODE")
    return value


def normalize_facts(facts: Facts, aliases: Mapping[str, str] | None = None) -> Facts:
    if not facts.lines:
        raise ValueError("an order needs at least one line")
    numbers = [line.line_no for line in facts.lines]
    if len(set(numbers)) != len(numbers):
        raise ValueError("line numbers must be unique")
    lines = []
    for line in facts.lines:
        if line.containers < 1:
            raise ValueError(f"line {line.line_no} has no containers")
        lines.append(
            OrderLine(
                line_no=line.line_no,
                containers=line.containers,
                equipment=line.equipment.strip().upper(),
                ready_date=line.ready_date,
                pickup=line.pickup.strip().upper(),
            )
        )
    quote_id = facts.quote_id.strip().upper() if facts.quote_id else None
    if quote_id is not None and not _QUOTE_ID.fullmatch(quote_id):
        raise ValueError(f"quote reference {facts.quote_id!r} has unsupported characters")
    return Facts(
        quote_id=quote_id,
        quote_edition=facts.quote_edition,
        origin=normalize_locode(facts.origin, aliases),
        destination=normalize_locode(facts.destination, aliases),
        delivery_to=facts.delivery_to.strip().upper(),
        lines=tuple(sorted(lines, key=lambda item: item.line_no)),
    )


def order_key(org_id: str, customer_order_id: str, namespace: str = "PO") -> OrderKey:
    return OrderKey(org_id=org_id, namespace=namespace, customer_order_id=normalize_order_id(customer_order_id))
