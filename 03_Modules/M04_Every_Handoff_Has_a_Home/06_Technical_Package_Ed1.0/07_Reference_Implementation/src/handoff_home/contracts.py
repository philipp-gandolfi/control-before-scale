"""Message contracts: JSON Schema generation, a small validator and the message export.

JSON Schema is the contract language because every path, in any language,
can validate against the same file. The schemas are generated from
canon/messages.json. The validator below supports only the keywords the
generated schemas use, so the offline run needs no third-party package.
When the jsonschema package is installed, the tests cross-check it.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

from .identity import OrderKey, message_id

if TYPE_CHECKING:  # pragma: no cover
    from .home import HandoffHome

SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
SUPPORTED_KEYWORDS = frozenset({
    "$schema", "$id", "$defs", "$ref", "title", "description", "type", "properties", "required",
    "additionalProperties", "enum", "const", "pattern", "items", "minItems", "minimum",
})


class SchemaError(ValueError):
    """The schema uses a keyword this validator does not implement."""


def envelope(name: str, subject: str, recorded_at: str, body: dict[str, Any],
             order: OrderKey | None = None) -> dict[str, Any]:
    message: dict[str, Any] = {
        "message": name,
        "message_id": message_id(name, subject),
        "recorded_at": recorded_at,
    }
    if order is not None:
        message["order"] = order.as_dict()
    message["body"] = body
    return message


# schema generation ----------------------------------------------------------

def build_schemas(spec: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Expand canon/messages.json into one JSON Schema per message."""
    schemas: dict[str, dict[str, Any]] = {}
    for message in spec["messages"]:
        used: set[str] = set()

        def ref(name: str) -> dict[str, str]:
            if name not in spec["defs"]:
                raise SchemaError(f"unknown definition {name}")
            used.add(name)
            return {"$ref": f"#/$defs/{name}"}

        def expand(value: Any) -> Any:
            if isinstance(value, str):
                return ref(value)
            out = dict(value)
            if isinstance(out.get("items"), str):
                out["items"] = ref(out["items"])
            if "properties" in out:
                out["properties"] = {k: expand(v) for k, v in out["properties"].items()}
            return out

        body = {
            "type": "object",
            "required": list(message["body"]["required"]),
            "properties": {k: expand(v) for k, v in message["body"]["properties"].items()},
            "additionalProperties": False,
        }
        properties: dict[str, Any] = {"message": {"const": message["name"]}}
        for field, value in spec["envelope"]["properties"].items():
            if field == "order" and message["order"] == "none":
                continue
            properties[field] = expand(value)
        properties["body"] = body
        required = list(spec["envelope"]["required"])
        if message["order"] == "required":
            required.insert(3, "order")
        schemas[message["name"]] = {
            "$schema": SCHEMA_DIALECT,
            "$id": f"urn:model:kinward:every-handoff-has-a-home:{message['name']}",
            "title": message["name"],
            "description": message["description"],
            "type": "object",
            "required": required,
            "properties": properties,
            "additionalProperties": False,
            "$defs": {name: spec["defs"][name] for name in sorted(used)},
        }
    return schemas


def schema_text(schema: dict[str, Any]) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


# validation -------------------------------------------------------------------

_TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "null": lambda v: v is None,
}


def keywords_in(schema: Any) -> set[str]:
    """Every keyword used anywhere in a schema, for the supported-keyword check."""
    found: set[str] = set()
    if isinstance(schema, dict):
        for key, value in schema.items():
            found.add(key)
            if key in ("properties", "$defs"):
                for sub in value.values():
                    found |= keywords_in(sub)
            elif key == "items":
                found |= keywords_in(value)
    return found


def validate(instance: Any, schema: dict[str, Any], root: dict[str, Any] | None = None,
             where: str = "$") -> list[str]:
    root = root if root is not None else schema
    unknown = set(schema) - SUPPORTED_KEYWORDS
    if unknown:
        raise SchemaError(f"unsupported keywords {sorted(unknown)}")
    errors: list[str] = []
    if "$ref" in schema:
        errors += validate(instance, root["$defs"][schema["$ref"].rsplit("/", 1)[1]], root, where)
    if "type" in schema:
        allowed = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_TYPES[name](instance) for name in allowed):
            return errors + [f"{where}: expected {'/'.join(allowed)}"]
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{where}: expected {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{where}: {instance!r} not in {schema['enum']}")
    if "pattern" in schema and isinstance(instance, str) and not re.search(schema["pattern"], instance):
        errors.append(f"{where}: {instance!r} does not match {schema['pattern']}")
    if "minimum" in schema and _TYPES["number"](instance) and instance < schema["minimum"]:
        errors.append(f"{where}: {instance} is below {schema['minimum']}")
    if isinstance(instance, dict):
        properties = schema.get("properties", {})
        errors += [f"{where}: missing {name}" for name in schema.get("required", []) if name not in instance]
        for name, value in instance.items():
            if name in properties:
                errors += validate(value, properties[name], root, f"{where}.{name}")
            elif schema.get("additionalProperties") is False:
                errors.append(f"{where}: unexpected {name}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{where}: fewer than {schema['minItems']} items")
        if "items" in schema:
            for index, item in enumerate(instance):
                errors += validate(item, schema["items"], root, f"{where}[{index}]")
    return errors


# export -------------------------------------------------------------------------

def _key(row: Any, prefix: str = "") -> OrderKey | None:
    org = row[f"{prefix}org_id"]
    if not org:
        return None
    customer = row[f"{prefix}customer_order_id"] if f"{prefix}customer_order_id" in row.keys() else row[f"{prefix}customer_id"]
    return OrderKey(org, row[f"{prefix}namespace"], customer)


def export_messages(home: "HandoffHome") -> list[dict[str, Any]]:
    """Every contract message the store can produce, built from committed rows only."""
    store, canon = home.store, home.canon
    out: list[dict[str, Any]] = []
    for row in store.all("SELECT * FROM transport_receipts ORDER BY received_at, receipt_id"):
        order = OrderKey(row["order_org_id"], row["order_namespace"], row["order_customer_id"]) \
            if row["order_org_id"] else None
        out.append(envelope("order.technical_receipt.v1", row["receipt_id"], row["received_at"], {
            "receipt_id": row["receipt_id"],
            "channel": row["intake_context"],
            "transport_message_id": row["transport_message_id"],
            "received_at": row["received_at"],
            "disposition": row["disposition"],
            "reason": row["reason"],
        }, order))
        if row["submission_json"] and order is not None:
            out.append(envelope("order.submitted.v1", row["receipt_id"], row["received_at"],
                                json.loads(row["submission_json"]), order))
    for row in store.all("SELECT * FROM readbacks ORDER BY at, readback_ref"):
        out.append(envelope("order.readback.v1", row["readback_ref"], row["at"], {
            "readback_ref": row["readback_ref"],
            "reader": row["reader"],
            "view_org": row["view_org"],
            "entitlement": row["entitlement"],
            "facts_hash": row["facts_hash"],
            "at": row["at"],
            "authorized": bool(row["authorized"]),
            "reason": row["reason"],
        }, _key(row)))
    for row in store.all("SELECT * FROM amendments ORDER BY proposed_at, amendment_id"):
        out.append(envelope("order.amendment_proposed.v1", row["amendment_id"], row["proposed_at"], {
            "amendment_id": row["amendment_id"],
            "proposed_facts_hash": row["proposed_hash"],
            "proposed_at": row["proposed_at"],
            "status": row["status"],
        }, _key(row)))
    for row in store.all("SELECT * FROM acceptances ORDER BY accepted_at"):
        out.append(envelope("order.accepted.v1", "/".join(_key(row).parts()), row["accepted_at"], {
            "accepted_at": row["accepted_at"],
            "accepted_by": row["accepted_by"],
            "quote_id": row["quote_id"],
            "quote_edition": row["quote_edition"],
        }, _key(row)))
    for row in store.all("SELECT * FROM bookings ORDER BY confirmed_at, booking_ref"):
        out.append(envelope("leg.booking_confirmed.v1", row["booking_ref"], row["confirmed_at"], {
            "booking_ref": row["booking_ref"],
            "leg_id": row["leg_id"],
            "partner_id": row["partner_id"],
            "confirmed_at": row["confirmed_at"],
        }, _key(row)))
    for row in store.all("SELECT * FROM evidence ORDER BY occurred_at, evidence_id"):
        key = _key(row)
        out.append(envelope("handoff.evidence.v1", row["evidence_id"], row["created_at"], {
            "evidence_id": row["evidence_id"],
            "booking_ref": row["booking_ref"],
            "leg_id": row["leg_id"],
            "equipment_id": row["equipment_id"],
            "kind": row["kind"],
            "place": row["place"],
            "classifier": row["classifier"],
            "occurred_at": row["occurred_at"],
            "source": row["source"],
            "status": row["status"],
            "reason": row["reason"],
            "parity_hash": row["parity_hash"],
        }, key))
        if row["kind"] == "delivered" and row["status"] == "verified":
            out.append(envelope("delivery.verified.v1", row["evidence_id"], row["created_at"], {
                "evidence_id": row["evidence_id"],
                "delivered_at": row["occurred_at"],
                "pod_id": row["pod_id"],
                "authorizer": row["authorizer"],
            }, key))
    for row in store.all("SELECT * FROM observations ORDER BY received_at, observation_id"):
        out.append(envelope("handoff.observation.v1", row["observation_id"], row["received_at"], {
            "observation_id": row["observation_id"],
            "path": row["path"],
            "source": row["source"],
            "transport_message_id": row["transport_message_id"],
            "path_ref": row["path_ref"],
            "received_at": row["received_at"],
            "payload_hash": row["payload_hash"],
            "disposition": row["disposition"],
            "reason": row["reason"],
            "evidence_id": row["evidence_id"],
        }, _key(row)))
    for row in store.all("SELECT payload_json FROM outbox ORDER BY created_at, token"):
        out.append(json.loads(row["payload_json"]))
    for row in store.all("SELECT * FROM releases ORDER BY released_at, kind"):
        out.append(envelope("release.recorded.v1", "/".join([*_key(row).parts(), row["kind"]]), row["released_at"], {
            "kind": row["kind"],
            "reference": row["reference"],
            "released_at": row["released_at"],
            "source": row["source"],
        }, _key(row)))
    for row in store.all("SELECT * FROM feed_incidents ORDER BY opened_at, incident_id"):
        out.append(envelope("feed.incident.v1", row["incident_id"], row["opened_at"], {
            "feed_id": row["feed_id"],
            "incident_id": row["incident_id"],
            "opened_at": row["opened_at"],
            "failures": row["failures"],
            "affected_orders": [OrderKey(*parts).as_dict() for parts in json.loads(row["affected_json"])],
            "status": row["status"],
            "closed_at": row["closed_at"],
        }))
    for row in store.all("SELECT * FROM work_items ORDER BY opened_at, work_id"):
        out.append(envelope("work.item.v1", row["work_id"], row["opened_at"], {
            "work_id": row["work_id"],
            "kind": row["kind"],
            "owner_role": row["owner_role"],
            "deputy_role": row["deputy_role"],
            "opened_at": row["opened_at"],
            "status": row["status"],
            "detail": row["detail"],
            "recovery": canon.work_kind(row["kind"])["recovery"],
            "closed_at": row["closed_at"],
            "resolution": row["resolution"],
        }, _key(row)))
    for row in store.all("SELECT * FROM invoices ORDER BY released_at, invoice_ref"):
        out.append(envelope("invoice.released.v1", row["invoice_ref"], row["released_at"], {
            "invoice_ref": row["invoice_ref"],
            "released_at": row["released_at"],
            "released_by": row["released_by"],
        }, _key(row)))
    return out
