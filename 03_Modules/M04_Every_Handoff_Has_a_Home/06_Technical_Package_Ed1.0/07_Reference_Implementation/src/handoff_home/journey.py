"""The model journey, driven from the canon and the fixtures.

Tests, the run sheet, the parity record and the shipper card all use these
helpers, so every repeated value comes from one place.
"""

from __future__ import annotations

import json
from typing import Any

from .canon import Canon, project_root
from .home import HandoffHome
from .identity import OrderKey
from .normalize import facts_hash

ORDER = OrderKey("ORG-MODEL-RHEIN", "PO", "PO-MODEL-8801")
OTHER_ORDER = OrderKey("ORG-MODEL-OTHER", "PO", "PO-MODEL-8801")

ORDER_FIXTURE = "fixtures/orders/edi_rhein_EDI-MODEL-1001.json"
OTHER_ORDER_FIXTURE = "fixtures/orders/edi_other_EDI-MODEL-1001.json"
PICKUP_FIXTURES = {
    "portal": "fixtures/evidence/pickup_portal_PU-PORTAL-1.json",
    "api_edi": "fixtures/evidence/pickup_api_edi_PU-EDI-1.json",
    "native": "fixtures/evidence/pickup_native_PU-NATIVE-1.json",
}

# Proposed field maps per path, written from the logical event fields.
# The native names are fictional on purpose. They are not CargoWise fields.
PATH_FIELDS = {
    "api_edi": {"path_ref": "interchange_ref", "sender": "sender", "booking_ref": "booking_ref", "leg": "leg",
                "equipment": "equipment", "kind": "status_code", "classifier": "classifier", "place": "location",
                "authorizer": "authorizer", "pod_id": "pod_id"},
    "native": {"path_ref": "NativeEventRef", "sender": "SenderCode", "booking_ref": "TransportOrderRef",
               "leg": "LegCode", "equipment": "ContainerNo", "kind": "EventCode", "classifier": "EventType",
               "place": "LocationCode", "authorizer": "Authorizer", "pod_id": "PodRef"},
    "portal": {"path_ref": "capture_id", "sender": "partner", "booking_ref": "job_no", "leg": "leg",
               "equipment": "unit", "kind": "event", "classifier": "status", "place": "where",
               "authorizer": "authorizer", "pod_id": "pod_id"},
}
_ENVELOPE_FIELDS = ("authenticated_source", "transport_message_id", "received_at")


def fixture(relative: str) -> dict[str, Any]:
    with open(project_root() / relative, encoding="utf-8") as handle:
        return json.load(handle)


def submit(home: HandoffHome, relative: str, **envelope_changes: Any):
    data = fixture(relative)
    return home.submit_order({**data["envelope"], **envelope_changes}, data["payload"])


def ingest(home: HandoffHome, relative: str, **envelope_changes: Any):
    data = fixture(relative)
    return home.ingest({**data["envelope"], **envelope_changes}, data["payload"])


def stored_facts_hash(home: HandoffHome, key: OrderKey) -> str:
    row = home.store.one("SELECT facts_json FROM orders WHERE org_id = ? AND namespace = ? AND customer_order_id = ?",
                         key.parts())
    return facts_hash(json.loads(row["facts_json"]))


def readback_record(home: HandoffHome, key: OrderKey = ORDER, **changes: Any) -> dict[str, Any]:
    """An authorized readback as timeline T02 describes it. Override fields to break it."""
    event = home.canon.timeline_event("T02")
    record = {
        "order": key.as_dict(),
        "read_order": key.as_dict(),
        "readback_ref": event["readback_ref"] if key == ORDER else f"RB-MODEL-{key.org_id}",
        "reader": event["reader"],
        "view_org": key.org_id,
        "entitlement": home.canon["access"]["readback"]["entitlements"][key.org_id][0],
        "facts_hash": stored_facts_hash(home, key),
        "at": event["at"],
    }
    record.update(changes)
    return record


def confirm_booking(home: HandoffHome, event_id: str, key: OrderKey = ORDER):
    event = home.canon.timeline_event(event_id)
    return home.confirm_booking(key, leg_id=event["leg_id"], partner_id=event["partner_id"],
                                booking_ref=event["booking_ref"], at=event["at"], by_role=event["by_role"])


def _time_fields(path: str, iso: str) -> dict[str, str]:
    if path == "api_edi":
        return {"event_datetime": iso[0:4] + iso[5:7] + iso[8:10] + iso[11:13] + iso[14:16], "event_tz": "UTC"}
    if path == "native":
        return {"EventTimeUTC": iso}
    return {"local_time": iso[0:16], "utc_offset": "+00:00"}


def event_payload(canon: Canon, event_id: str, path: str = "api_edi",
                  **changes: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write a timeline event as one path would send it. A change set to None drops that field."""
    event = canon.timeline_event(event_id)
    values: dict[str, Any] = {
        "path_ref": f"REF-MODEL-{event_id}-{path}",
        "sender": event["source"],
        "booking_ref": event["booking_ref"],
        "leg": event["leg_id"],
        "equipment": "MODU4400018",
        "kind": event["kind"],
        "classifier": event["classifier"],
        "place": event["place"],
        "time": event["at"],
    }
    if "authorizer" in event:
        values.update(authorizer=event["authorizer"], pod_id=event["pod_id"])
    envelope = {
        "path": path,
        "authenticated_source": event["source"],
        "transport_message_id": f"MSG-MODEL-{event_id}-{path}",
        "received_at": event["at"],
    }
    for name in _ENVELOPE_FIELDS:
        if name in changes:
            envelope[name] = changes.pop(name)
    values.update(changes)
    fields = PATH_FIELDS[path]
    payload = {fields[name]: value for name, value in values.items() if name in fields and value is not None}
    payload.update(_time_fields(path, values["time"]))
    return envelope, payload


def ingest_event(home: HandoffHome, event_id: str, path: str = "api_edi", **changes: Any):
    envelope, payload = event_payload(home.canon, event_id, path, **changes)
    return home.ingest(envelope, payload)


def first_proof(home: HandoffHome, pickup_paths: tuple[str, ...] = ("portal", "api_edi", "native")) -> HandoffHome:
    """Order, readback, acceptance, truck booking and the pickup on the given paths."""
    submit(home, ORDER_FIXTURE)
    home.record_readback(readback_record(home))
    accepted = home.canon.timeline_event("T04")
    home.accept_order(ORDER, by_role=accepted["by_role"], quote_id=accepted["quote_id"],
                      quote_edition=accepted["quote_edition"], at=accepted["at"])
    confirm_booking(home, "T05")
    for path in pickup_paths:
        ingest(home, PICKUP_FIXTURES[path])
    return home


def full_journey(home: HandoffHome) -> HandoffHome:
    """The whole MODEL route, including later modules, for contract and guardrail checks."""
    first_proof(home)
    submit(home, "fixtures/orders/email_rhein_MAIL-MODEL-88.json")
    for event_id in ("T06", "T07", "T08"):
        confirm_booking(home, event_id)
    for event_id in ("T10", "T11", "T12", "T13"):
        ingest_event(home, event_id, "api_edi")
    for event_id in ("T14", "T15", "T16", "T17"):
        ingest_event(home, event_id, "native")
    for event_id in ("T18", "T19", "T20"):
        event = home.canon.timeline_event(event_id)
        home.record_release(ORDER, kind=event["kind"], at=event["at"], reference=event["reference"],
                            source=event["source"])
    ingest_event(home, "T21", "native")
    ingest_event(home, "T22", "portal", leg="Drayage")
    ingest_event(home, "T23", "portal")
    invoice = home.canon.timeline_event("T24")
    home.release_invoice(ORDER, invoice_ref=invoice["invoice_ref"], by_role=invoice["by_role"], at=invoice["at"])
    return home
