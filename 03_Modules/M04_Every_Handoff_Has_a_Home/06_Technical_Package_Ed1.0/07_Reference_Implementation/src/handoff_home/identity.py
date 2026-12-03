"""Identity rules for Every Handoff Has a Home (MODEL reference).

Business identity and transport identity are kept apart:

* The order key is the business identity from Every Order Has a Home:
  verified organization, namespace and customer order ID.
* A transport message ID is private. It is scoped by the trusted sender
  and the intake context (channel or path), never used alone.
* An evidence ID is the stable identity of one physical event. It is
  derived from the order key, leg, container, event, classifier, place
  and occurrence time, so every path yields the same evidence ID.

All derived IDs are deterministic. A replay, a restart or a second path
computes the same ID, which is what makes retries safe.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

HASH_HEX_LENGTH = 12
_SEP = "\x1f"


def canonical_json(value: Any) -> str:
    """Stable JSON text used for every hash in the model."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def payload_hash(payload: Any) -> str:
    return sha256_hex(canonical_json(payload))


def derived_id(prefix: str, *parts: str) -> str:
    return f"{prefix}-" + sha256_hex(_SEP.join(parts))[:HASH_HEX_LENGTH].upper()


@dataclass(frozen=True, order=True)
class OrderKey:
    org_id: str
    namespace: str
    customer_order_id: str

    def as_dict(self) -> dict[str, str]:
        return {
            "org_id": self.org_id,
            "namespace": self.namespace,
            "customer_order_id": self.customer_order_id,
        }

    def parts(self) -> tuple[str, str, str]:
        return (self.org_id, self.namespace, self.customer_order_id)

    @classmethod
    def from_dict(cls, value: dict[str, str]) -> "OrderKey":
        return cls(value["org_id"], value["namespace"], value["customer_order_id"])


def normalize_customer_order_id(value: str) -> str:
    """PROPOSAL: trim and upper-case. OPEN: whether a customer's PO is case-sensitive."""
    return value.strip().upper()


def transport_receipt_id(org_id: str, intake_context: str, transport_message_id: str) -> str:
    return derived_id("TR", org_id, intake_context, transport_message_id)


def customer_receipt_id(key: OrderKey) -> str:
    return derived_id("CR", *key.parts())


def observation_id(source: str, path: str, transport_message_id: str) -> str:
    return derived_id("OB", source, path, transport_message_id)


def amendment_id(key: OrderKey, facts_hash: str) -> str:
    return derived_id("AM", *key.parts(), facts_hash)


def notice_token(key: OrderKey, publication_kind: str, subject: str) -> str:
    """Stable retry token for one customer notice."""
    return derived_id("NT", *key.parts(), publication_kind, subject)


def work_id(dedupe_key: str) -> str:
    return derived_id("WI", dedupe_key)


def message_id(message_name: str, subject: str) -> str:
    return derived_id("MSG", message_name, subject)


def evidence_identity(
    key: OrderKey,
    leg_id: str,
    equipment_id: str,
    kind: str,
    classifier: str,
    place: str,
    occurred_at: str,
) -> dict[str, Any]:
    """The fields that define one physical event. Source and path are excluded on purpose."""
    return {
        "order": key.as_dict(),
        "leg_id": leg_id,
        "equipment_id": equipment_id,
        "kind": kind,
        "classifier": classifier,
        "place": place,
        "occurred_at": occurred_at,
    }


def evidence_id(
    key: OrderKey,
    leg_id: str,
    equipment_id: str,
    kind: str,
    classifier: str,
    place: str,
    occurred_at: str,
) -> str:
    identity = evidence_identity(key, leg_id, equipment_id, kind, classifier, place, occurred_at)
    return "EV-" + sha256_hex(canonical_json(identity))[:HASH_HEX_LENGTH].upper()
