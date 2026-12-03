"""Data contracts: one Python source, generated JSON Schemas, a small validator.

The schemas in ../schemas are generated from CONTRACTS with
``python -m who_decides schemas schemas`` and checked byte for byte by the
tests. The validator covers the JSON Schema keywords the contracts use, so the
suite needs no third-party package. If jsonschema is installed, the tests
cross-check the same examples with it.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime

DATE_TIME = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
DATE = r"^\d{4}-\d{2}-\d{2}$"


def _s(kind, **extra):
    return {"type": kind, **extra}


def _obj(props: dict, required=None) -> dict:
    return {"type": "object", "additionalProperties": False,
            "required": sorted(required if required is not None else props), "properties": props}


_TS = _s("string", pattern=DATE_TIME)
_TS_OR_NULL = {"type": ["string", "null"], "pattern": DATE_TIME}
_ID = _s("string", minLength=1)
_ID_OR_NULL = {"type": ["string", "null"]}

CONTRACTS = {
    "quote_version": _obj({
        "quote_id": _ID, "version": _s("integer", minimum=1),
        "kind": _s("string", enum=["firm", "budgetary"]),
        "status": _s("string", enum=["issued", "withdrawn", "superseded"]),
        "currency": _s("string", enum=["USD"]), "incoterm": _ID, "named_place": _ID, "equipment": _ID,
        "valid_through": {"type": ["string", "null"], "pattern": DATE},
        "author": _ID_OR_NULL, "approver": _ID_OR_NULL, "price_exception": _s("boolean"),
        "calculation_ref": _ID_OR_NULL, "read_back": _s("boolean"),
        "charges": _s("array", items=_obj({"code": _ID, "text": _ID, "amount_usd": _s("integer", minimum=0),
                                           "invoice_event": _s("string", enum=["FREIGHT", "DESTINATION"])})),
        "missing_charges": _s("array", items=_ID),
    }),
    "order_receipt": _obj({
        "receipt_id": _ID, "order_id": _ID, "channel": _s("string", enum=["EMAIL", "EDI", "PORTAL", "CONFIRMATION"]),
        "customer": _ID, "po": _ID, "received_at": _TS,
        "fields": _obj({"incoterm": _ID, "named_place": _ID, "equipment": _ID, "quote_id": _ID,
                        "quote_version": _s("integer", minimum=1)}, required=[]),
    }),
    "order_acceptance": _obj({
        "order_id": _ID, "accepted_by": _ID, "accepted_at": _TS, "quote_id": _ID,
        "quote_version": _s("integer", minimum=1),
        "scope": _obj({"incoterm": _ID, "named_place": _ID, "equipment": _ID}),
        "receipts": _s("array", items=_ID),
        "conflicts": _s("array", items=_obj({"field": _ID, "values": _s("array", items={"type": ["string", "integer"]}),
                                             "resolved_by": _ID_OR_NULL})),
    }),
    "shipment": _obj({
        "shipment_id": _ID, "order_id": _ID, "customer": _ID, "container": _ID, "booking": _ID,
        "owner": _ID, "deputy": _ID_OR_NULL, "desk": _ID, "interim": _s("boolean"),
        "legs": _s("array", items=_obj({"id": _ID, "mode": _s("string", enum=["truck", "ocean"]), "from": _ID,
                                        "to": _ID, "partner": _ID, "cutoff": _TS_OR_NULL})),
        "milestones": _s("array", items=_obj({"name": _ID, "actual": _TS, "evidence": _ID, "source": _ID,
                                              "published": _s("boolean")})),
        "pod_state": _s("string", enum=["NONE", "RECEIVED", "VERIFIED", "RELEASED"]),
        "customs_state": _s("string", enum=["NONE", "HOLD", "RELEASED"]),
    }),
    "leg_evidence": _obj({
        "source": _ID, "kind": _s("string", enum=["PICKUP", "GATE_IN", "DEPARTURE", "ARRIVAL", "DISCHARGE", "DELIVERY"]),
        "refs": _s("object"), "container": _ID, "leg": _ID_OR_NULL, "location": _ID, "actual": _TS,
        "received": _TS, "channel": _ID,
        "verdict": _obj({"status": _s("string", enum=["VERIFIED", "QUARANTINED", "DUPLICATE"]),
                         "reasons": _s("array", items=_ID), "milestone": _ID_OR_NULL}),
    }),
    "task": _obj({
        "task_id": _ID, "kind": _ID, "shipment_id": _ID, "desk": _ID, "assignee": _ID, "deputy": _ID_OR_NULL,
        "due": _TS, "created": _TS, "state": _s("string", enum=["OPEN", "DONE"]), "evidence": _ID_OR_NULL,
        "dedupe_key": _ID_OR_NULL,
    }),
    "handover": _obj({
        "handover_id": _ID, "shipment_id": _ID, "sender": _ID, "from_desk": _ID, "to_desk": _ID,
        "to_person": _ID_OR_NULL, "sent_at": _TS, "window_end": _TS,
        "checklist": _obj({k: _ID for k in ("job_ref", "quote_ref", "leg_evidence", "documents",
                                            "open_actions", "next_update", "assignee", "deputy")}),
        "state": _s("string", enum=["SENT", "ACCEPTED", "EXPIRED"]), "accepted_by": _ID_OR_NULL,
        "accepted_at": _TS_OR_NULL, "interim_owner": _ID_OR_NULL,
    }),
    "customer_notice": _obj({
        "notice_id": _ID, "shipment_id": _ID, "kind": _s("string", enum=["RECEIPT", "OPERATIONAL"]),
        "sender": _ID, "fact_key": _ID, "last_verified": _ID, "underway": _ID, "next_update_at": _TS_OR_NULL,
        "recipient": _ID, "state": _s("string", enum=["DRAFT", "REVIEW", "BLOCKED", "SENT"]),
        "sent_at": _TS_OR_NULL,
    }),
    "invoice_event_release": _obj({
        "event_id": _ID, "kind": _s("string", enum=["FREIGHT", "DESTINATION"]), "shipment_id": _ID,
        "amount_usd": _s("integer", minimum=0), "charges": _s("array", items=_ID),
        "state": _s("string", enum=["OPEN", "READY", "RELEASED"]), "ready_at": _TS_OR_NULL,
        "released_at": _TS_OR_NULL, "released_by": _ID_OR_NULL, "recipient": _ID_OR_NULL,
    }),
    "roster_row": _obj({
        "mandate": _ID, "scope": _ID, "primary": _s("string"), "deputy": _s("string"),
        "limit": _s("string"), "review": _s("string"), "critical": _s("string", enum=["yes", "no"]),
    }),
    "desk_calendar": _obj({
        "code": _ID, "time_zone": _ID, "utc_offset_minutes": _s("integer"), "opens": _s("string", pattern=r"^\d{2}:\d{2}$"),
        "closes": _s("string", pattern=r"^\d{2}:\d{2}$"),
        "business_days": _s("array", items=_s("string", enum=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])),
        "holidays": _s("array", items=_s("string", pattern=DATE)),
    }),
    "channel": _obj({
        "id": _ID, "purpose": _s("string", enum=["customer_update", "order_intake", "partner_evidence", "billing"]),
        "medium": _ID, "address": _ID, "owner": _ID, "status": _s("string", enum=["approved", "test", "blocked"]),
        "note": _s("string"),
    }),
}


def schema_document(name: str) -> dict:
    """The full JSON Schema document for one contract."""
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": f"https://kinward-model.example.org/who-decides/{name}.v1.schema.json",
            "title": f"{name} v1 (MODEL contract, Who Decides Next?)", **CONTRACTS[name]}


def schema_text(name: str) -> str:
    return json.dumps(schema_document(name), indent=2, sort_keys=True) + "\n"


_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def _type_ok(value, kind: str) -> bool:
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, _TYPES[kind])


def validate(instance, schema: dict, path: str = "$") -> list:
    """Return a list of errors; an empty list means the instance is valid."""
    errors = []
    kinds = schema.get("type")
    if kinds is not None:
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if not any(_type_ok(instance, k) for k in kinds):
            return [f"{path}: expected {'/'.join(kinds)}"]
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in {schema['enum']}")
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            errors.append(f"{path}: shorter than {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: does not match {schema['pattern']}")
    if _type_ok(instance, "number") and "minimum" in schema and instance < schema["minimum"]:
        errors.append(f"{path}: below {schema['minimum']}")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing {key}")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                errors.extend(validate(value, props[key], f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: unexpected {key}")
    if isinstance(instance, list) and "items" in schema:
        for index, item in enumerate(instance):
            errors.extend(validate(item, schema["items"], f"{path}[{index}]"))
    return errors


def _ts(moment: datetime | None) -> str | None:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None


def _day(day: date | None) -> str | None:
    return day.isoformat() if day else None


def examples(world) -> dict:
    """Contract instances taken from the replayed MODEL world."""
    from . import canon
    from .scenario import replay
    from .shipments import apply, event_from_canon, verify

    out: dict = {name: [] for name in CONTRACTS}
    for (_, _), q in sorted(world.quotes.items()):
        out["quote_version"].append({
            "quote_id": q.quote_id, "version": q.version, "kind": q.kind, "status": q.status,
            "currency": q.currency, "incoterm": q.incoterm, "named_place": q.named_place, "equipment": q.equipment,
            "valid_through": _day(q.valid_through), "author": q.author, "approver": q.approver,
            "price_exception": q.price_exception, "calculation_ref": q.calculation_ref, "read_back": q.read_back,
            "charges": [{"code": c.code, "text": c.text, "amount_usd": c.amount, "invoice_event": c.event}
                        for c in q.charges],
            "missing_charges": list(q.missing_charges),
        })
    order = world.candidate
    for receipt in order.receipts:
        out["order_receipt"].append({
            "receipt_id": receipt.id, "order_id": order.id, "channel": receipt.channel,
            "customer": receipt.customer, "po": receipt.po, "received_at": _ts(receipt.received_at),
            "fields": dict(receipt.fields),
        })
    out["order_acceptance"].append({
        "order_id": order.id, "accepted_by": order.acceptance.by, "accepted_at": _ts(order.acceptance.at),
        "quote_id": order.acceptance.quote_id, "quote_version": order.acceptance.quote_version,
        "scope": dict(order.acceptance.scope), "receipts": [r.id for r in order.receipts],
        "conflicts": [{"field": c.field, "values": list(c.values), "resolved_by": c.resolved_by}
                      for c in order.conflicts],
    })
    s = world.shipment
    out["shipment"].append({
        "shipment_id": s.id, "order_id": s.order_id, "customer": s.customer, "container": s.container,
        "booking": s.booking, "owner": s.owner, "deputy": s.deputy, "desk": s.desk, "interim": s.interim,
        "legs": [{"id": leg.id, "mode": leg.mode, "from": leg.origin, "to": leg.destination,
                  "partner": leg.partner, "cutoff": _ts(leg.cutoff)} for leg in s.legs.values()],
        "milestones": [{"name": m.name, "actual": _ts(m.actual), "evidence": m.evidence, "source": m.source,
                        "published": m.published} for m in s.milestones.values()],
        "pod_state": s.pod_state, "customs_state": s.customs_state,
    })
    fresh = replay(stop_after="T12")
    for step_id in sorted(canon.load("events")["events"]):
        event = event_from_canon(step_id)
        verdict = verify(fresh.shipment, event, world.rules)
        apply(fresh.shipment, event, verdict)
        out["leg_evidence"].append({
            "source": event.source, "kind": event.kind, "refs": dict(event.refs), "container": event.container,
            "leg": event.leg, "location": event.location, "actual": _ts(event.actual),
            "received": _ts(event.received), "channel": event.channel,
            "verdict": {"status": verdict.status, "reasons": list(verdict.reasons), "milestone": verdict.milestone},
        })
    for task in world.queue.tasks.values():
        out["task"].append({
            "task_id": task.id, "kind": task.kind, "shipment_id": task.shipment_id, "desk": task.desk,
            "assignee": task.assignee, "deputy": task.deputy, "due": _ts(task.due), "created": _ts(task.created),
            "state": task.state, "evidence": task.evidence, "dedupe_key": task.dedupe_key,
        })
    for h in world.handovers.items.values():
        out["handover"].append({
            "handover_id": h.id, "shipment_id": h.shipment_id, "sender": h.sender, "from_desk": h.from_desk,
            "to_desk": h.to_desk, "to_person": h.to_person, "sent_at": _ts(h.sent_at),
            "window_end": _ts(h.window_end), "checklist": dict(h.checklist), "state": h.state,
            "accepted_by": h.accepted_by, "accepted_at": _ts(h.accepted_at), "interim_owner": h.interim_owner,
        })
    for n in world.notices.notices:
        out["customer_notice"].append({
            "notice_id": n.id, "shipment_id": n.shipment_id, "kind": n.kind, "sender": n.sender,
            "fact_key": n.fact_key, "last_verified": n.last_verified, "underway": n.underway,
            "next_update_at": _ts(n.next_update_at), "recipient": n.recipient, "state": n.state,
            "sent_at": _ts(n.sent_at),
        })
    for e in world.billing.events.values():
        out["invoice_event_release"].append({
            "event_id": e.id, "kind": e.kind, "shipment_id": e.shipment_id, "amount_usd": e.amount,
            "charges": [c.code for c in e.charges], "state": e.state, "ready_at": _ts(e.ready_at),
            "released_at": _ts(e.released_at), "released_by": e.released_by, "recipient": e.recipient,
        })
    for m in world.roster.mandates:
        out["roster_row"].append({
            "mandate": m.kind, "scope": m.scope, "primary": m.holder, "deputy": m.deputy or "",
            "limit": "" if m.limit_usd is None else str(m.limit_usd), "review": m.review.isoformat(),
            "critical": "yes" if m.critical else "no",
        })
    for code, branch in canon.load("calendars")["branches"].items():
        out["desk_calendar"].append({
            "code": code, "time_zone": branch["time_zone"], "utc_offset_minutes": branch["utc_offset_minutes"],
            "opens": branch["opens"], "closes": branch["closes"], "business_days": branch["business_days"],
            "holidays": branch["holidays"],
        })
    out["channel"] = [dict(c) for c in canon.load("channels")["channels"]]
    return out
