"""C5: completed delta rounds, the database's clock (O21), and the lag a page reports."""

import datetime as dt
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from emh.adapters.memory import MemoryCursors, MemoryDeltaRuns, MemoryJournal
from emh.adapters.sql.sqlite import SqliteDeltaRuns, SqliteStore
from emh.inbound.capture import Capture, RunStatus
from emh.inbound.ports import Item, Page

AT = dt.datetime(2026, 11, 29, 14, 0, tzinfo=dt.UTC)
MAILBOX = "OCEAN-IMPORT-HOU01"


@pytest.fixture
def sqlite_runs(tmp_path: Path) -> Iterator[tuple[SqliteDeltaRuns, SqliteStore]]:
    store = SqliteStore(tmp_path / "emh.db")
    yield SqliteDeltaRuns(store), store
    store.close()


def test_rounds_never_go_back_and_the_oldest_folder_counts(sqlite_runs: tuple[SqliteDeltaRuns, SqliteStore]) -> None:
    runs_sql, _ = sqlite_runs
    for runs in (MemoryDeltaRuns(), runs_sql):
        assert runs.last(MAILBOX, ("inbox",)) is None
        runs.completed(MAILBOX, "inbox", AT)
        runs.completed(MAILBOX, "inbox", AT - dt.timedelta(hours=1))
        assert runs.last(MAILBOX, ("inbox",)) == AT
        assert runs.last(MAILBOX, ("inbox", "sentitems")) is None
        runs.completed(MAILBOX, "sentitems", AT - dt.timedelta(minutes=5))
        assert runs.last(MAILBOX, ("inbox", "sentitems")) == AT - dt.timedelta(minutes=5)
        assert runs.last(MAILBOX, ()) is None


def test_the_schema_refuses_a_mailbox_that_is_not_a_code(sqlite_runs: tuple[SqliteDeltaRuns, SqliteStore]) -> None:
    runs, _ = sqlite_runs
    with pytest.raises(sqlite3.IntegrityError):
        runs.completed("clerk@example.com", "inbox", AT)
    with pytest.raises(sqlite3.IntegrityError):
        runs.completed(MAILBOX, "Inbox/Sub folder", AT)


def test_the_database_clock_is_utc(sqlite_runs: tuple[SqliteDeltaRuns, SqliteStore]) -> None:
    _, store = sqlite_runs
    now = store.database_time()
    assert now.utcoffset() == dt.timedelta(0)


def test_a_page_reports_its_oldest_handled_item() -> None:
    class Reader:
        def delta_page(self, _mailbox: str, _folder: str, _link: str | None) -> Page:
            return Page(
                (
                    Item("a", "1", "2026-11-29T13:50:00Z"),
                    Item("b", "1", "2026-11-29T13:40:00Z"),
                    Item("c", "1", "2026-11-29T13:30:00Z", removed=True),
                    Item("d", "1", ""),
                ),
                None,
                "delta",
            )

        def mime(self, _mailbox: str, _immutable_id: str, _max_bytes: int) -> bytes | None:
            return b""

    capture = Capture(Reader(), MemoryJournal(), MemoryCursors(), {MAILBOX: "x"}, lambda _c, _i: None)
    result = capture.run_page(MAILBOX, "inbox")
    assert (result.status, result.handled, result.skipped, result.oldest) == (RunStatus.COMPLETE, 3, 1, "2026-11-29T13:40:00Z")
