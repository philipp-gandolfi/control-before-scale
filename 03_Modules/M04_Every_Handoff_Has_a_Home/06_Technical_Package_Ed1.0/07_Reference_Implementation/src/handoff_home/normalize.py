"""Normalization at the shared ingestion boundary.

Customer orders arrive by EDI, by email after an authorized extraction or
through the portal. Partner events arrive by a native platform path, an
agreed API or EDI profile or a portal capture. Each path has its own field
names. The field maps below are proposed boundaries with MODEL payloads.
The native field names are fictional on purpose: they are not CargoWise
fields and must not be copied into a mapping sheet.

Every path ends in the same objects, OrderSubmission and Observation. The
envelope comes from the channel adapter and is trusted: verified
organization or authenticated source, transport message ID and receive
time. The payload is content from the sender and is never trusted for
identity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from .canon import Canon
from .identity import OrderKey, canonical_json, normalize_customer_order_id, payload_hash, sha256_hex
from .timefmt import TimeError, iso_z, parse_compact, parse_iso, to_minute

_EQUIPMENT = re.compile(r"[A-Z]{4}[0-9]{7}")


class NormalizationError(ValueError):
    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True)
class OrderSubmission:
    channel: str
    verified_org: str
    claimed_org: str | None
    transport_message_id: str
    received_at: datetime
    namespace: str
    customer_order_id: str
    facts: dict[str, Any]
    facts_hash: str
    payload_hash: str
    extraction: dict[str, Any] | None

    def key(self) -> OrderKey:
        return OrderKey(self.verified_org, self.namespace, self.customer_order_id)


@dataclass(frozen=True)
class Observation:
    path: str
    authenticated_source: str
    claimed_source: str | None
    transport_message_id: str
    path_ref: str | None
    received_at: datetime
    payload_hash: str
    booking_ref: str
    leg_id: str
    equipment_id: str
    kind: str
    place: str
    classifier: str
    occurred_at: datetime
    occurred_at_raw: str
    authorizer: str
    pod_id: str


def _require(payload: dict[str, Any], field: str) -> Any:
    value = payload.get(field)
    if value is None or (isinstance(value, str) and not value.strip()):
        raise NormalizationError("MISSING_FIELD", field)
    return value


def _text(value: Any) -> str:
    return str(value).strip()


def normalize_equipment_id(raw: Any) -> str:
    value = re.sub(r"[\s-]", "", str(raw)).upper()
    if not _EQUIPMENT.fullmatch(value):
        raise NormalizationError("EQUIPMENT_UNREADABLE", str(raw))
    return value


def facts_hash(facts: dict[str, Any]) -> str:
    return sha256_hex(canonical_json(facts))


# customer orders ----------------------------------------------------------

def _facts(canon: Canon, quote_id: Any, quote_edition: Any, equipment_type: Any, equipment_id: Any,
           pickup: Any, delivery: Any, consignee: Any) -> dict[str, Any]:
    kind = canon.equipment_type_alias(_text(equipment_type))
    if kind is None:
        raise NormalizationError("UNKNOWN_EQUIPMENT_TYPE", _text(equipment_type))
    try:
        edition = int(str(quote_edition).strip())
    except ValueError as exc:
        raise NormalizationError("QUOTE_EDITION_UNREADABLE", str(quote_edition)) from exc
    return {
        "quote_id": _text(quote_id).upper(),
        "quote_edition": edition,
        "equipment_type": kind,
        "equipment_id": normalize_equipment_id(equipment_id),
        "pickup_place": canon.place_alias(_text(pickup)),
        "delivery_place": canon.place_alias(_text(delivery)),
        "consignee_id": _text(consignee).upper(),
    }


def _order_edi(canon: Canon, p: dict[str, Any]) -> tuple[str | None, str, dict[str, Any]]:
    quote, _, edition = _text(_require(p, "quote")).partition("/")
    if not edition:
        raise NormalizationError("QUOTE_EDITION_UNREADABLE", quote)
    units = _require(p, "equipment")
    if not isinstance(units, list) or len(units) != 1:
        raise NormalizationError("ONE_CONTAINER_PER_ORDER", "edi equipment list")
    unit = units[0]
    facts = _facts(canon, quote, edition, unit.get("type", ""), unit.get("id", ""),
                   _require(p, "pickup"), _require(p, "deliver_to"), _require(p, "consignee"))
    return p.get("buyer_org"), _require(p, "po_number"), facts


def _order_email(canon: Canon, p: dict[str, Any]) -> tuple[str | None, str, dict[str, Any]]:
    facts = _facts(canon, _require(p, "quote_id"), _require(p, "quote_edition"), _require(p, "container_type"),
                   _require(p, "container_number"), _require(p, "pickup_location"),
                   _require(p, "delivery_location"), _require(p, "consignee"))
    return p.get("organization"), _require(p, "purchase_order"), facts


def _order_portal(canon: Canon, p: dict[str, Any]) -> tuple[str | None, str, dict[str, Any]]:
    facts = _facts(canon, _require(p, "quote_id"), _require(p, "quote_edition"), _require(p, "container_type"),
                   _require(p, "container_no"), _require(p, "pickup"), _require(p, "delivery"),
                   _require(p, "consignee"))
    return None, _require(p, "po"), facts


_ORDER_PARSERS: dict[str, Callable[[Canon, dict[str, Any]], tuple[str | None, str, dict[str, Any]]]] = {
    "edi": _order_edi,
    "email": _order_email,
    "portal": _order_portal,
}


def normalize_order(envelope: dict[str, Any], payload: dict[str, Any], canon: Canon) -> OrderSubmission:
    channel = _require(envelope, "channel")
    parser = _ORDER_PARSERS.get(channel)
    if parser is None:
        raise NormalizationError("UNKNOWN_CHANNEL", str(channel))
    try:
        received_at = parse_iso(envelope.get("received_at"))
    except TimeError as exc:
        raise NormalizationError(exc.reason, "received_at") from exc
    claimed_org, raw_po, facts = parser(canon, payload)
    return OrderSubmission(
        channel=channel,
        verified_org=_require(envelope, "verified_org"),
        claimed_org=_text(claimed_org) if claimed_org else None,
        transport_message_id=_require(envelope, "transport_message_id"),
        received_at=received_at,
        namespace="PO",
        customer_order_id=normalize_customer_order_id(str(raw_po)),
        facts=facts,
        facts_hash=facts_hash(facts),
        payload_hash=payload_hash(payload),
        extraction=envelope.get("extraction"),
    )


# partner events -----------------------------------------------------------

def _event_native(p: dict[str, Any]) -> dict[str, Any]:
    time = parse_iso(_require(p, "EventTimeUTC"))
    return {
        "path_ref": p.get("NativeEventRef"),
        "claimed_source": p.get("SenderCode"),
        "booking_ref": _require(p, "TransportOrderRef"),
        "leg": _require(p, "LegCode"),
        "equipment": _require(p, "ContainerNo"),
        "kind": _require(p, "EventCode"),
        "classifier": _require(p, "EventType"),
        "place": _require(p, "LocationCode"),
        "time": time,
        "time_raw": p["EventTimeUTC"],
        "authorizer": p.get("Authorizer", ""),
        "pod_id": p.get("PodRef", ""),
    }


def _event_api_edi(p: dict[str, Any]) -> dict[str, Any]:
    time = parse_compact(_require(p, "event_datetime"), p.get("event_tz"))
    return {
        "path_ref": p.get("interchange_ref"),
        "claimed_source": p.get("sender"),
        "booking_ref": _require(p, "booking_ref"),
        "leg": _require(p, "leg"),
        "equipment": _require(p, "equipment"),
        "kind": _require(p, "status_code"),
        "classifier": _require(p, "classifier"),
        "place": _require(p, "location"),
        "time": time,
        "time_raw": f"{p['event_datetime']} {p.get('event_tz')}",
        "authorizer": p.get("authorizer", ""),
        "pod_id": p.get("pod_id", ""),
    }


def _event_portal(p: dict[str, Any]) -> dict[str, Any]:
    local = _text(_require(p, "local_time"))
    offset = p.get("utc_offset")
    if not isinstance(offset, str) or not offset.strip():
        raise TimeError("TIME_WITHOUT_ZONE")
    time = parse_iso(local + offset.strip())
    return {
        "path_ref": p.get("capture_id"),
        "claimed_source": p.get("partner"),
        "booking_ref": _require(p, "job_no"),
        "leg": _require(p, "leg"),
        "equipment": _require(p, "unit"),
        "kind": _require(p, "event"),
        "classifier": _require(p, "status"),
        "place": _require(p, "where"),
        "time": time,
        "time_raw": f"{local} {offset}",
        "authorizer": p.get("authorizer", ""),
        "pod_id": p.get("pod_id", ""),
    }


_EVENT_PARSERS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "native": _event_native,
    "api_edi": _event_api_edi,
    "portal": _event_portal,
}


def normalize_observation(envelope: dict[str, Any], payload: dict[str, Any], canon: Canon) -> Observation:
    path = _require(envelope, "path")
    parser = _EVENT_PARSERS.get(path)
    if parser is None:
        raise NormalizationError("UNKNOWN_PATH", str(path))
    try:
        received_at = parse_iso(envelope.get("received_at"))
        common = parser(payload)
    except TimeError as exc:
        raise NormalizationError(exc.reason) from exc
    kind = canon.kind_alias(_text(common["kind"]))
    if kind is None:
        raise NormalizationError("UNKNOWN_KIND", _text(common["kind"]))
    classifier = canon.classifier_alias(_text(common["classifier"]))
    if classifier is None:
        raise NormalizationError("UNKNOWN_CLASSIFIER", _text(common["classifier"]))
    claimed = common["claimed_source"]
    return Observation(
        path=path,
        authenticated_source=_require(envelope, "authenticated_source"),
        claimed_source=canon.partner_alias(_text(claimed)) if claimed else None,
        transport_message_id=_require(envelope, "transport_message_id"),
        path_ref=_text(common["path_ref"]) if common["path_ref"] else None,
        received_at=received_at,
        payload_hash=payload_hash(payload),
        booking_ref=_text(common["booking_ref"]).upper(),
        leg_id=canon.leg_alias(_text(common["leg"])),
        equipment_id=normalize_equipment_id(common["equipment"]),
        kind=kind,
        place=canon.place_alias(_text(common["place"])),
        classifier=classifier,
        occurred_at=to_minute(common["time"]),
        occurred_at_raw=str(common["time_raw"]),
        authorizer=_text(common["authorizer"]).casefold(),
        pod_id=_text(common["pod_id"]).upper(),
    )


# parity -------------------------------------------------------------------

PARITY_FIELDS = (
    "org_id",
    "namespace",
    "customer_order_id",
    "booking_ref",
    "leg_id",
    "equipment_id",
    "kind",
    "place",
    "classifier",
    "occurred_at",
    "source",
)

PARITY_RATIONALE = {
    "org_id": "binds the event to the verified organization",
    "namespace": "part of the order key",
    "customer_order_id": "part of the order key",
    "booking_ref": "the assignment that binds a partner to one leg of one order",
    "leg_id": "the assigned leg",
    "equipment_id": "the container the event is about",
    "kind": "what happened",
    "place": "where it happened, checked against the agreed facility",
    "classifier": "actual versus planned",
    "occurred_at": "when it happened, UTC at minute precision",
    "source": "who reported it, after authentication",
}

EXCLUDED_FROM_PARITY = {
    "path": "differs by design and is recorded, not compared",
    "transport_message_id": "private and path-specific, kept for audit",
    "path_ref": "path-specific capture or interchange reference, kept for audit",
    "received_at": "arrival time differs by path",
    "payload_hash": "raw formats differ by path",
    "occurred_at_raw": "raw time text differs by path, kept for audit",
}


def parity_fields(key: OrderKey, obs: Observation) -> dict[str, str]:
    return {
        "org_id": key.org_id,
        "namespace": key.namespace,
        "customer_order_id": key.customer_order_id,
        "booking_ref": obs.booking_ref,
        "leg_id": obs.leg_id,
        "equipment_id": obs.equipment_id,
        "kind": obs.kind,
        "place": obs.place,
        "classifier": obs.classifier,
        "occurred_at": iso_z(obs.occurred_at),
        "source": obs.authenticated_source,
    }


def parity_hash(key: OrderKey, obs: Observation) -> str:
    return sha256_hex(canonical_json(parity_fields(key, obs)))
