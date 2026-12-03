"""FAKE targets with a lost response (Design 3.4, 5.6): one per effect family, state kept in one SQLite file so that
two operating-system processes see the same world. Never used against a tenant.

Each fake behaves like its target as documented (F17 to F19, F38, F39, F47) and as the reconcile table of Design 3.4
reads it. A fault plan makes the next call apply the effect and then drop the response (`drop`), fail before applying
(`fail`), be refused (`reject`), or be throttled with a 429 and `Retry-After` (`throttle`). Every call that reaches a
fake is logged, so a test can count the calls that reached it.
Nothing is ever removed from the world: labels are rewritten, folders renamed, messages moved.
"""

import json
import sqlite3
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from emh.domain.enums import Effect
from emh.ports.effects import (
    CallRejectedError,
    CallSupersededError,
    CallThrottledError,
    CallUncertainError,
    EffectTarget,
    ReadKind,
    ReadResult,
)
from emh.ports.layout import ObservedCategory, ObservedFolder

WORLD = """
CREATE TABLE IF NOT EXISTS calls (seq INTEGER PRIMARY KEY AUTOINCREMENT, effect TEXT NOT NULL, label TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS faults (
  effect TEXT PRIMARY KEY, kind TEXT NOT NULL, remaining INTEGER NOT NULL, retry_after REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS labels (mailbox TEXT, message TEXT, names TEXT NOT NULL, PRIMARY KEY (mailbox, message));
CREATE TABLE IF NOT EXISTS master (mailbox TEXT, name TEXT, color TEXT NOT NULL, PRIMARY KEY (mailbox, name));
CREATE TABLE IF NOT EXISTS folder (id INTEGER PRIMARY KEY AUTOINCREMENT, mailbox TEXT, parent TEXT, name TEXT, prop TEXT);
CREATE TABLE IF NOT EXISTS location (mailbox TEXT, message TEXT, folder TEXT NOT NULL, PRIMARY KEY (mailbox, message));
CREATE TABLE IF NOT EXISTS draft (id INTEGER PRIMARY KEY AUTOINCREMENT, mailbox TEXT, token TEXT, sent INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS item (id INTEGER PRIMARY KEY AUTOINCREMENT, list TEXT, action_key TEXT, rev INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS revision (item_key TEXT, label TEXT, PRIMARY KEY (item_key, label));
CREATE TABLE IF NOT EXISTS file (path TEXT PRIMARY KEY, digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS document (
  id INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT, hash TEXT, token TEXT, record_type TEXT NOT NULL DEFAULT 'unknown'
);
"""


class FakeWorld:
    """The shared state of every fake target."""

    def __init__(self, path: str | Path) -> None:
        self.db = sqlite3.connect(str(path), timeout=30.0, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(WORLD)

    def plan(self, effect: Effect, kind: str, times: int = 1, *, retry_after: float = 0.0) -> None:
        """The next `times` calls of this effect fail in the given way: drop, fail, reject or throttle."""
        if kind not in ("drop", "fail", "reject", "throttle"):
            raise ValueError(kind)
        self.db.execute(
            "INSERT INTO faults (effect, kind, remaining, retry_after) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(effect) DO UPDATE SET kind = excluded.kind, remaining = excluded.remaining, "
            "retry_after = excluded.retry_after",
            (effect.value, kind, times, retry_after),
        )

    def calls(self, effect: Effect | None = None) -> int:
        if effect is None:
            return int(self.db.execute("SELECT count(*) FROM calls").fetchone()[0])
        return int(self.db.execute("SELECT count(*) FROM calls WHERE effect = ?", (effect.value,)).fetchone()[0])

    def _fault(self, effect: str) -> tuple[str, float] | None:
        r = self.db.execute("SELECT kind, remaining, retry_after FROM faults WHERE effect = ?", (effect,)).fetchone()
        if r is None or r[1] <= 0:
            return None
        self.db.execute("UPDATE faults SET remaining = remaining - 1 WHERE effect = ?", (effect,))
        return str(r[0]), float(r[2])

    def mutate(self, action: Mapping[str, Any], apply: Callable[[], str]) -> str:
        """One call: log it, honor the fault plan, apply the effect, and maybe drop the response."""
        effect = action["key"]["effect"]
        self.db.execute("INSERT INTO calls (effect, label) VALUES (?, ?)", (effect, action["key_label"]))
        fault, retry_after = self._fault(effect) or (None, 0.0)
        if fault == "fail":
            raise CallUncertainError("timeout before the target applied anything")
        if fault == "reject":
            raise CallRejectedError("the target refused")
        if fault == "throttle":
            raise CallThrottledError(retry_after)
        native = apply()
        if fault == "drop":
            raise CallUncertainError("the effect applied and the response was lost")
        return native

    # --- views for tests ---------------------------------------------------------------------------------------

    def labels(self, mailbox: str, message: str) -> list[str]:
        r = self.db.execute("SELECT names FROM labels WHERE mailbox = ? AND message = ?", (mailbox, message)).fetchone()
        return [] if r is None else list(json.loads(r[0]))

    def set_labels(self, mailbox: str, message: str, names: list[str]) -> None:
        self.db.execute(
            "INSERT INTO labels (mailbox, message, names) VALUES (?, ?, ?) "
            "ON CONFLICT(mailbox, message) DO UPDATE SET names = excluded.names",
            (mailbox, message, json.dumps(names)),
        )

    def folders(self, mailbox: str) -> list[tuple[int, str, str, str]]:
        rows = self.db.execute("SELECT id, parent, name, prop FROM folder WHERE mailbox = ? ORDER BY id", (mailbox,)).fetchall()
        return [(int(r[0]), r[1], r[2], r[3]) for r in rows]

    def rename_folder(self, folder_id: int, name: str) -> None:
        """What a clerk does in Outlook: the display name changes, the property stays."""
        self.db.execute("UPDATE folder SET name = ? WHERE id = ?", (name, folder_id))

    def file_digest(self, path: str) -> str | None:
        r = self.db.execute("SELECT digest FROM file WHERE path = ?", (path,)).fetchone()
        return None if r is None else str(r[0])

    def put_message(self, mailbox: str, message: str, folder: str) -> None:
        self.db.execute(
            "INSERT INTO location (mailbox, message, folder) VALUES (?, ?, ?) "
            "ON CONFLICT(mailbox, message) DO UPDATE SET folder = excluded.folder",
            (mailbox, message, folder),
        )

    def put_folder(self, mailbox: str, prop: str, name: str = "MODEL folder", parent: str = "inbox") -> None:
        """A template folder as provisioning leaves it: with its key label as the property."""
        self.db.execute("INSERT INTO folder (mailbox, parent, name, prop) VALUES (?, ?, ?, ?)", (mailbox, parent, name, prop))

    def folder_of(self, mailbox: str, message: str) -> str | None:
        r = self.db.execute("SELECT folder FROM location WHERE mailbox = ? AND message = ?", (mailbox, message)).fetchone()
        return None if r is None else str(r[0])


def _workitem(action: Mapping[str, Any]) -> str:
    return str(action["key"]["business_id"]).split("|")[0].removeprefix("workitem:")


def _count(rows: list[Any], native: str) -> ReadResult:
    if not rows:
        return ReadResult(ReadKind.ABSENT)
    if len(rows) > 1:
        return ReadResult(ReadKind.SEVERAL)
    return ReadResult(ReadKind.PRESENT, native)


class _Fake:
    safe_to_repeat = False
    visibility_seconds = 0.0  # the shared world is visible at once; real adapters measure theirs (EM14 G-F19)
    absence_is_decisive = True  # a read of the world is complete; MailSendTarget cannot say so
    call_timeout_seconds = 0.0  # a fake never blocks

    def __init__(self, world: FakeWorld) -> None:
        self.w = world


class CategoryTarget(_Fake):
    """A category on a message: a state, safe to set twice; only V2's own label changes (EM08-72)."""

    safe_to_repeat = True

    def _code(self, action: Mapping[str, Any]) -> str:
        return str(action["key"]["business_id"]).rsplit("cat:", 1)[1]

    def call(self, action: Mapping[str, Any], _payload: Mapping[str, Any]) -> str:
        mailbox, message, code = action["key"]["target_instance"], _workitem(action), self._code(action)

        def apply() -> str:
            names = self.w.labels(mailbox, message)
            if action["key"]["effect"] == Effect.CATEGORY_SET.value:
                names = names if code in names else [*names, code]
            else:
                names = [n for n in names if n != code]
            self.w.set_labels(mailbox, message, names)
            return f"{mailbox}/{message}/{code}"

        return self.w.mutate(action, apply)

    def read(self, action: Mapping[str, Any], _payload: Mapping[str, Any]) -> ReadResult:
        mailbox, message, code = action["key"]["target_instance"], _workitem(action), self._code(action)
        has = code in self.w.labels(mailbox, message)
        wanted = action["key"]["effect"] == Effect.CATEGORY_SET.value
        return ReadResult(ReadKind.PRESENT, f"{mailbox}/{message}/{code}") if has == wanted else ReadResult(ReadKind.ABSENT)


class MasterCategoryTarget(_Fake):
    """A master category: names are unique and fixed after creation (F38); read by name; not safe twice."""

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        mailbox, name = action["key"]["target_instance"], str(payload["name"])

        def apply() -> str:
            try:
                self.w.db.execute("INSERT INTO master (mailbox, name, color) VALUES (?, ?, ?)", (mailbox, name, payload["color"]))
            except sqlite3.IntegrityError as exc:
                raise CallRejectedError("409: the name exists") from exc
            return f"{mailbox}/master/{name}"

        return self.w.mutate(action, apply)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        mailbox, name = action["key"]["target_instance"], str(payload["name"])
        rows = self.w.db.execute("SELECT name FROM master WHERE mailbox = ? AND name = ?", (mailbox, name)).fetchall()
        return _count(rows, f"{mailbox}/master/{name}")


class FolderTarget(_Fake):
    """A folder, found by the extended property that holds the key label (F39), never by its name."""

    def _find(self, mailbox: str, label: str) -> list[Any]:
        return self.w.db.execute("SELECT id, name FROM folder WHERE mailbox = ? AND prop = ?", (mailbox, label)).fetchall()

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        mailbox = action["key"]["target_instance"]
        if action["key"]["effect"] == Effect.FOLDER_ENSURE.value:

            def ensure() -> str:
                if payload["parent"] != "inbox" and not self._find(mailbox, str(payload["parent"])):
                    raise CallRejectedError("404: the parent folder does not exist")  # Graph needs the parent's ID
                clash = self.w.db.execute(
                    "SELECT id FROM folder WHERE mailbox = ? AND parent = ? AND name = ?",
                    (mailbox, payload["parent"], payload["name"]),
                ).fetchone()
                if clash is not None:
                    raise CallRejectedError("409: a sibling has this display name")
                cur = self.w.db.execute(
                    "INSERT INTO folder (mailbox, parent, name, prop) VALUES (?, ?, ?, ?)",
                    (mailbox, payload["parent"], payload["name"], action["key_label"]),
                )
                return f"{mailbox}/folder/{cur.lastrowid}"

            return self.w.mutate(action, ensure)

        def rename() -> str:
            found = self._find(mailbox, str(payload["folder_label"]))
            if len(found) != 1:
                raise CallRejectedError("404: no single folder with this property")
            self.w.rename_folder(int(found[0][0]), str(payload["name"]))
            return f"{mailbox}/folder/{found[0][0]}"

        return self.w.mutate(action, rename)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        mailbox = action["key"]["target_instance"]
        if action["key"]["effect"] == Effect.FOLDER_ENSURE.value:
            found = self._find(mailbox, action["key_label"])
            return _count(found, f"{mailbox}/folder/{found[0][0]}" if len(found) == 1 else "")
        found = self._find(mailbox, str(payload["folder_label"]))
        if len(found) > 1:
            return ReadResult(ReadKind.SEVERAL)
        if len(found) == 1 and found[0][1] == payload["name"]:
            return ReadResult(ReadKind.PRESENT, f"{mailbox}/folder/{found[0][0]}")
        return ReadResult(ReadKind.ABSENT)


class MoveTarget(_Fake):
    """A move and its reversal (Design 2A.12), each reading the message's folder before it writes (`parentFolderId`).

    The payload names the message's immutable ID in the mailbox and the destination folder by its key label, the
    property a template folder carries. A move goes only from where its proposal saw the message (`source`); a
    reversal goes back (`back_to`) only from where the move put it (`folder_label`). A message already at the end
    is left alone and the call succeeds; one somewhere else is refused without a write, so V2 never overrules a
    person who filed it (EM07 G-M07). A read is present at the end, absent at the start, unreadable elsewhere.

    An absence here is not decisive (EM16 G-F45): after a call that may have applied, a message back at its start may
    be one that a person put back, so a second call could overrule that person. Such a row ends with a person.
    """

    absence_is_decisive = False

    @staticmethod
    def _ends(action: Mapping[str, Any], payload: Mapping[str, Any]) -> tuple[str, str]:
        if action["key"]["effect"] == Effect.FOLDER_MOVE_REVERSE.value:
            return str(payload["folder_label"]), str(payload["back_to"])
        return str(payload["source"]), str(payload["folder_label"])

    def _exists(self, mailbox: str, folder: str) -> bool:
        return (
            folder == "inbox"
            or self.w.db.execute("SELECT 1 FROM folder WHERE mailbox = ? AND prop = ?", (mailbox, folder)).fetchone() is not None
        )

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        mailbox, message = action["key"]["target_instance"], str(payload["message"])
        start, end = self._ends(action, payload)

        def apply() -> str:
            here = self.w.folder_of(mailbox, message)
            if here is None or not self._exists(mailbox, end):
                raise CallRejectedError("404: no such message or folder")
            if here == start:
                self.w.put_message(mailbox, message, end)
            elif here != end:
                raise CallSupersededError("409: the message is no longer where this effect expects it")
            return f"{mailbox}/{message}@{end}"

        return self.w.mutate(action, apply)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        mailbox, message = action["key"]["target_instance"], str(payload["message"])
        start, end = self._ends(action, payload)
        here = self.w.folder_of(mailbox, message)
        if here == end:
            return ReadResult(ReadKind.PRESENT, f"{mailbox}/{message}@{end}")
        return ReadResult(ReadKind.ABSENT) if here == start else ReadResult(ReadKind.UNREADABLE)


class DraftTarget(_Fake):
    """A draft with its token written in the creating call (F19); reconcile searches the whole mailbox."""

    def call(self, action: Mapping[str, Any], _payload: Mapping[str, Any]) -> str:
        mailbox = action["key"]["target_instance"]

        def apply() -> str:
            cur = self.w.db.execute("INSERT INTO draft (mailbox, token, sent) VALUES (?, ?, 0)", (mailbox, action["key_label"]))
            return f"{mailbox}/draft/{cur.lastrowid}"

        return self.w.mutate(action, apply)

    def read(self, action: Mapping[str, Any], _payload: Mapping[str, Any]) -> ReadResult:
        mailbox = action["key"]["target_instance"]
        rows = self.w.db.execute(
            "SELECT id FROM draft WHERE mailbox = ? AND token = ?", (mailbox, action["key_label"])
        ).fetchall()
        return _count(rows, f"{mailbox}/draft/{rows[0][0]}" if len(rows) == 1 else "")


class MailSendTarget(_Fake):
    """Sending a draft returns 202 with no body (F47): a sent copy shows submission, not delivery. A send whose
    outcome is unclear is never repeated, so a read without a sent copy is unreadable, never absent."""

    absence_is_decisive = False

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        mailbox, token = action["key"]["target_instance"], str(payload["draft_label"])

        def apply() -> str:
            r = self.w.db.execute(
                "SELECT id FROM draft WHERE mailbox = ? AND token = ? AND sent = 0", (mailbox, token)
            ).fetchall()
            if len(r) != 1:
                raise CallRejectedError("404: no single unsent draft with this token")
            self.w.db.execute("UPDATE draft SET sent = 1 WHERE id = ?", (r[0][0],))
            return f"{mailbox}/sent/{r[0][0]}"

        return self.w.mutate(action, apply)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        mailbox, token = action["key"]["target_instance"], str(payload["draft_label"])
        rows = self.w.db.execute("SELECT id FROM draft WHERE mailbox = ? AND token = ? AND sent = 1", (mailbox, token)).fetchall()
        if not rows:
            return ReadResult(ReadKind.UNREADABLE)
        return _count(rows, f"{mailbox}/sent/{rows[0][0]}" if len(rows) == 1 else "")


class _ListBase(_Fake):
    def _items(self, payload: Mapping[str, Any], label: str) -> list[Any]:
        return self.w.db.execute(
            "SELECT id, rev FROM item WHERE list = ? AND action_key = ?", (payload["list"], label)
        ).fetchall()


class ListCreateTarget(_ListBase):
    """A List item, created once and found by its `ActionKey` (F18); no Graph duplicate code is documented, so a
    second create is not safe."""

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        def create() -> str:
            cur = self.w.db.execute(
                "INSERT INTO item (list, action_key, rev) VALUES (?, ?, 0)", (payload["list"], action["key_label"])
            )
            return f"{payload['list']}/item/{cur.lastrowid}"

        return self.w.mutate(action, create)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        rows = self._items(payload, action["key_label"])
        return _count(rows, f"{payload['list']}/item/{rows[0][0]}" if len(rows) == 1 else "")


class ListReviseTarget(_ListBase):
    """A numbered revision, written only if the item is unchanged since the last read (`If-Match`): a revision of a
    changed item is refused with 412. Rule 7 does not name it, so a successor never repeats it (EM14 G-F34); the same
    generation may, after a decisive absence (rule 6)."""

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        def revise() -> str:
            found = self._items(payload, str(payload["item_label"]))
            if len(found) != 1:
                raise CallRejectedError("404: no single item")
            if int(found[0][1]) != int(payload["expected_rev"]):
                raise CallRejectedError("412: the item changed since the last read")
            self.w.db.execute("UPDATE item SET rev = rev + 1 WHERE id = ?", (found[0][0],))
            self.w.db.execute(
                "INSERT INTO revision (item_key, label) VALUES (?, ?)", (payload["item_label"], action["key_label"])
            )
            return f"{payload['list']}/item/{found[0][0]}/rev/{int(found[0][1]) + 1}"

        return self.w.mutate(action, revise)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        rows = self.w.db.execute(
            "SELECT label FROM revision WHERE item_key = ? AND label = ?", (payload["item_label"], action["key_label"])
        ).fetchall()
        return _count(rows, f"{payload['list']}/revision/{action['key_label']}")


class ScorecardFileTarget(_Fake):
    """The scorecard file at its own week's path: safe to write again; reconcile compares the digest. The "latest"
    pointer, when the payload names one, moves forward only: a week caught up late never replaces a newer one
    (Design 6.4; C6 v1). The pointer's row holds `<week>#<digest>`."""

    safe_to_repeat = True

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        path, digest = str(payload["path"]), str(payload["digest"])
        upsert = "INSERT INTO file (path, digest) VALUES (?, ?) ON CONFLICT(path) DO UPDATE SET digest = excluded.digest"

        def apply() -> str:
            self.w.db.execute(upsert, (path, digest))
            pointer = payload.get("latest")
            if pointer is not None:
                week, current = str(payload["week"]), self.w.file_digest(str(pointer))
                if current is None or current.split("#")[0] < week:
                    self.w.db.execute(upsert, (str(pointer), f"{week}#{digest}"))
            return f"{path}#{digest}"

        return self.w.mutate(action, apply)

    def read(self, _action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        path, digest = str(payload["path"]), str(payload["digest"])
        found = self.w.file_digest(path)
        return ReadResult(ReadKind.PRESENT, f"{path}#{digest}") if found == digest else ReadResult(ReadKind.ABSENT)


class EdocsTarget(_Fake):
    """SIMULATION of an eDocs attach (ENT2): list the job's documents and match hash and token."""

    simulation = "SIMULATION"

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        job, doc = str(action["key"]["business_id"]).split("|")[0].removeprefix("job:"), str(payload["hash"])

        def apply() -> str:
            cur = self.w.db.execute(
                "INSERT INTO document (job, hash, token, record_type) VALUES (?, ?, ?, ?)",
                (job, doc, action["key_label"], str(payload.get("record_type", "unknown"))),
            )
            return f"{job}/doc/{cur.lastrowid}"

        return self.w.mutate(action, apply)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        job = str(action["key"]["business_id"]).split("|")[0].removeprefix("job:")
        rows = self.w.db.execute(
            "SELECT id FROM document WHERE job = ? AND hash = ? AND token = ?", (job, payload["hash"], action["key_label"])
        ).fetchall()
        return _count(rows, f"{job}/doc/{rows[0][0]}" if len(rows) == 1 else "")


def targets(world: FakeWorld) -> dict[Effect, EffectTarget]:
    """Every dispatchable effect with its fake. Teams posts have none: they stay in shadow (F17)."""
    category, folder, draft, move = CategoryTarget(world), FolderTarget(world), DraftTarget(world), MoveTarget(world)
    return {
        Effect.CATEGORY_SET: category,
        Effect.CATEGORY_REMOVE: category,
        Effect.CATEGORY_ENSURE: MasterCategoryTarget(world),
        Effect.FOLDER_ENSURE: folder,
        Effect.FOLDER_RENAME: folder,
        Effect.FOLDER_MOVE: move,
        Effect.FOLDER_MOVE_REVERSE: move,
        Effect.DRAFT_CREATE: draft,
        Effect.LIST_CREATE: ListCreateTarget(world),
        Effect.LIST_REVISE: ListReviseTarget(world),
        Effect.SCORECARD_PUBLISH: ScorecardFileTarget(world),
        Effect.SCORECARD_MAIL_DRAFT: draft,
        Effect.SCORECARD_MAIL_SEND: MailSendTarget(world),
        Effect.EDOCS_ATTACH: EdocsTarget(world),
    }


class FakeLayout:
    """The layout port on the fake world: folders by property, master categories by name."""

    def __init__(self, world: FakeWorld) -> None:
        self.w = world

    def folders(self, mailbox: str) -> list[ObservedFolder]:
        return [ObservedFolder(prop, name, parent) for _id, parent, name, prop in self.w.folders(mailbox)]

    def categories(self, mailbox: str) -> list[ObservedCategory]:
        rows = self.w.db.execute("SELECT name, color FROM master WHERE mailbox = ? ORDER BY name", (mailbox,)).fetchall()
        return [ObservedCategory(r[0], r[1]) for r in rows]

    def add_folder(self, mailbox: str, parent: str, name: str) -> None:
        """A folder a person made, without V2's property."""
        self.w.db.execute("INSERT INTO folder (mailbox, parent, name, prop) VALUES (?, ?, ?, NULL)", (mailbox, parent, name))
