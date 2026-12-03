"""Capture in two steps (C5 v4): `prepare` reads from Graph before the item's transaction, the step it returns runs
inside it (EM19 G-F73). A failure of the source or of the database leaves the cursor and is never an item's crash
(EM20-14 to EM20-16); a message gone before its MIME is read is finished and counted, any other 404 is an alarm
(EM19 G-F75); an item the pipeline fails on twice is dead-lettered and its page goes on (EM20-17)."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

import pytest

from emh.adapters.memory import MemoryCursors, MemoryJournal
from emh.inbound.capture import Capture, RunResult, RunStatus, Step, crash_key
from emh.inbound.ports import DeniedError, GoneError, Item, Page, SyncStateNotFoundError, ThrottledError, TransientError
from emh.ports.store import StoreUnavailableError

BOX = "OCEAN-IMPORT-HOU01"
USER = "0a1b2c3d-0000-4000-8000-000000000002"
ONE = Item("AAMk-1", "ck-1", "2026-11-30T15:00:00Z")
TWO = Item("AAMk-2", "ck-1", "2026-11-30T15:01:00Z")
DOWN = StoreUnavailableError("MODEL: OperationalError")


@dataclass
class Source:
    page: Page | Exception = field(default_factory=lambda: Page((ONE, TWO), None, "MODEL-DELTA"))

    def delta_page(self, _mailbox: str, _folder: str, _link: str | None) -> Page:
        if isinstance(self.page, Exception):
            raise self.page
        return self.page

    def mime(self, _mailbox: str, _immutable_id: str, _max_bytes: int) -> bytes | None:
        return b"MIME"


class Journal(MemoryJournal):
    def __init__(self, down: set[str] | None = None) -> None:
        super().__init__()
        self.down = down or set()

    def done(self, mailbox: str, item: Item) -> bool:
        if "done" in self.down:
            raise DOWN
        return super().done(mailbox, item)

    def begin(self, mailbox: str, item: Item) -> bool:
        if "begin" in self.down:
            raise DOWN
        return super().begin(mailbox, item)


class Cursors(MemoryCursors):
    def __init__(self, down: set[str] | None = None) -> None:
        super().__init__()
        self.down = down or set()

    def get(self, mailbox: str, folder: str) -> str | None:
        if "get" in self.down:
            raise DOWN
        return super().get(mailbox, folder)

    def set(self, mailbox: str, folder: str, link: str | None) -> None:
        if "set" in self.down:
            raise DOWN
        super().set(mailbox, folder, link)

    def crash(self, mailbox: str, folder: str, key: str | None) -> None:
        if "crash" in self.down:
            raise DOWN
        super().crash(mailbox, folder, key)


def capture(
    prepare: Callable[[str, Item], Step],
    *,
    source: Source | None = None,
    journal: Journal | None = None,
    cursors: Cursors | None = None,
    atomic: Callable[[], object] | None = None,
) -> Capture:
    return Capture(
        source or Source(),
        journal or Journal(),
        cursors or Cursors(),
        {BOX: USER},
        prepare=prepare,
        **({"atomic": atomic} if atomic else {}),  # type: ignore[arg-type]
    )


def test_prepare_reads_outside_the_transaction_and_its_step_runs_inside() -> None:
    log: list[str] = []

    @contextmanager
    def atomic() -> Iterator[None]:
        log.append("begin")
        yield
        log.append("commit")

    def prepare(_code: str, item: Item) -> Step:
        log.append(f"read:{item.immutable_id}")
        return lambda: log.append(f"step:{item.immutable_id}")

    result = capture(prepare, atomic=atomic).run_page(BOX, "inbox")
    assert (result.status, result.handled) == (RunStatus.COMPLETE, 2)
    assert log == ["read:AAMk-1", "begin", "step:AAMk-1", "commit", "read:AAMk-2", "begin", "step:AAMk-2", "commit"]


def test_a_finished_item_costs_no_graph_read_when_its_page_is_read_again() -> None:
    reads: list[str] = []
    journal = Journal()
    journal.begin(BOX, ONE)
    journal.finish(BOX, ONE)

    def prepare(_code: str, item: Item) -> Step:
        reads.append(item.immutable_id)
        return lambda: None

    result = capture(prepare, journal=journal).run_page(BOX, "inbox")
    assert (result.handled, result.skipped, reads) == (1, 1, ["AAMk-2"])


def test_an_item_another_session_finished_in_between_is_skipped() -> None:
    journal = Journal()

    def prepare(_code: str, item: Item) -> Step:
        journal.begin(BOX, item)
        journal.finish(BOX, item)  # another process finished it after `done` and before `begin`
        return lambda: pytest.fail("a finished item is not handled again")

    result = capture(prepare, journal=journal).run_page(BOX, "inbox")
    assert (result.status, result.handled, result.skipped) == (RunStatus.COMPLETE, 0, 2)


@pytest.mark.parametrize(
    ("failure", "status", "reason"),
    [
        (ThrottledError(30.0), RunStatus.RETRY_AFTER, "throttled"),
        (TransientError("503"), RunStatus.STAYED, "transient"),
        (DeniedError("403"), RunStatus.ALARM, "denied"),
        (GoneError("ResourceNotFound"), RunStatus.ALARM, "unknown_source_error"),
        (DOWN, RunStatus.STAYED, "store_unavailable"),
    ],
)
def test_a_failure_of_the_source_or_the_database_keeps_the_cursor_and_is_no_crash(
    failure: Exception, status: RunStatus, reason: str
) -> None:
    cursors = Cursors()

    def prepare(_code: str, item: Item) -> Step:
        if item is TWO:
            raise failure
        return lambda: None

    result = capture(prepare, cursors=cursors).run_page(BOX, "inbox")
    assert (result.status, result.reason, result.handled) == (status, reason, 1)
    assert cursors.get(BOX, "inbox") is None and cursors.crash_counts == {}
    if isinstance(failure, ThrottledError):
        assert result.retry_after == 30.0


def test_a_step_that_finds_the_database_gone_is_no_crash_either() -> None:
    cursors = Cursors()
    result = capture(lambda _c, _i: lambda: (_ for _ in ()).throw(DOWN), cursors=cursors).run_page(BOX, "inbox")
    assert (result.status, result.reason) == (RunStatus.STAYED, "store_unavailable") and cursors.crash_counts == {}


def test_a_message_gone_before_its_mime_is_read_is_finished_and_counted() -> None:
    journal = Journal()

    def prepare(_code: str, item: Item) -> Step:
        if item is ONE:
            raise GoneError("ErrorItemNotFound")
        return lambda: None

    result = capture(prepare, journal=journal).run_page(BOX, "inbox")
    assert (result.status, result.handled, result.gone) == (RunStatus.COMPLETE, 1, 1)
    assert journal.done(BOX, ONE) and journal.done(BOX, TWO)


@pytest.mark.parametrize("where", ["done", "get", "set"])
def test_the_database_gone_at_any_point_of_a_page_keeps_the_cursor(where: str) -> None:
    journal, cursors = Journal({where} & {"done"}), Cursors({where} & {"get", "set"})
    result = capture(lambda _c, _i: lambda: None, journal=journal, cursors=cursors).run_page(BOX, "inbox")
    assert (result.status, result.reason) == (RunStatus.STAYED, "store_unavailable")
    assert cursors.links == {}


def test_a_resync_without_its_database_keeps_the_cursor() -> None:
    cursors = Cursors({"set"})
    cap = capture(lambda _c, _i: lambda: None, source=Source(SyncStateNotFoundError("410")), cursors=cursors)
    assert cap.run_page(BOX, "inbox") == RunResult(RunStatus.STAYED, reason="store_unavailable")


def test_a_gone_item_or_a_crash_without_its_database_keeps_the_cursor() -> None:
    def gone(_code: str, _item: Item) -> Step:
        raise GoneError("ErrorItemNotFound")

    assert capture(gone, journal=Journal({"begin"})).run_page(BOX, "inbox").reason == "store_unavailable"

    def crash(_code: str, _item: Item) -> Step:
        raise RuntimeError("MODEL")

    cursors = Cursors({"crash"})
    assert capture(crash, cursors=cursors).run_page(BOX, "inbox").reason == "store_unavailable"
    cursors.down = set()
    cursors.crash_counts[(BOX, "inbox", crash_key(ONE))] = 1
    dead = capture(crash, journal=Journal({"begin"}), cursors=cursors).run_page(BOX, "inbox")
    assert dead.reason == "store_unavailable"  # the second crash, with no database to write its dead letter in


def test_capture_takes_the_pipeline_one_way() -> None:
    with pytest.raises(TypeError, match="one of them"):
        Capture(Source(), Journal(), Cursors(), {BOX: USER})
    with pytest.raises(TypeError, match="one of them"):
        Capture(Source(), Journal(), Cursors(), {BOX: USER}, lambda _c, _i: None, prepare=lambda _c, _i: lambda: None)


def test_a_second_crash_of_an_item_another_session_finished_writes_no_dead_letter() -> None:
    journal, cursors = Journal(), Cursors()
    cursors.crash_counts[(BOX, "inbox", crash_key(ONE))] = 1

    def crash(_code: str, item: Item) -> Step:
        if item is ONE:
            journal.begin(BOX, ONE)
            journal.finish(BOX, ONE)  # finished by another session after this one read it
            raise RuntimeError("MODEL")
        return lambda: None

    result = capture(crash, journal=journal, cursors=cursors).run_page(BOX, "inbox")
    assert (result.status, result.dead, result.skipped, journal.dead_letters) == (RunStatus.COMPLETE, 0, 1, [])


def test_the_crashes_belong_to_the_message_not_to_its_change_key() -> None:
    """C5 v5 (EM21 G-F80): a new change key is another attempt at the same message; another message counts apart."""
    edited = Item(ONE.immutable_id, "ck-2", ONE.received_at)
    assert crash_key(edited) == crash_key(ONE) == f"item:{ONE.immutable_id}"
    assert crash_key(Item("AAMk-2", ONE.change_key, ONE.received_at)) != crash_key(ONE)


def test_a_version_that_fails_after_its_message_was_dead_lettered_is_dead_lettered_at_once() -> None:
    """C5 v5: the message already failed twice, so a later version that fails is dead-lettered on its first failure,
    as that version; one that succeeds is handled as usual."""
    journal, cursors = Journal(), Cursors()
    cursors.crash_counts[(BOX, "inbox", crash_key(ONE))] = 2  # the earlier version was dead-lettered
    later = Item(ONE.immutable_id, "ck-3", ONE.received_at)

    def prepare(_code: str, item: Item) -> Step:
        if item.change_key == "ck-3":
            raise RuntimeError("MODEL poison item")
        return lambda: None

    cap = capture(prepare, journal=journal, cursors=cursors, source=Source(Page((later,), None, "MODEL-DELTA-2")))
    result = cap.run_page(BOX, "inbox")
    assert (result.status, result.dead) == (RunStatus.COMPLETE, 1)
    assert journal.dead_letters == [(BOX, "inbox", ONE.immutable_id, ONE.received_at, "item_crashed_twice")]
