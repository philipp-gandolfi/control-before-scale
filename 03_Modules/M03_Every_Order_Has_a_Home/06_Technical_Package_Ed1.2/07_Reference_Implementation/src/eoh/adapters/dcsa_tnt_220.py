"""Map DCSA Track & Trace 2.2.0 events to Evidence.

Field names follow the DCSA Track & Trace 2.2 interface standard and its event naming convention.
The pinned carrier profile decides which events, classifiers and fields a carrier actually supplies;
anything this adapter cannot map is returned with a reason and never guessed
(05_Working_Files/Carrier_Profile.csv, 05_Working_Files/DCSA_Event_Map.csv).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from ..model import Classifier, Evidence, EvidenceKind, require_utc

UTC = timezone.utc

_CLASSIFIERS = {c.value: c for c in Classifier}


@dataclass(frozen=True)
class Mapped:
    evidence: Evidence | None
    reason: str


def parse_time(value: Any, name: str) -> datetime:
    """RFC 3339 with an explicit offset; converted to UTC. A time without offset is rejected."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} is missing")
    text = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError(f"{name} has no offset: {value!r}")
    return parsed.astimezone(UTC)


def _booking_ref(event: Mapping[str, Any]) -> str | None:
    if event.get("eventType") == "SHIPMENT" and event.get("documentTypeCode") == "BKG":
        doc = event.get("documentID")
        return str(doc) if doc else None
    for ref in event.get("documentReferences") or []:
        if ref.get("documentReferenceType") == "BKG" and ref.get("documentReferenceValue"):
            return str(ref["documentReferenceValue"])
    return None


def _location(event: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """The UN/LOCODE of the event: from the transport call or from the event location.

    In 2.2.0 both are optional on an equipment event, so either may carry the code alone. When
    both carry one and they differ, the event is not guessed: it is refused with the reason.
    """
    call = event.get("transportCall") or {}
    from_call = call.get("UNLocationCode") or (call.get("location") or {}).get("UNLocationCode")
    from_event = (event.get("eventLocation") or {}).get("UNLocationCode")
    codes = {str(code).upper() for code in (from_call, from_event) if code}
    if len(codes) > 1:
        return None, "transport call and event location name different places"
    return (codes.pop() if codes else None), None


def to_evidence(event: Mapping[str, Any], publisher: str, received_at: datetime) -> Mapped:
    require_utc(received_at, "received_at")
    event_type = event.get("eventType")
    event_id = event.get("eventID")
    if not event_id:
        return Mapped(None, "no eventID: the event cannot be applied once")
    classifier = _CLASSIFIERS.get(str(event.get("eventClassifierCode")))
    if classifier is None:
        return Mapped(None, f"unknown eventClassifierCode {event.get('eventClassifierCode')!r}")
    kind: EvidenceKind | None = None
    if event_type == "SHIPMENT":
        if event.get("shipmentEventTypeCode") == "CONF" and event.get("documentTypeCode") == "BKG":
            kind = EvidenceKind.BOOKING_CONFIRMED
    elif event_type == "TRANSPORT":
        kind = {"DEPA": EvidenceKind.DEPARTURE, "ARRI": EvidenceKind.ARRIVAL}.get(str(event.get("transportEventTypeCode")))
    elif event_type == "EQUIPMENT":
        code = str(event.get("equipmentEventTypeCode"))
        laden = event.get("emptyIndicatorCode") == "LADEN"
        if code == "LOAD" and laden:
            kind = EvidenceKind.LOADED
        elif code == "DISC" and laden:
            kind = EvidenceKind.DISCHARGED
        elif code == "GTOT" and laden:
            kind = EvidenceKind.GATED_OUT
    if kind is None:
        return Mapped(None, "not a customer milestone in this pilot profile")
    booking = _booking_ref(event)
    if booking is None:
        return Mapped(None, "no booking reference: the event cannot be assigned to a leg")
    location, problem = _location(event)
    if problem is not None:
        return Mapped(None, problem)
    created_raw = event.get("eventCreatedDateTime")
    equipment = event.get("equipmentReference")
    evidence = Evidence(
        publisher=publisher,
        event_id=str(event_id),
        kind=kind,
        classifier=classifier,
        event_time=parse_time(event.get("eventDateTime"), "eventDateTime"),
        created_time=parse_time(created_raw, "eventCreatedDateTime") if created_raw else None,
        received_at=received_at,
        carrier_booking_ref=booking,
        location=location,
        equipment_refs=(str(equipment),) if equipment else (),
        source_format="DCSA-TNT-2.2.0",
    )
    return Mapped(evidence, "mapped")
