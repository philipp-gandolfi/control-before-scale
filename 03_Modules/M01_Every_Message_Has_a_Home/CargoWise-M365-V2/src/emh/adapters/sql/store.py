"""The SQL store: actions, the capture journal, cursors, work items, the filing journal and the state of the receiving
pipeline (Design 3.3, 3.4, 5.2; C5 v3, O16, O28), in one class for both databases.

SQLite (`emh.adapters.sql.sqlite`) serves the tests, the two-process proofs and the offline demo; Azure SQL
(`emh.adapters.sql.azure`) runs in production, with the schema in `docs/sql/azure-sql.v1.sql`. Both run the same logic
and, where SQL allows it, the same statements (`emh.adapters.sql.statements`). Every state change is a conditional update
that names the status and the fence it expects, so the database decides the single winner, not the caller.

Times are passed in; the store never reads a clock (O13). SQLite keeps them as UTC text of one fixed width, so a text
comparison orders them; Azure SQL keeps them as DATETIMEOFFSET. What comes back is read the same way from both.

A driver error that is not the data's fault (no connection or a lost one, a timeout, a deadlock, a lock wait past its
limit, a refused sign-in or permission) leaves the store as `StoreUnavailableError`, with the driver's error class and
fixed description only: capture keeps its cursor for it and never counts it as an item's crash (C5 v4, EM20-14 to -16).
A broken constraint stays the driver's own error, which the callers that expect one catch.
"""

import abc
import base64
import contextlib
import datetime as dt
import hashlib
import json
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from emh.domain.enums import SCORECARD_EFFECTS, Effect
from emh.domain.model import Action
from emh.inbound.ports import Item
from emh.ports.journal import EntryKind, JournalEntry
from emh.ports.store import (
    DuplicateKeyError,
    Hold,
    KeyCollisionError,
    StoredAction,
    StoreError,
    StoreUnavailableError,
    content_keys,
)


def utc_text(at: dt.datetime) -> str:
    """One fixed-width UTC form, so that text order is time order."""
    if at.tzinfo is None or at.utcoffset() is None:
        raise ValueError("times must carry an offset")
    return at.astimezone(dt.UTC).isoformat(timespec="microseconds")


def as_time(value: Any) -> dt.datetime:
    """A time as either database returns it: UTC text from SQLite, a datetime from Azure SQL (naive only for the
    database's own clock, which is UTC)."""
    if isinstance(value, dt.datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=dt.UTC)
    return dt.datetime.fromisoformat(str(value))


def as_text(value: Any) -> str:
    return utc_text(as_time(value))


def hash_key(key: str | None) -> str:
    """A key that can be long as its SHA-256 (Azure SQL caps an index key at 900 bytes, G-F35): an item's crash key, and
    the immutable ID and change key of a journal entry, whose length Graph does not publish (EM19 G-F79)."""
    return hashlib.sha256((key or "").encode("utf-8")).hexdigest()


def journal_key(mailbox: str, item: Item) -> tuple[str, str, str]:
    return mailbox, hash_key(item.immutable_id), hash_key(item.change_key)


def received_text(item: Item) -> str:
    """The item's receivedDateTime as Graph gave it: the journal's time anchor (EM20-29). Not parsed: a value V2 cannot
    read must not make a journal entry fail."""
    return item.received_at[:64]


def _writes(sql: str) -> bool:
    return sql.lstrip().upper().startswith(("INSERT", "UPDATE"))


def dumps(value: Mapping[str, Any]) -> str:
    return json.dumps(dict(value), sort_keys=True, separators=(",", ":"))


def refuse_content(value: Mapping[str, Any], what: str) -> None:
    """Design 5.7 at any depth (EM14 G-F24): no body, subject, address or person, nested or not."""
    found = content_keys(value)
    if found:
        raise ValueError(f"{what} never carries a message body, a subject, an address or a person: {sorted(found)}")


@dataclass(frozen=True, slots=True)
class Result:
    """What one statement returned, read in full before the next one runs."""

    rows: list[tuple[Any, ...]] = field(default_factory=list)
    rowcount: int = -1

    def one(self) -> tuple[Any, ...] | None:
        return self.rows[0] if self.rows else None

    def first(self) -> tuple[Any, ...]:
        """The row a statement always returns (an aggregate, a row just written): IndexError when it is missing."""
        return self.rows[0]


class SqlStore(abc.ABC):
    """Implements `ActionStore`, the capture `Journal` and `CursorStore`, the filing journal, episodes, delta rounds,
    snapshots and the receiving state's tables; a dialect gives the statements, the time form and the connection."""

    limit_first = False  # where the row limit of `due` goes among the arguments: SQLite's LIMIT last, T-SQL's TOP first

    def __init__(
        self,
        statements: Mapping[str, str],
        integrity: tuple[type[Exception], ...],
        unavailable: tuple[type[Exception], ...] = (),
        data: tuple[type[Exception], ...] = (),
    ) -> None:
        self.statements = dict(statements)
        self.integrity_errors = integrity  # the driver's error classes for a broken constraint
        self.data_errors = data  # a value the column refuses: the data's fault, like a broken constraint
        self.unavailable_errors = unavailable  # the driver's base classes; any other of them is "not now"
        self._depth = 0

    # --- the dialect ---------------------------------------------------------------------------------------------

    @abc.abstractmethod
    def _execute(self, sql: str, args: Sequence[Any]) -> Result:
        """Run one statement and read what it returns, before the next statement runs."""

    def _time(self, at: dt.datetime) -> Any:
        """A time as a parameter: UTC text here; Azure SQL binds a DATETIMEOFFSET."""
        return utc_text(at)

    def time(self, at: dt.datetime) -> Any:
        """A time as this dialect binds it, for a table of the receiving state."""
        return self._time(at)

    @abc.abstractmethod
    def close(self) -> None:
        """Close the connection."""

    @staticmethod
    def describe(exc: Exception) -> str:
        """What `StoreUnavailableError` says about a driver error: its class, never the server's message."""
        return type(exc).__name__

    def run(self, name: str, args: Sequence[Any] = ()) -> Result:
        """One named statement; the state tables (`emh.adapters.sql.state`) use it too. A write must report how many
        rows it changed: a driver that cannot (T-SQL `SET NOCOUNT ON`) would turn an upsert into a lost row, so it
        stops the store instead (EM19, uncertain point 2)."""
        sql = self.statements[name]
        try:
            result = self._execute(sql, args)
        except (*self.integrity_errors, *self.data_errors):
            raise
        except self.unavailable_errors as exc:
            raise StoreUnavailableError(f"{name}: {self.describe(exc)}") from None
        if result.rowcount < 0 and not result.rows and _writes(sql):
            raise StoreUnavailableError(f"{name}: the driver reported no row count; SET NOCOUNT must be OFF")
        return result

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """One write transaction; nested use joins the outer one (the decision and its rows commit together).

        A nested block is not a savepoint: an exception that leaves the outer block rolls everything back, and one that
        is caught inside the outer block keeps the inner writes. No caller relies on an inner rollback (EM14, 2.3).
        """
        if self._depth:
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
            return
        self.run("begin")
        self._depth = 1
        try:
            yield
        except BaseException:
            self._rollback()
            raise
        else:
            try:
                self.run("commit")
            except BaseException:  # a failed COMMIT rolls back too, so the connection holds no open transaction (G-F77)
                self._rollback()
                raise
        finally:
            self._depth = 0

    def _rollback(self) -> None:
        """Roll back, keeping the error that caused it: a connection that is gone ends its transaction on the server."""
        with contextlib.suppress(StoreUnavailableError):
            self.run("rollback")

    def _write(self, name: str, args: Sequence[Any]) -> int:
        with self.transaction():
            return self.run(name, args).rowcount

    def upsert(self, update: str, update_args: Sequence[Any], insert: str, insert_args: Sequence[Any]) -> None:
        """An UPDATE and, when it changed no row, the INSERT, in one transaction. On Azure SQL the UPDATE's lock hint
        holds the key's range, so no other process inserts the same key in between."""
        with self.transaction():
            if self.run(update, update_args).rowcount == 0:
                self.run(insert, insert_args)

    # --- actions -------------------------------------------------------------------------------------------

    def insert(self, row: Mapping[str, Any], payload: Mapping[str, Any]) -> None:
        action = Action.from_obj(row)  # the contract and its domain validators decide what may be stored
        refuse_content(payload, "a payload")
        tuple_bytes = base64.b64decode(action.canonical_tuple_b64, validate=True)
        with self.transaction():
            found = self.run("action.tuple", (action.key_hash,)).one()
            if found is not None:
                if bytes(found[0]) == tuple_bytes:
                    raise DuplicateKeyError(action.key_hash)
                raise KeyCollisionError(action.key_hash)
            rec = action.reconcile
            self.run(
                "action.insert",
                (
                    action.key_hash,
                    tuple_bytes,
                    action.key.effect.value,
                    action.key.business_id,
                    action.key.target_instance,
                    action.key.window_id,
                    action.key_label,
                    action.status.value,
                    action.fence,
                    action.calls,
                    action.rule.rule_id,
                    action.rule.rule_version,
                    action.mode.value,
                    None if action.stage is None else action.stage.value,
                    action.target_native_id_hash,
                    None if rec is None else rec.attempts,
                    None if rec is None or rec.last_result is None else rec.last_result,
                    self._time(dt.datetime.fromisoformat(row["created_at"])),
                    None,
                    dumps(payload),
                ),
            )

    def get(self, key_hash: str) -> StoredAction | None:
        r = self.run("action.get", (key_hash,)).one()
        if r is None:
            return None
        row: dict[str, Any] = {
            "schema_version": "action.v1",
            "key": {"effect": r[1], "business_id": r[2], "target_instance": r[3], "window_id": r[4]},
            "key_hash": key_hash,
            "canonical_tuple_b64": base64.b64encode(bytes(r[0])).decode("ascii"),
            "key_label": r[5],
            "status": r[6],
            "fence": r[7],
            "calls": r[8],
            "rule": {"rule_id": r[9], "rule_version": r[10]},
            "mode": r[11],
            "created_at": as_text(r[16]),
        }
        if r[12] is not None:
            row["stage"] = r[12]
        if r[13] is not None:
            row["target_native_id_hash"] = r[13]
        if r[14] is not None:
            row["reconcile"] = {"attempts": r[14]} | ({} if r[15] is None else {"last_result": r[15]})
        if r[17] is not None:
            row["updated_at"] = as_text(r[17])
        lease = None if r[18] is None else as_time(r[18])
        wait = None if r[20] is None else as_time(r[20])
        return StoredAction(row=Action.from_obj(row).to_obj(), payload=json.loads(r[19]), lease_until=lease, not_before=wait)

    def remember(self, mailbox: str, immutable_id: str) -> None:
        """The copy's locator, kept once: a writer that acts on the copy reads it back by the ID's hash (C7)."""
        h = hashlib.sha256(immutable_id.encode("utf-8")).hexdigest()
        self.run("locator.insert", (mailbox, h, immutable_id, mailbox, h))

    def locate(self, mailbox: str, id_hash: str) -> str | None:
        """The immutable ID of the copy whose hash a work item keeps, or None when V2 never read it."""
        r = self.run("locator.get", (mailbox, id_hash)).one()
        return None if r is None else str(r[0])

    def status_of(self, key_hash: str) -> str | None:
        """The status a key holds, or None when it has no row; the payload is not read."""
        r = self.run("action.status", (key_hash,)).one()
        return None if r is None else str(r[0])

    def find_label(self, key_label: str) -> StoredAction | None:
        rows = self.run("action.by_label", (key_label,)).rows
        return self.get(rows[0][0]) if len(rows) == 1 else None

    def promote(self, key_hash: str, *, mode: str, stage: str | None, payload: Mapping[str, Any], at: dt.datetime) -> bool:
        """A shadow row becomes intended. Only `limited` and `write` call targets, and in `report` and `shadow` only the
        scorecard's effects, the one exception of Design 5.10 (C6 v2, EM22 G-F82)."""
        if mode not in ("limited", "write"):
            stored = self.get(key_hash)
            if stored is None or Effect(stored.row["key"]["effect"]) not in SCORECARD_EFFECTS:
                raise ValueError("in report and shadow only the scorecard's effects call targets")
        refuse_content(payload, "a payload")
        return self._write("action.promote", (mode, stage, dumps(payload), self._time(at), key_hash)) == 1

    def claim(self, key_hash: str, *, fence: int, lease_until: dt.datetime, at: dt.datetime) -> bool:
        args = (fence, self._time(lease_until), self._time(at), key_hash, fence - 1)
        return self._write("action.claim", args) == 1

    def holds(self, key_hash: str, *, fence: int, until: dt.datetime) -> Hold:
        r = self.run("action.holds", (key_hash,)).one()
        if r is None or r[0] != "calling" or int(r[1]) != fence:
            return Hold.LOST
        return Hold.ROOM if as_text(r[2]) > utc_text(until) else Hold.NO_ROOM

    def release(self, key_hash: str, *, fence: int, not_before: dt.datetime, at: dt.datetime) -> bool:
        return self._write("action.release", (self._time(not_before), self._time(at), key_hash, fence)) == 1

    def take_over(self, key_hash: str, *, old_fence: int, fence: int, lease_until: dt.datetime, at: dt.datetime) -> bool:
        if fence <= old_fence:
            raise ValueError("a generation only grows")
        args = (fence, self._time(lease_until), self._time(at), key_hash, old_fence, self._time(at))
        return self._write("action.take_over", args) == 1

    def count_call(self, key_hash: str, *, fence: int, until: dt.datetime, at: dt.datetime) -> bool:
        return self._write("action.count_call", (self._time(at), key_hash, fence, self._time(until))) == 1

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
        if status not in ("published", "outcome_unknown"):
            raise ValueError("a call ends published or outcome_unknown")
        if (status == "published") != (native_id_hash is not None):
            raise ValueError("a published row names its target, and only a published row")
        args = (status, native_id_hash, attempts, last_result, self._time(at), key_hash, fence)
        return self._write("action.finish", args) == 1

    def due(self, at: dt.datetime, limit: int, *, effects: Collection[str], frozen: Collection[str] = ()) -> Sequence[str]:
        if not effects:
            return []
        now = self._time(at)
        kinds = ", ".join("?" for _ in effects)
        held = f" AND target_instance NOT IN ({', '.join('?' for _ in frozen)})" if frozen else ""
        sql = self.statements["action.due"].format(kinds=kinds, held=held)  # placeholders only, never a value
        values = (*sorted(effects), *sorted(frozen), now, now)
        rows = self._execute(sql, (limit, *values) if self.limit_first else (*values, limit)).rows
        return [r[0] for r in rows]

    def held(self, *, effects: Collection[str], frozen: Collection[str] = ()) -> tuple[int, dt.datetime | None]:
        out = " OR ".join(
            part
            for part, on in (
                (f"effect NOT IN ({', '.join('?' for _ in effects)})", effects),
                (f"target_instance IN ({', '.join('?' for _ in frozen)})", frozen),
            )
            if on
        )
        where = f" AND ({out})" if out and effects else ""
        sql = self.statements["action.held"].format(where=where)  # placeholders only, never a value
        r = self._execute(sql, (*sorted(effects), *sorted(frozen)) if where else ()).first()
        return int(r[0]), None if r[1] is None else as_time(r[1])

    # --- work items: the decision that commits with its rows -------------------------------------------------

    def put_workitem(self, workitem_id: str, doc: Mapping[str, Any]) -> None:
        """A work item document as it is, for the effect tests; its state column says what it says, and no sweep ever
        looks at it. The receiving state writes work items through `WorkItemTable`, which sets `sweep_at`."""
        refuse_content(doc, "a work item")
        text, state = dumps(doc), str(doc.get("state") or "unknown")
        self.upsert(
            "workitem.update",
            (text, state, None, None, None, workitem_id),
            "workitem.insert",
            (text, state, None, None, workitem_id),
        )

    def get_workitem(self, workitem_id: str) -> dict[str, Any] | None:
        r = self.run("workitem.get", (workitem_id,)).one()
        return None if r is None else dict(json.loads(r[0]))

    # --- the capture journal and cursors (the ports of `emh.inbound.ports`) -----------------------------------

    def done(self, mailbox: str, item: Item) -> bool:
        r = self.run("journal.finished", journal_key(mailbox, item)).one()
        return r is not None and bool(r[0])

    def begin(self, mailbox: str, item: Item) -> bool:
        key = journal_key(mailbox, item)
        with self.transaction():
            self.run("journal.begin", (*key, received_text(item), *key))
            r = self.run("journal.finished", key).first()  # inserted above, or there before
        return not bool(r[0])

    def finish_item(self, mailbox: str, item: Item) -> None:
        self._write("journal.finish", journal_key(mailbox, item))

    def dead_letter(self, mailbox: str, folder: str, item: Item, reason: str) -> None:
        self._write("dead_letter.insert", (mailbox, folder, item.immutable_id, received_text(item), reason))

    def dead_letters(self) -> list[tuple[str, str, str, str, str]]:
        return [(str(r[0]), str(r[1]), str(r[2]), str(r[3]), str(r[4])) for r in self.run("dead_letter.all").rows]

    def get_cursor(self, mailbox: str, folder: str) -> str | None:
        r = self.run("cursor.get", (mailbox, folder)).one()
        return None if r is None else r[0]

    def set_cursor(self, mailbox: str, folder: str, link: str | None) -> None:
        self.upsert("cursor.update", (link, mailbox, folder), "cursor.insert", (mailbox, folder, link))

    def crashes(self, mailbox: str, folder: str, key: str | None) -> int:
        r = self.run("crash.get", (mailbox, folder, hash_key(key))).one()
        return 0 if r is None else int(r[0])

    def crash(self, mailbox: str, folder: str, key: str | None) -> None:
        args = (mailbox, folder, hash_key(key))
        self.upsert("crash.update", args, "crash.insert", args)

    # --- delta rounds and the database's clock (C5) -----------------------------------------------------------

    def delta_completed(self, mailbox: str, folder: str, at: dt.datetime) -> None:
        t = self._time(at)
        self.upsert("delta.update", (t, mailbox, folder, t), "delta.insert", (mailbox, folder, t, mailbox, folder))

    def delta_last(self, mailbox: str, folders: Sequence[str]) -> dt.datetime | None:
        rows = {r[0]: r[1] for r in self.run("delta.of", (mailbox,)).rows}
        if not folders or any(f not in rows for f in folders):
            return None
        return min(as_time(rows[f]) for f in folders)

    def database_time(self) -> dt.datetime:
        """The database's own clock, read only to measure the host's offset from it (O21); V2 never decides by it."""
        r = self.run("clock").first()
        return as_time(r[0])

    # --- the snapshot in force (Design 3.2, EM14 G-F26) ---------------------------------------------------------

    def save_snapshot(self, environment: str, export: bytes, control: Mapping[str, Any]) -> None:
        text = dumps(control)
        self.upsert("snapshot.update", (export, text, environment), "snapshot.insert", (environment, export, text))

    def last_snapshot(self, environment: str) -> tuple[bytes, dict[str, Any]] | None:
        r = self.run("snapshot.get", (environment,)).one()
        return None if r is None else (bytes(r[0]), dict(json.loads(r[1])))

    def snapshot_control(self, environment: str) -> dict[str, Any] | None:
        """The control document of the snapshot in force, without its export: the timer's read model age (EM20-18)."""
        r = self.run("snapshot.control", (environment,)).one()
        return None if r is None else dict(json.loads(r[0]))

    # --- the filing journal (C4; EM03 F08): appended, never changed ---------------------------------------------

    def journal_append(self, e: JournalEntry) -> int:
        args = (
            e.kind.value,
            e.code,
            self._time(e.at),
            e.workitem_id,
            e.job,
            e.mailbox_code,
            e.data_type,
            e.key_label,
            e.ref_hash,
            e.supersedes,
        )
        try:
            r = self.run("filing.append", args).first()  # the new row's sequence number
        except self.integrity_errors as exc:
            raise StoreError("the entry breaks the journal's rules, or supersedes what is superseded already") from exc
        return int(r[0])

    def journal_entries(self, *, workitem_id: str | None, job: str | None, current: bool) -> list[tuple[int, JournalEntry]]:
        if (workitem_id is None) == (job is None):
            raise ValueError("name a work item or a job")
        name = ("filing.by_item" if workitem_id is not None else "filing.by_job") + (".current" if current else "")
        rows = self.run(name, (workitem_id if workitem_id is not None else job,)).rows
        return [
            (int(r[0]), JournalEntry(EntryKind(r[1]), r[2], as_time(r[3]), r[4], r[5], r[6], r[7], r[8], r[9], r[10]))
            for r in rows
        ]

    # --- fail-open episodes (M25, EM16 G-F51): one open episode per mailbox, shared by every process ---------------

    def open_episode(self, mailbox: str, at: dt.datetime) -> bool:
        return self.run("episode.open", (mailbox, self._time(at), mailbox)).rowcount == 1  # a CHECK still raises

    def close_episode(self, mailbox: str, at: dt.datetime) -> bool:
        t = self._time(at)
        return self.run("episode.close", (t, t, mailbox)).rowcount == 1

    def episodes(self, mailbox: str) -> list[tuple[str, str | None]]:
        rows = self.run("episode.all", (mailbox,)).rows
        return [(as_text(r[0]), None if r[1] is None else as_text(r[1])) for r in rows]


class SqlJournal:
    """The `Journal` port of capture on the SQL store."""

    def __init__(self, store: SqlStore) -> None:
        self._s = store

    def begin(self, mailbox: str, item: Item) -> bool:
        return self._s.begin(mailbox, item)

    def finish(self, mailbox: str, item: Item) -> None:
        self._s.finish_item(mailbox, item)

    def done(self, mailbox: str, item: Item) -> bool:
        return self._s.done(mailbox, item)

    def dead_letter(self, mailbox: str, folder: str, item: Item, reason: str) -> None:
        self._s.dead_letter(mailbox, folder, item, reason)


class SqlCursors:
    """The `CursorStore` port of capture on the SQL store."""

    def __init__(self, store: SqlStore) -> None:
        self._s = store

    def get(self, mailbox: str, folder: str) -> str | None:
        return self._s.get_cursor(mailbox, folder)

    def set(self, mailbox: str, folder: str, link: str | None) -> None:
        self._s.set_cursor(mailbox, folder, link)

    def crashes(self, mailbox: str, folder: str, key: str | None) -> int:
        return self._s.crashes(mailbox, folder, key)

    def crash(self, mailbox: str, folder: str, key: str | None) -> None:
        self._s.crash(mailbox, folder, key)


class SqlFilingJournal:
    """The `FilingJournal` port of filing on the SQL store."""

    def __init__(self, store: SqlStore) -> None:
        self._s = store

    def append(self, entry: JournalEntry) -> int:
        return self._s.journal_append(entry)

    def entries(self, *, workitem_id: str | None = None, job: str | None = None) -> list[tuple[int, JournalEntry]]:
        return self._s.journal_entries(workitem_id=workitem_id, job=job, current=False)

    def current(self, *, workitem_id: str | None = None, job: str | None = None) -> list[tuple[int, JournalEntry]]:
        return self._s.journal_entries(workitem_id=workitem_id, job=job, current=True)


class SqlEpisodes:
    """The `Episodes` port of fail-open on the SQL store."""

    def __init__(self, store: SqlStore) -> None:
        self._s = store

    def open_episode(self, mailbox: str, at: dt.datetime) -> bool:
        return self._s.open_episode(mailbox, at)

    def close_episode(self, mailbox: str, at: dt.datetime) -> bool:
        return self._s.close_episode(mailbox, at)


class SqlDeltaRuns:
    """The `DeltaRuns` port of capture on the SQL store."""

    def __init__(self, store: SqlStore) -> None:
        self._s = store

    def completed(self, mailbox: str, folder: str, at: dt.datetime) -> None:
        self._s.delta_completed(mailbox, folder, at)

    def last(self, mailbox: str, folders: Sequence[str]) -> dt.datetime | None:
        return self._s.delta_last(mailbox, folders)
