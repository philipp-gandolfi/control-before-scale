"""The outbox (Design 3.4, rules 1 and 2; Design 5.10): the only way to affect the outside world is a row.

A proposal from the receiving end is admitted as `intended` only when the mode, the stage and the tenant acceptance
allow its effect; otherwise it is recorded as `shadow`. The row commits in the caller's transaction, together with the
decision. A second insert of the same key fails: the second writer stops, or promotes the existing shadow row once the
mode allows the effect, and never invents a new key. A promoted row takes the payload of the decision that
promotes it: a new template version may have renamed the folder it creates (EM14 G-F31).
"""

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain.enums import SCORECARD_EFFECTS, STAGE_OF_EFFECT, Effect, Mode, Stage
from emh.domain.model import Action
from emh.ports.store import ActionStore, DuplicateKeyError, StoreError


@dataclass(frozen=True, slots=True)
class Admission:
    mode: Mode
    stages: frozenset[Stage]  # the `limited` stages switched on
    dispatchable: frozenset[Effect]  # effects with a target adapter whose tenant acceptance passed (Design 5.10)

    def decide(self, effect: Effect) -> tuple[str, Stage | None]:
        """The status a new row gets, and its stage."""
        stage = STAGE_OF_EFFECT.get(effect) if self.mode is Mode.LIMITED else None
        if effect is Effect.TEAMS_POST:  # Teams posts stay in shadow (F17)
            return "shadow", None
        if self.mode in (Mode.REPORT, Mode.SHADOW) and effect not in SCORECARD_EFFECTS:
            return "shadow", None
        if effect is Effect.EDOCS_ATTACH and self.mode is not Mode.WRITE:
            return "shadow", None
        if stage is not None and stage not in self.stages:
            return "shadow", None
        if effect not in self.dispatchable:
            return "shadow", None
        return "intended", stage


def admit(row: Mapping[str, Any], admission: Admission) -> dict[str, Any]:
    """The proposal as the row this mode records: status, mode and stage set, validated against action.v1."""
    effect = Effect(row["key"]["effect"])
    status, _ = admission.decide(effect)
    out = {k: v for k, v in row.items() if k != "stage"}
    out["status"] = status
    out["mode"] = admission.mode.value
    out["calls"] = 0
    out["fence"] = 0
    stage_of = STAGE_OF_EFFECT.get(effect) if admission.mode is Mode.LIMITED else None
    if stage_of is not None:  # in `limited` every staged effect names its stage, recorded or not (action.v1)
        out["stage"] = stage_of.value
    return Action.from_obj(out).to_obj()


def record(
    store: ActionStore, row: Mapping[str, Any], payload: Mapping[str, Any], admission: Admission, *, at: dt.datetime
) -> str:
    """Record one proposal; return the status the key holds afterwards. Call it inside the decision's transaction."""
    admitted = admit(row, admission)
    try:
        store.insert(admitted, payload)
    except DuplicateKeyError:
        existing = store.get(admitted["key_hash"])
        if existing is None:
            raise StoreError("a duplicate key without a row") from None
        if admitted["status"] == "intended" and existing.row["status"] == "shadow":
            if store.promote(admitted["key_hash"], mode=admitted["mode"], stage=admitted.get("stage"), payload=payload, at=at):
                return "intended"
            existing = store.get(admitted["key_hash"]) or existing  # another writer moved it first
        return str(existing.row["status"])
    return str(admitted["status"])
