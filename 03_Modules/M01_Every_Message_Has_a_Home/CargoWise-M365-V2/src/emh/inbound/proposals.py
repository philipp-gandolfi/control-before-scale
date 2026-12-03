"""Shadow rows for effects that C2 only proposes (quote reminders, drafts, escalations, the overdue category).

A proposal is a complete `action.v1` row in mode `shadow`, status `shadow`, zero calls: the key, its hash, tuple and
label are real, so C3's dispatcher inherits the same keys. Nothing here calls anything (Design 6.7: effects are C3).
"""

import datetime as dt
from typing import Any

from emh.domain.enums import Effect
from emh.domain.keys import ActionKey
from emh.domain.model import Action


def shadow_row(
    effect: Effect, business_id: str, target: str, *, rule_id: str, rule_version: str, at: dt.datetime
) -> dict[str, Any]:
    key = ActionKey(effect, business_id, target, "none")
    row: dict[str, Any] = {
        "schema_version": "action.v1",
        "key": key.as_dict(),
        "key_hash": key.key_hash(),
        "canonical_tuple_b64": key.tuple_b64(),
        "key_label": key.label(),
        "status": "shadow",
        "fence": 0,
        "calls": 0,
        "rule": {"rule_id": rule_id, "rule_version": rule_version},
        "mode": "shadow",
        "created_at": at.isoformat(),
    }
    return Action.from_obj(row).to_obj()  # validated against the contract before anyone sees it
