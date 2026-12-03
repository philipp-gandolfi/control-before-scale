"""The action store port (Design 3.3, 3.4): one row per action key, written with the decision, moved only by
conditional updates that check status and fence. The SQL adapter (`emh.adapters.sql`) implements it.

Times are passed in; the store never reads a clock (O13). A row carries runtime fields beside its `action.v1` object:
the lease end of the current generation, the time before which no dispatcher may claim it again after a 429, and the
payload the target needs. None of them is part of the key or of the contract.
"""

import datetime as dt
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from emh.domain.enums import State


class StoreError(Exception):
    """A typed failure of the store."""


class DuplicateKeyError(StoreError):
    """The key exists with the same tuple: the second writer stops or reconciles, and never invents a new key."""


class KeyCollisionError(StoreError):
    """The key hash exists with a different tuple: an incident, never a merge (Design 3.3)."""


class StoreUnavailableError(StoreError):
    """The database could not do it now (C5 v4, EM20-14 to EM20-16): no connection or a lost one, a timeout, a deadlock
    victim, a lock wait past its limit, a refused sign-in or permission, the database busy or failing over. Whatever the
    open transaction wrote is rolled back, or, when the reply to COMMIT was lost, may have committed. Capture keeps the
    cursor where it is and reads the page again; the journal then skips an item that did commit. The text names the
    driver's error class and its fixed description only, never the server's message."""


# Keys that name message content, an address or a person, at any depth of a payload or a work item (Design 5.7,
# EM14 G-F24, EM15 G-F41). They are compared without case and without underscores, so `toRecipients` and
# `to_recipients` are one name. `to` and `from` are allowed only with a state as their value: the history of
# `workitem.v1` uses them for states, never for addresses.
CONTENT_KEYS = frozenset(
    {
        "body", "bodypreview", "uniquebody", "subject", "sender", "address", "fromaddress", "toaddress",
        "senderaddress", "senderemail", "emailaddress", "email", "smtp", "smtpaddress", "displayname", "phone",
        "person", "personname", "staffname", "cc", "bcc", "recipient", "recipients", "torecipients", "ccrecipients",
        "bccrecipients", "replyto",
    }
)  # fmt: skip
STATE_KEYS = frozenset({"to", "from"})
STATES = frozenset(s.value for s in State)


def content_keys(value: Any) -> set[str]:
    """Every key in `value`, at any depth of its mappings and lists, that names content, an address or a person."""
    found: set[str] = set()
    stack = [value]
    while stack:
        node = stack.pop()
        if isinstance(node, Mapping):
            for key, inner in node.items():
                name = str(key).casefold().replace("_", "")
                if name in CONTENT_KEYS or (name in STATE_KEYS and not (isinstance(inner, str) and inner in STATES)):
                    found.add(str(key))
                stack.append(inner)
        elif isinstance(node, list | tuple):
            stack.extend(node)
    return found


@dataclass(frozen=True, slots=True)
class StoredAction:
    row: Mapping[str, Any]  # the action.v1 object as stored
    payload: Mapping[str, Any]  # what the target needs, never a message body (Design 5.7)
    lease_until: dt.datetime | None  # end of the current generation's lease while the row is `calling`
    not_before: dt.datetime | None = None  # an `intended` row given back after a 429 waits until then (G-F20)


class Hold(StrEnum):
    """What the holder of a generation finds right before a mutating call (EM14 G-F18)."""

    ROOM = "room"  # the row is still its own, and the lease outlasts the call
    NO_ROOM = "no_room"  # the row is still its own, but the lease ends before the call could
    LOST = "lost"  # another generation holds the row, or it is no longer `calling`


class ActionStore(Protocol):
    def insert(self, row: Mapping[str, Any], payload: Mapping[str, Any]) -> None:
        """Insert a new row. Raises DuplicateKeyError or KeyCollisionError."""
        ...

    def get(self, key_hash: str) -> StoredAction | None: ...

    def find_label(self, key_label: str) -> StoredAction | None:
        """The single row with this key label, or None (a row a payload builds on, G-F23)."""
        ...

    def promote(self, key_hash: str, *, mode: str, stage: str | None, payload: Mapping[str, Any], at: dt.datetime) -> bool:
        """A `shadow` row becomes `intended` once the mode allows its effect; it keeps its key and takes the payload
        of the decision that promotes it (Design 3.4, rule 2; G-F31)."""
        ...

    def claim(self, key_hash: str, *, fence: int, lease_until: dt.datetime, at: dt.datetime) -> bool:
        """`intended` to `calling` with the next generation and one counted call; True for the single winner."""
        ...

    def holds(self, key_hash: str, *, fence: int, until: dt.datetime) -> Hold:
        """Whether the holder of `fence` still has the row, with a lease that lasts beyond `until`."""
        ...

    def release(self, key_hash: str, *, fence: int, not_before: dt.datetime, at: dt.datetime) -> bool:
        """`calling` back to `intended` with no counted call, for a holder after whose calls nothing has taken effect: a
        429, a lease too short to start a call, or a second call that could not be made after a decisive absence (EM15
        G-F36). No dispatcher claims the row before `not_before`."""
        ...

    def take_over(self, key_hash: str, *, old_fence: int, fence: int, lease_until: dt.datetime, at: dt.datetime) -> bool:
        """A successor's claim of a `calling` row whose lease ended before `at`; it counts no call."""
        ...

    def count_call(self, key_hash: str, *, fence: int, until: dt.datetime, at: dt.datetime) -> bool:
        """Count one more mutating call by the holder of `fence`, whose lease must last beyond `until`; refused once a
        row has two."""
        ...

    def finish(
        self,
        key_hash: str,
        *,
        fence: int,
        status: str,
        native_id_hash: str | None,
        last_result: str | None,
        attempts: int,
        at: dt.datetime,
    ) -> bool:
        """`calling` to `published` or `outcome_unknown`, only for the holder of `fence`."""
        ...

    def due(self, at: dt.datetime, limit: int, *, effects: Collection[str], frozen: Collection[str] = ()) -> Sequence[str]:
        """Key hashes that need a dispatcher: `intended` rows whose wait is over, and `calling` rows whose lease ended
        before `at`; only of the given effects, and never of a frozen mailbox (G-F21)."""
        ...

    def held(self, *, effects: Collection[str], frozen: Collection[str] = ()) -> tuple[int, dt.datetime | None]:
        """`intended` rows that `due` never returns, because their effect is not among `effects` or their mailbox is
        frozen, and the oldest one's creation time (EM15 G-F44)."""
        ...


class SnapshotStore(Protocol):
    """The last accepted CargoWise export, so a restart finds it in force (Design 3.2, EM14 G-F26)."""

    def save_snapshot(self, environment: str, export: bytes, control: Mapping[str, Any]) -> None: ...

    def last_snapshot(self, environment: str) -> tuple[bytes, dict[str, Any]] | None: ...


class DatabaseClock(Protocol):
    def database_time(self) -> dt.datetime:
        """The database's own clock, read only to measure the host's offset from it (C5, O21)."""
        ...
