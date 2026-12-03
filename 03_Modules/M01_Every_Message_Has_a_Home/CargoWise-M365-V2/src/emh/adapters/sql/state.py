"""The state of the receiving pipeline in the SQL store (C5 v3, O28; Design 2A, 5.7; ADR-019).

The receiver keeps six mappings between messages (`emh.inbound.pipeline.Receiver`): identities, known deliveries,
the thread memory, work items, draft counts and open requests. In memory they are dictionaries; here each is a table,
read and written through the store's named statements, so a restart, or another process, finds what the last
committed message left. Each write joins the transaction that is open, the item's own when capture runs it in one
(`emh.inbound.capture.Capture.atomic`).

What the tables hold: hashes, identifiers and codes. A thread entry keeps no text and no Message-ID in clear: its key
is the SHA-256 of the normalized Message-ID, and it names the mailbox and immutable ID of its message, the lines of it
V2 counted and the SHA-256 of that text, so the text can be read again from the mailbox and checked (ADR-019).

The state only grows: the receiver never removes an entry, and a table refuses a removal, a replaced identity entry, a
replaced delivery or a replaced thread entry. A thread entry is written once (EM19 G-F74): a second message with the
same Message-ID, a collision, keeps the first one's locator, as the identity keeps its first entry.
"""

import datetime as dt
import json
from abc import abstractmethod
from collections.abc import Iterator, MutableMapping
from dataclasses import dataclass
from typing import Any

from emh.adapters.sql.store import SqlStore, dumps, refuse_content, utc_text
from emh.domain.enums import IdentityKind, State
from emh.domain.model import WorkItem
from emh.inbound.identity import Entry, IdentityRegistry, KnownDeliveries, sha256
from emh.inbound.threads import ThreadEntry, ThreadMemory


class StateGrowsOnlyError(TypeError):
    """The receiving state only grows: nothing is removed, and no entry or delivery is replaced by another."""


def encode_lines(lines: tuple[int, ...] | None) -> str | None:
    """Line numbers as ranges, `0-4,7`; None stays None (the whole text), and no line is the empty text."""
    if lines is None:
        return None
    out: list[str] = []
    i = 0
    while i < len(lines):
        j = i
        while j + 1 < len(lines) and lines[j + 1] == lines[j] + 1:
            j += 1
        out.append(str(lines[i]) if i == j else f"{lines[i]}-{lines[j]}")
        i = j + 1
    return ",".join(out)


def decode_lines(text: str | None) -> tuple[int, ...] | None:
    if text is None:
        return None
    out: list[int] = []
    for part in filter(None, text.split(",")):
        first, _, last = part.partition("-")
        out.extend(range(int(first), int(last or first) + 1))
    return tuple(out)


def _iso(value: Any) -> str:
    """A delivery's received time as the registry wrote it: SQLite keeps the text, Azure SQL a DATETIMEOFFSET."""
    return value.isoformat() if isinstance(value, dt.datetime) else str(value)


def _day(value: Any) -> dt.date:
    """A DATE column as either driver returns it: text from SQLite, a date (or a datetime at midnight) from Azure SQL."""
    if isinstance(value, dt.datetime):
        return value.date()
    return value if isinstance(value, dt.date) else dt.date.fromisoformat(str(value))


class _Table[K, V](MutableMapping[K, V]):
    """One table as a mapping: `<name>.get`, `.update`, `.insert`, `.keys` and `.count` of the store's statements."""

    name = ""

    def __init__(self, store: SqlStore) -> None:
        self._s = store

    @abstractmethod
    def _key(self, key: K) -> tuple[Any, ...]:
        """The key's columns."""

    @abstractmethod
    def _key_of(self, row: tuple[Any, ...]) -> K:
        """A key from the row of `<name>.keys`."""

    @abstractmethod
    def _values(self, value: V) -> tuple[Any, ...]:
        """The value's columns."""

    @abstractmethod
    def _value_of(self, row: tuple[Any, ...]) -> V:
        """A value from the row of `<name>.get`."""

    def __getitem__(self, key: K) -> V:
        r = self._s.run(f"{self.name}.get", self._key(key)).one()
        if r is None:
            raise KeyError(key)
        return self._value_of(r)

    def __setitem__(self, key: K, value: V) -> None:
        args = (*self._values(value), *self._key(key))
        self._s.upsert(f"{self.name}.update", args, f"{self.name}.insert", args)

    def __delitem__(self, key: K) -> None:
        raise StateGrowsOnlyError("the receiving state only grows: nothing is removed")

    def __iter__(self) -> Iterator[K]:
        return iter([self._key_of(r) for r in self._s.run(f"{self.name}.keys").rows])

    def __len__(self) -> int:
        return int(self._s.run(f"{self.name}.count").first()[0])


class KnownTable(_Table[str, str]):
    """`KnownDeliveries.index`: a forward's key (its quote's and attachments' hashes) to the work item it belongs to."""

    name = "known"

    def _key(self, key: str) -> tuple[Any, ...]:
        return (key,)

    def _key_of(self, row: tuple[Any, ...]) -> str:
        return str(row[0])

    def _values(self, value: str) -> tuple[Any, ...]:
        return (value,)

    def _value_of(self, row: tuple[Any, ...]) -> str:
        return str(row[0]).strip()


class ThreadTable(_Table[str, ThreadEntry]):
    """`ThreadMemory.entries`: the SHA-256 of a normalized Message-ID to its entry, without the text (ADR-019)."""

    name = "thread"

    def _key(self, key: str) -> tuple[Any, ...]:
        return (key,)

    def _key_of(self, row: tuple[Any, ...]) -> str:
        return str(row[0])

    def _values(self, value: ThreadEntry) -> tuple[Any, ...]:
        digest = sha256(value.text) if value.text is not None else value.text_sha256
        return (
            1 if value.ours else 0,
            value.job,
            value.workitem_id,
            value.owner_ref,
            value.mailbox,
            value.immutable_id,
            encode_lines(value.lines),
            digest,
        )

    def _value_of(self, row: tuple[Any, ...]) -> ThreadEntry:
        ours, job, workitem_id, owner_ref, mailbox, immutable_id, lines, digest = row
        return ThreadEntry(None, job, workitem_id, owner_ref, bool(ours), mailbox, immutable_id, decode_lines(lines), digest)

    def _insert(self, key: str, value: ThreadEntry) -> bool:
        """Insert the entry unless the key holds one; True when this call wrote it."""
        return self._s.run("thread.insert", (*self._values(value), *self._key(key), *self._key(key))).rowcount == 1

    def __setitem__(self, key: str, value: ThreadEntry) -> None:
        with self._s.transaction():
            if not self._insert(key, value) and self._values(self[key]) != self._values(value):
                raise StateGrowsOnlyError("a thread entry is never replaced by another")

    def setdefault(self, key: str, default: ThreadEntry | None = None) -> ThreadEntry:
        """The entry the key holds, written now if there was none: `ThreadMemory.add`, where the first message wins."""
        if default is None:
            raise TypeError("a thread entry has no default")
        with self._s.transaction():
            self._insert(key, default)
            return self[key]


def sweep_at(item: WorkItem) -> dt.datetime | None:
    """When a sweep first looks at a work item, as its document gives it: a wait at its deadline, a review item at the
    review list's deadline (the fail-open gate), anything else never. The deadline sweep moves a client wait on
    (`WorkItemTable.reschedule`); a later save of the same wait keeps that (`sweep_key`)."""
    if item.state in (State.WAITING_ON_US, State.WAITING_ON_THEM):
        return item.due_at
    if item.state is State.REVIEW and item.review is not None:
        return item.review.due_at
    return None


def sweep_key(item: WorkItem) -> str | None:
    """The wait or review a `sweep_at` belongs to: its state, its deadline and how many waits the item has opened. A
    save that keeps all three is the same wait, and the sweep's progress on it stands (EM22 G-F81); anything else
    starts again from the document."""
    at = sweep_at(item)
    if at is None:
        return None
    cycle = sum(1 for h in item.history or [] if h.to is item.state)
    return f"{item.state.value}|{utc_text(at)}|{cycle}"


class WorkItemTable(_Table[str, WorkItem]):
    """`Receiver.items`: work items in the order they arrived, as `workitem.v1` documents."""

    name = "workitem"

    def _key(self, key: str) -> tuple[Any, ...]:
        return (key,)

    def _key_of(self, row: tuple[Any, ...]) -> str:
        return str(row[0]).strip()

    def _values(self, value: WorkItem) -> tuple[Any, ...]:
        doc = value.to_obj()
        refuse_content(doc, "a work item")
        sweep = sweep_at(value)
        return (dumps(doc), value.state.value, None if sweep is None else self._s.time(sweep), sweep_key(value))

    def _value_of(self, row: tuple[Any, ...]) -> WorkItem:
        return WorkItem.from_obj(json.loads(row[0]))

    def __setitem__(self, key: str, value: WorkItem) -> None:
        if value.workitem_id != key:
            raise ValueError("a work item is stored under its own ID")
        doc, state, sweep, wait = self._values(value)
        self._s.upsert("workitem.update", (doc, state, wait, sweep, wait, key), "workitem.insert", (doc, state, sweep, wait, key))

    def _limited(self, name: str, args: tuple[Any, ...], limit: int) -> list[tuple[Any, ...]]:
        return self._s.run(name, (limit, *args) if self._s.limit_first else (*args, limit)).rows

    def due(self, at: dt.datetime, limit: int) -> list[WorkItem]:
        """Waits the deadline sweep must look at by `at`, earliest first (C6 v1, O30)."""
        return [WorkItem.from_obj(json.loads(r[0])) for r in self._limited("workitem.due", (self._s.time(at),), limit)]

    def reschedule(self, workitem_id: str, at: dt.datetime | None) -> None:
        """When the sweep looks at a client wait next, the desk lead's time once OD is proposed; None when nothing is
        left to do for it until its document changes again."""
        self._s.run("workitem.reschedule", (None if at is None else self._s.time(at), workitem_id))

    def in_review(self, limit: int) -> list[WorkItem]:
        """The open review items by their deadline, earliest first, for the fail-open gate (M25)."""
        return [WorkItem.from_obj(json.loads(r[0])) for r in self._limited("workitem.review", (), limit)]

    def pages(self, size: int = 500) -> Iterator[WorkItem]:
        """Every work item in the order it arrived, read a page at a time: what the Monday Scorecard counts."""
        after = 0
        while True:
            rows = self._limited("workitem.page", (after,), size)
            yield from (WorkItem.from_obj(json.loads(r[1])) for r in rows)
            if len(rows) < size:
                return
            after = int(rows[-1][0])


class DraftCountTable(_Table[tuple[str, dt.date], int]):
    """`Receiver.draft_counts`: drafts per sender domain (its SHA-256) and day."""

    name = "draft"

    def _key(self, key: tuple[str, dt.date]) -> tuple[Any, ...]:
        return (key[0], key[1].isoformat())

    def _key_of(self, row: tuple[Any, ...]) -> tuple[str, dt.date]:
        return str(row[0]), _day(row[1])

    def _values(self, value: int) -> tuple[Any, ...]:
        return (int(value),)

    def _value_of(self, row: tuple[Any, ...]) -> int:
        return int(row[0])


class RequestTable(_Table[str, str]):
    """`Receiver.requests`: the work item of our request for a document to the document type it asked for."""

    name = "open_request"

    def _key(self, key: str) -> tuple[Any, ...]:
        return (key,)

    def _key_of(self, row: tuple[Any, ...]) -> str:
        return str(row[0]).strip()

    def _values(self, value: str) -> tuple[Any, ...]:
        return (value,)

    def _value_of(self, row: tuple[Any, ...]) -> str:
        return str(row[0])


class IdentityTable(MutableMapping[str, list[Entry]]):
    """`IdentityRegistry.by_value`: an identity value (the SHA-256 of the Message-ID, or the fingerprint) to its entries,
    each with its deliveries. Entries and deliveries are appended; an entry's collision ID may be set."""

    def __init__(self, store: SqlStore) -> None:
        self._s = store

    def _deliveries(self, workitem_id: str) -> list[tuple[str, str, str]]:
        rows = self._s.run("identity.deliveries", (workitem_id,)).rows
        return [(str(r[1]), str(r[2]), _iso(r[3])) for r in rows]

    def __getitem__(self, value: str) -> list[Entry]:
        rows = self._s.run("identity.entries", (value,)).rows
        if not rows:
            raise KeyError(value)
        return [
            Entry(str(r[1]), IdentityKind(r[2]), value, str(r[3]), None if r[4] is None else str(r[4]), self._deliveries(r[1]))
            for r in rows
        ]

    def __setitem__(self, value: str, entries: list[Entry]) -> None:
        with self._s.transaction():
            stored = {int(r[0]): r for r in self._s.run("identity.entries", (value,)).rows}
            if len(entries) < len(stored):
                raise StateGrowsOnlyError("an identity entry is never removed")
            for ordinal, e in enumerate(entries):
                if e.value_hash != value:
                    raise ValueError("an entry is stored under its own identity value")
                row = stored.get(ordinal)
                if row is None:
                    args = (value, ordinal, e.workitem_id, e.kind.value, e.fingerprint, e.collision_id)
                    self._s.run("identity.insert", args)
                    known: list[tuple[str, str, str]] = []
                else:
                    if str(row[1]) != e.workitem_id:
                        raise StateGrowsOnlyError("an identity entry is never replaced by another")
                    if row[4] != e.collision_id:
                        self._s.run("identity.collision", (e.collision_id, value, ordinal))
                    known = self._deliveries(e.workitem_id)
                if [d[:2] for d in e.deliveries[: len(known)]] != [d[:2] for d in known]:
                    raise StateGrowsOnlyError("a delivery is never removed or replaced")
                for n, (mailbox, iid_hash, received_at) in enumerate(e.deliveries[len(known) :], start=len(known)):
                    self._s.run("identity.delivery", (e.workitem_id, n, mailbox, iid_hash, received_at))

    def __delitem__(self, value: str) -> None:
        raise StateGrowsOnlyError("the receiving state only grows: nothing is removed")

    def __iter__(self) -> Iterator[str]:
        return iter([str(r[0]) for r in self._s.run("identity.keys").rows])

    def __len__(self) -> int:
        return int(self._s.run("identity.count").first()[0])


@dataclass(frozen=True, slots=True)
class ReceivingState:
    """The receiver's six mappings on one store; pass them to `Receiver` (`emh.app.worker`)."""

    registry: IdentityRegistry
    known: KnownDeliveries
    threads: ThreadMemory
    items: MutableMapping[str, WorkItem]
    draft_counts: MutableMapping[tuple[str, dt.date], int]
    requests: MutableMapping[str, str]


def receiving_state(store: SqlStore) -> ReceivingState:
    return ReceivingState(
        IdentityRegistry(IdentityTable(store)),
        KnownDeliveries(KnownTable(store)),
        ThreadMemory(ThreadTable(store)),
        WorkItemTable(store),
        DraftCountTable(store),
        RequestTable(store),
    )
