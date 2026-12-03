"""Shared helpers for the effect tests (C3): MODEL action rows per effect, a pinned clock and an alarm collector."""

import datetime as dt
import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from emh.domain.enums import Effect, Mode, Stage
from emh.domain.keys import ActionKey
from emh.effects.outbox import Admission, admit

T0 = dt.datetime(2026, 12, 7, 15, 0, tzinfo=dt.UTC)
WORKITEM = "7f3c1a2b-4d5e-4f60-8a71-0b2c3d4e5f60"
MAILBOX = "HOU01-OCEAN-IMPORT"
WEEK = "2026-W50@America/Chicago"
DOC = hashlib.sha256(b"MODEL commercial invoice").hexdigest()
FOLDER = "folder-21"  # the property of the MODEL folder a move goes to (C4: a move names its folder by its label)

# One MODEL business ID, window and payload per dispatchable effect (action.v1, revision 6).
CASES: dict[Effect, tuple[str, str, dict[str, Any]]] = {
    Effect.CATEGORY_SET: (f"workitem:{WORKITEM}|wait:1|cat:W1", "none", {}),
    Effect.CATEGORY_REMOVE: (f"workitem:{WORKITEM}|wait:1|cat:W2", "none", {}),
    Effect.CATEGORY_ENSURE: ("template:ocean-import-clerk|category:W1", "none", {"name": "W1", "color": "preset2"}),
    Effect.FOLDER_ENSURE: (
        "template:ocean-import-clerk|client:CUS-KEL|purpose:po",
        "none",
        {"parent": "inbox", "name": "PO"},
    ),
    Effect.FOLDER_RENAME: ("template:ocean-import-clerk|area:20", "none", {"name": "20 Quotes (MODEL)"}),
    Effect.FOLDER_MOVE: (
        f"workitem:{WORKITEM}|filing:1",
        "none",
        {"message": WORKITEM, "source": "inbox", "folder_label": FOLDER},
    ),
    Effect.FOLDER_MOVE_REVERSE: (
        f"workitem:{WORKITEM}|filing:1|reverse",
        "none",
        {"message": WORKITEM, "folder_label": FOLDER, "back_to": "inbox"},
    ),
    Effect.DRAFT_CREATE: (f"workitem:{WORKITEM}|draft:1", "none", {"text_id": "status.v1"}),
    Effect.LIST_CREATE: (f"workitem:{WORKITEM}", "none", {"list": "pilot-hou01"}),
    Effect.LIST_REVISE: (f"workitem:{WORKITEM}|rev:1", "none", {"list": "pilot-hou01", "expected_rev": 0}),
    Effect.SCORECARD_PUBLISH: (
        "scorecard:branch_manager",
        WEEK,
        {"path": "scorecards/branch_manager/2026-W50.html", "digest": "d50"},
    ),
    Effect.SCORECARD_MAIL_DRAFT: ("scorecard:branch_manager", WEEK, {"text_id": "scorecard.v1"}),
    Effect.SCORECARD_MAIL_SEND: ("scorecard:branch_manager", WEEK, {}),
    Effect.EDOCS_ATTACH: (f"job:S900000010|doc:{DOC}", "none", {"hash": DOC}),
}

EVERYTHING = Admission(Mode.WRITE, frozenset(Stage), frozenset(CASES))


def admitting(targets: Iterable[Effect]) -> Admission:
    """`write` with every stage, for exactly the effects that have a target: what the dispatcher may claim."""
    return Admission(Mode.WRITE, frozenset(Stage), frozenset(targets))


def proposal(effect: Effect, *, target: str = MAILBOX) -> dict[str, Any]:
    """A complete shadow row, as the receiving end proposes it."""
    business_id, window, _ = CASES[effect]
    key = ActionKey(effect, business_id, target, window)
    return {
        "schema_version": "action.v1",
        "key": key.as_dict(),
        "key_hash": key.key_hash(),
        "canonical_tuple_b64": key.tuple_b64(),
        "key_label": key.label(),
        "status": "shadow",
        "fence": 0,
        "calls": 0,
        "rule": {"rule_id": "effects-test", "rule_version": "1"},
        "mode": "shadow",
        "created_at": T0.isoformat(),
    }


def intended(effect: Effect, admission: Admission = EVERYTHING, *, target: str = MAILBOX) -> dict[str, Any]:
    return admit(proposal(effect, target=target), admission)


def payload(effect: Effect, **extra: Any) -> dict[str, Any]:
    return CASES[effect][2] | extra


@dataclass
class Clock:
    at: dt.datetime = T0

    def __call__(self) -> dt.datetime:
        return self.at

    def advance(self, seconds: float) -> None:
        self.at += dt.timedelta(seconds=seconds)


@dataclass
class AlarmLog:
    raised: list[tuple[str, str]] = field(default_factory=list)

    def alarm(self, code: str, key_hash: str) -> None:
        self.raised.append((code, key_hash))

    def codes(self) -> list[str]:
        return [c for c, _ in self.raised]


MOVES = frozenset({Effect.FOLDER_MOVE, Effect.FOLDER_MOVE_REVERSE})


def ready(world: Any) -> None:
    """The MODEL message in the inbox."""
    world.put_message(MAILBOX, WORKITEM, "inbox")


def with_folder(world: Any, effect: Effect) -> None:
    """The MODEL folder a move takes the message to (C4), once, and only for a move."""
    if effect in MOVES and not any(f[3] == FOLDER for f in world.folders(MAILBOX)):
        world.put_folder(MAILBOX, FOLDER)
