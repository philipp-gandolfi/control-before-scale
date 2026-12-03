"""Data contracts (JSON Schema, Draft 2020-12) and the serializers that produce them.

The schemas are the language-neutral part of the package: a .NET or CargoWise-side team can
implement against them without this Python code. Validation needs the optional dependency
jsonschema; the domain itself has none.
"""

from __future__ import annotations

import json
from datetime import date
from functools import cache
from importlib import resources
from typing import Any

from ..model import Evidence, FeedScope, Order, Receipt, WorkItem
from ..text import iso_utc
from ..view import CustomerView

NAMES = (
    "receipt.v1",
    "order.v1",
    "carrier-evidence.v1",
    "feed-health.v1",
    "work-item.v1",
    "customer-view.v1",
    "carrier-profile.v1",
    "acceptance-record.v1",
)


@cache
def load(name: str) -> dict[str, Any]:
    if name not in NAMES:
        raise KeyError(name)
    text = resources.files(__package__).joinpath("schemas", f"{name}.json").read_text(encoding="utf-8")
    return json.loads(text)


def errors(name: str, instance: dict[str, Any]) -> list[str]:
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(load(name))
    return sorted(f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}" for e in validator.iter_errors(instance))


def _date(value: date) -> str:
    return value.isoformat()


def _facts(facts: Any) -> dict[str, Any] | None:
    if facts is None:
        return None
    return {
        "quote_id": facts.quote_id,
        "quote_edition": facts.quote_edition,
        "origin": facts.origin,
        "destination": facts.destination,
        "delivery_to": facts.delivery_to,
        "lines": [
            {
                "line_no": line.line_no,
                "containers": line.containers,
                "equipment": line.equipment,
                "ready_date": _date(line.ready_date),
                "pickup": line.pickup,
            }
            for line in facts.lines
        ],
    }


def receipt(value: Receipt, disposition: str, order_ref: str | None) -> dict[str, Any]:
    return {
        "contract": "receipt.v1",
        "channel": value.channel.value,
        "transport_key": value.transport_key,
        "received_at": iso_utc(value.received_at),
        "sender": value.sender,
        "customer_order_id": value.customer_order_id,
        "disposition": disposition,
        "order_ref": order_ref,
        "facts": _facts(value.facts),
    }


def order(value: Order) -> dict[str, Any]:
    return {
        "contract": "order.v1",
        "order_ref": value.order_ref,
        "key": {
            "org_id": value.key.org_id,
            "namespace": value.key.namespace,
            "customer_order_id": value.key.customer_order_id,
        },
        "status": value.status.value,
        "received_at": iso_utc(value.received_at),
        "visible_from": iso_utc(value.visible_from),
        "clarification": value.clarification,
        "quote": {"quote_id": value.quote[0], "edition": value.quote[1]} if value.quote else None,
        "owner": value.owner,
        "deputy": value.deputy,
        "effective_facts": _facts(value.effective),
        "facts_versions": len(value.facts),
        "receipts": [
            {
                "channel": r.receipt.channel.value,
                "transport_key": r.receipt.transport_key,
                "received_at": iso_utc(r.receipt.received_at),
                "disposition": r.disposition,
            }
            for r in value.receipts
        ],
        "shipments": [
            {
                "ref": s.ref,
                "line_no": s.line_no,
                "containers": s.containers,
                "load_port": s.load_port,
                "discharge_port": s.discharge_port,
                "booking": s.booking.value,
                "carrier": s.carrier,
                "carrier_booking_ref": s.carrier_booking_ref,
                "planned_departure": iso_utc(s.planned_departure),
                "confirmation_event": s.confirmation_event,
                "change_accepted_at": iso_utc(s.change_accepted_at),
                "cancelled_at": iso_utc(s.cancelled_at),
                "milestones": {m.value: iso_utc(f.at) for m, f in s.milestones.items()},
                "eta": (
                    {
                        "eta": iso_utc(s.eta.eta),
                        "created_time": iso_utc(s.eta.created_time),
                        "source": f"{s.eta.publisher}:{s.eta.event_id}",
                    }
                    if s.eta
                    else None
                ),
                "eta_in_review": s.eta_in_review,
            }
            for s in (value.shipments[k] for k in sorted(value.shipments))
        ],
        "amendments": [
            {
                "amendment_id": a.amendment_id,
                "status": a.status.value,
                "channel": a.channel.value,
                "proposed_at": iso_utc(a.proposed_at),
                "needs_verification": a.needs_verification,
                "decided_at": iso_utc(a.decided_at),
                "decided_by": a.decided_by,
            }
            for a in value.amendments
        ],
        "documents": [
            {
                "doc_id": d.doc_id,
                "kind": d.kind.value,
                "version": d.version,
                "state": d.state.value,
                "shipment_ref": d.shipment_ref,
            }
            for d in sorted(value.documents.values(), key=lambda d: d.doc_id)
        ],
    }


def evidence(value: Evidence) -> dict[str, Any]:
    return {
        "contract": "carrier-evidence.v1",
        "publisher": value.publisher,
        "event_id": value.event_id,
        "kind": value.kind.value,
        "classifier": value.classifier.value,
        "event_time": iso_utc(value.event_time),
        "created_time": iso_utc(value.created_time),
        "received_at": iso_utc(value.received_at),
        "carrier_booking_ref": value.carrier_booking_ref,
        "location": value.location,
        "equipment_refs": list(value.equipment_refs),
        "source_format": value.source_format,
    }


def feed(value: FeedScope) -> dict[str, Any]:
    return {
        "contract": "feed-health.v1",
        "scope_id": value.scope_id,
        "carrier": value.carrier,
        "failure_window_minutes": int(value.failure_window.total_seconds() // 60),
        "last_success_at": iso_utc(value.last_success_at),
        "first_failure_at": iso_utc(value.first_failure_at),
        "consecutive_failures": value.consecutive_failures,
        "incident_id": value.incident_id,
        "checkpoint": iso_utc(value.checkpoint),
    }


def work_item(value: WorkItem) -> dict[str, Any]:
    return {
        "contract": "work-item.v1",
        "item_id": value.item_id,
        "kind": value.kind.value,
        "owner_role": value.owner_role,
        "owner": value.owner,
        "backup": value.backup,
        "opened_at": iso_utc(value.opened_at),
        "due_at": iso_utc(value.due_at),
        "refs": list(value.refs),
        "reason": value.reason,
        "next_action": value.next_action,
        "status": value.status,
        "closed_at": iso_utc(value.closed_at),
        "closure": value.closure,
    }


def customer_view(value: CustomerView, principal_id: str, rendered: str) -> dict[str, Any]:
    return {
        "contract": "customer-view.v1",
        "order_ref": value.order_ref,
        "principal_id": principal_id,
        "status": value.status.value,
        "headline": value.headline,
        "received_at": iso_utc(value.received_at),
        "need": value.need,
        "change_in_review": value.change_in_review,
        "shipments": [
            {
                "ref": s.ref,
                "stage": s.stage,
                "eta": s.eta.isoformat() if s.eta else None,
                "eta_as_of": s.eta_as_of.isoformat() if s.eta_as_of else None,
                "pod": s.pod,
                "next_update_by": iso_utc(s.next_update_by),
                "progress": s.progress,
                "change_pending": s.change_pending,
                "eta_review": s.eta_review,
            }
            for s in value.shipments
        ],
        "documents": [
            {"doc_id": d.doc_id, "kind": d.kind.value, "version": d.version, "shipment_ref": d.shipment_ref}
            for d in value.documents
        ],
        "rendered": rendered,
    }
