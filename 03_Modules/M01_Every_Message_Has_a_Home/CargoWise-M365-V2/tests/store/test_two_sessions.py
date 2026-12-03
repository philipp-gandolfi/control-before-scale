"""Two sessions on one database (EM19 G-F78, uncertain point 3): what one process writes inside its transaction no other
session sees before the commit, and two sessions that upsert the same new key both commit, with one row. On SQLite
`BEGIN IMMEDIATE` serializes them; on SQL Server, in the CI job `sql-server` with read-committed snapshot on as Azure
SQL Database has it, the `UPDLOCK, HOLDLOCK` of the deciding read makes the second wait for the first one's commit.
Without the hint the second insert would break the primary key."""

import sqlite3
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from store_support import code

from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.store import SqlStore, journal_key
from emh.inbound.ports import Item


def test_a_transaction_is_invisible_to_another_session_until_it_commits(sessions: Callable[[], SqlStore]) -> None:
    one, two = sessions(), sessions()
    box = code()
    item = Item(f"AAMk-{box}", "ck-1", "2026-12-07T15:00:00Z")
    with one.transaction():
        assert one.begin(box, item)
        assert two.run("journal.finished", journal_key(box, item)).rows == []  # explicit BEGIN on an autocommit link
    assert [tuple(r) for r in two.run("journal.finished", journal_key(box, item)).rows] in ([(0,)], [(False,)])


def test_two_sessions_upsert_one_new_key_and_both_commit(sessions: Callable[[], SqlStore]) -> None:
    """Both sessions are open before the first transaction begins: opening a SQLite session runs the schema script, and
    one that raced the first transaction waited on its lock and once ran past the joins below (C6 v1, a timing flake;
    C6 v2 orders it)."""
    box = code()
    opened = (threading.Event(), threading.Event())
    start, holding, release = threading.Event(), threading.Event(), threading.Event()
    errors: list[BaseException] = []
    found: list[str | None] = []

    def first() -> None:
        one = sessions()
        opened[0].set()
        try:
            start.wait(20)
            with one.transaction():
                one.set_cursor(box, "inbox", "MODEL-A")  # the UPDATE changes no row, the INSERT writes it
                holding.set()
                release.wait(20)
        except BaseException as exc:  # reported below, in the test's own thread
            errors.append(exc)
            holding.set()
        finally:
            one.close()

    def second() -> None:
        two = sessions()
        opened[1].set()
        try:
            holding.wait(20)
            two.set_cursor(box, "inbox", "MODEL-B")  # waits for the first commit, then updates its row
            found.append(two.get_cursor(box, "inbox"))
        except BaseException as exc:
            errors.append(exc)
        finally:
            two.close()

    sessions()  # the schema and the journal mode exist before two threads open sessions at once (C7 v1, a timing flake)
    threads = [threading.Thread(target=first), threading.Thread(target=second)]
    for t in threads:
        t.start()
    assert all(e.wait(20) for e in opened)  # both sessions open, the schema script done, before any lock is taken
    start.set()
    holding.wait(20)
    time.sleep(0.5)  # the second session is now waiting on the first one's lock
    release.set()
    for t in threads:
        t.join(40)
    assert errors == [] and found == ["MODEL-B"]


def test_a_sqlite_session_that_cannot_open_leaves_no_connection(tmp_path: Path) -> None:
    """C7 v1: a file that is no database fails at the first pragma; the connection is closed, not left to the collector."""
    bad = tmp_path / "not-a-database.sqlite"
    bad.write_bytes(b"MODEL " * 200)
    with pytest.raises(sqlite3.DatabaseError):
        SqliteStore(bad)
