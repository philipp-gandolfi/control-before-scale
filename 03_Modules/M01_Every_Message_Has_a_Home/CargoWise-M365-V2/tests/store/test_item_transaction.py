"""One item, one transaction (C5 v3): capture commits an item's journal entry, the pipeline's state and its proposals
together, or nothing. A crash in the middle of an item leaves nothing half done, and the retry meets the message as new,
never as another delivery of itself."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from mails import raw
from receiving import BOX, NOW, receiver

from emh.adapters.memory import MemoryCursors, MemoryJournal
from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.state import WorkItemTable, receiving_state
from emh.adapters.sql.store import Result, SqlCursors, SqlJournal
from emh.inbound.capture import Capture, RunStatus, crash_key
from emh.inbound.pipeline import Outcome
from emh.inbound.ports import Item, Page
from emh.ports.store import StoreUnavailableError

USER = "0a1b2c3d-0000-4000-8000-000000000001"
ITEMS = (Item("AAMk-1", "ck-1", "2026-11-30T15:00:00Z"), Item("AAMk-gone", "ck-2", "2026-11-30T15:01:00Z", removed=True))
MESSAGE = raw(text="Where is S900000010? Thanks", message_id="<t-1@kelmora.example.net>")


class OnePage:
    def delta_page(self, _mailbox: str, _folder: str, _link: str | None) -> Page:
        return Page(ITEMS, None, "MODEL-DELTA")

    def mime(self, _mailbox: str, _immutable_id: str, _max_bytes: int) -> bytes | None:
        return MESSAGE


def test_every_item_runs_in_its_own_transaction_and_a_crash_leaves_it() -> None:
    log: list[str] = []

    @contextmanager
    def atomic() -> Iterator[None]:
        log.append("begin")
        try:
            yield
        except BaseException as exc:
            log.append(f"rollback:{type(exc).__name__}")
            raise
        log.append("commit")

    def handle(_m: str, item: Item) -> None:
        log.append(f"handle:{item.immutable_id}")
        raise RuntimeError("the pipeline crashed")

    cursors = MemoryCursors()
    cap = Capture(OnePage(), MemoryJournal(), cursors, {BOX: USER}, handle, atomic=atomic)
    assert cap.run_page(BOX, "inbox").status is RunStatus.STAYED
    assert log == ["begin", "handle:AAMk-1", "rollback:RuntimeError"] and cursors.crashes(BOX, "inbox", crash_key(ITEMS[0])) == 1


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


def test_a_crashed_item_leaves_nothing_and_its_retry_is_new(store: SqliteStore) -> None:
    outcomes: list[Outcome] = []
    crash = {"on": True}

    def handle(code: str, item: Item) -> None:
        r = receiver(state=receiving_state(store), mail=lambda _b, _i: MESSAGE)
        outcomes.append(r.receive(MESSAGE, code, item.immutable_id, NOW))  # identity, work item and thread are written
        if crash["on"]:
            raise RuntimeError("the host stopped after the pipeline, before the journal entry was finished")

    cap = Capture(OnePage(), SqlJournal(store), SqlCursors(store), {BOX: USER}, handle, atomic=store.transaction)
    assert cap.run_page(BOX, "inbox").status is RunStatus.STAYED
    assert len(WorkItemTable(store)) == 0 and len(receiving_state(store).registry.by_value) == 0
    assert len(receiving_state(store).threads.entries) == 0 and store.crashes(BOX, "inbox", crash_key(ITEMS[0])) == 1
    crash["on"] = False
    result = cap.run_page(BOX, "inbox")
    assert result.status is RunStatus.COMPLETE and (result.handled, result.skipped) == (1, 1)
    assert [o.new_item for o in outcomes] == [True, True]  # the retry is the message itself, never its own copy
    assert outcomes[0].workitem.to_obj() == outcomes[1].workitem.to_obj() and len(WorkItemTable(store)) == 1
    assert not store.begin(BOX, ITEMS[0]) and store.get_cursor(BOX, "inbox") == "MODEL-DELTA"


class FailingCommit(SqliteStore):
    """The first COMMIT fails, as a lost connection or a lost reply makes it fail."""

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.fail = True
        self.ran: list[str] = []

    def run(self, name: str, args: object = ()) -> Result:
        self.ran.append(name)
        if name == "commit" and self.fail:
            self.fail = False
            raise StoreUnavailableError("commit: OperationalError")
        return super().run(name, args)  # type: ignore[arg-type]


def test_a_commit_that_fails_rolls_back_and_the_item_is_read_again_never_counted_as_a_crash(tmp_path: Path) -> None:
    """EM19 G-F77 and EM20-15: the open transaction is rolled back, the cursor stays, nothing counts as the item's
    crash, and the next run handles the item once."""
    store = FailingCommit(tmp_path / "emh.sqlite")
    handled: list[str] = []
    cap = Capture(
        OnePage(), SqlJournal(store), SqlCursors(store), {BOX: USER}, lambda _c, i: handled.append(i.immutable_id),
        atomic=store.transaction,
    )  # fmt: skip
    first = cap.run_page(BOX, "inbox")
    assert (first.status, first.reason) == (RunStatus.STAYED, "store_unavailable") and store.ran[-1] == "rollback"
    assert not store.done(BOX, ITEMS[0]) and store.crashes(BOX, "inbox", crash_key(ITEMS[0])) == 0
    assert store.get_cursor(BOX, "inbox") is None
    second = cap.run_page(BOX, "inbox")
    assert (second.status, second.handled, handled) == (RunStatus.COMPLETE, 1, ["AAMk-1", "AAMk-1"])
    assert store.done(BOX, ITEMS[0]) and store.get_cursor(BOX, "inbox") == "MODEL-DELTA"
    store.close()


class EditedPage:
    """The same message, flagged in Outlook between two attempts: its change key moves on."""

    def __init__(self) -> None:
        self.change_key = "ck-1"

    def delta_page(self, _mailbox: str, _folder: str, _link: str | None) -> Page:
        return Page((Item("AAMk-1", self.change_key, "2026-11-30T15:00:00Z"),), None, "MODEL-DELTA")

    def mime(self, _mailbox: str, _immutable_id: str, _max_bytes: int) -> bytes | None:
        return MESSAGE


def test_a_poison_item_edited_between_attempts_is_dead_lettered_once_and_leaves_no_entry(store: SqliteStore) -> None:
    """C5 v5 (EM21 G-F80), on the SQL store: the failures count per message across change keys, the dead letter names
    the version read the second time, and the first attempt left nothing in the journal."""
    source = EditedPage()

    def handle(_code: str, _item: Item) -> None:
        raise RuntimeError("MODEL poison item")

    cap = Capture(source, SqlJournal(store), SqlCursors(store), {BOX: USER}, handle, atomic=store.transaction)
    assert cap.run_page(BOX, "inbox").reason == "item_crashed"
    source.change_key = "ck-2"
    result = cap.run_page(BOX, "inbox")
    assert (result.status, result.dead) == (RunStatus.COMPLETE, 1)
    first, second = Item("AAMk-1", "ck-1", "2026-11-30T15:00:00Z"), Item("AAMk-1", "ck-2", "2026-11-30T15:00:00Z")
    assert store.dead_letters() == [(BOX, "inbox", "AAMk-1", "2026-11-30T15:00:00Z", "item_crashed_twice")]
    assert store.crashes(BOX, "inbox", crash_key(first)) == 2 and store.get_cursor(BOX, "inbox") == "MODEL-DELTA"
    assert store.done(BOX, second) and not store.done(BOX, first)
    assert store.begin(BOX, first)  # no row of the first attempt was left behind: this one is the first
