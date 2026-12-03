"""The SQL store on SQLite: the tests, the two-process proofs and the offline demo (Design 3.4, 5.2).

The logic is `emh.adapters.sql.store`; this module opens the file in WAL mode, creates the schema of `schema.sql` and
runs the statements of `emh.adapters.sql.statements` with SQLite's own transaction, row limit and clock. Azure SQL runs
the same logic (`emh.adapters.sql.azure`, C5 v3, O16).
"""

import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from emh.adapters.sql import statements
from emh.adapters.sql.store import (
    Result,
    SqlCursors,
    SqlDeltaRuns,
    SqlEpisodes,
    SqlFilingJournal,
    SqlJournal,
    SqlStore,
    hash_key,
    utc_text,
)

SCHEMA = (Path(__file__).with_name("schema.sql")).read_text(encoding="utf-8")
STATEMENTS = statements.table(statements.SQLITE, lock="")

__all__ = [
    "SCHEMA",
    "STATEMENTS",
    "SqliteCursors",
    "SqliteDeltaRuns",
    "SqliteEpisodes",
    "SqliteFilingJournal",
    "SqliteJournal",
    "SqliteStore",
    "hash_key",
    "utc_text",
]
UNAVAILABLE = (sqlite3.Error,)  # beyond a broken constraint or a refused value: a locked file, a closed connection


class SqliteStore(SqlStore):
    """The store on one SQLite file. `BEGIN IMMEDIATE` makes every transaction the only writer."""

    def __init__(self, path: str | Path, *, busy_seconds: float = 30.0) -> None:
        super().__init__(STATEMENTS, (sqlite3.IntegrityError,), UNAVAILABLE, (sqlite3.DataError,))
        self._db = sqlite3.connect(str(path), timeout=busy_seconds, isolation_level=None)
        try:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA foreign_keys=ON")
            self._db.executescript(SCHEMA)
        except BaseException:  # a session that cannot open leaves no connection behind (C7 v1)
            self._db.close()
            raise

    def close(self) -> None:
        self._db.close()

    def _execute(self, sql: str, args: Sequence[Any]) -> Result:
        cur = self._db.execute(sql, args)
        rows = cur.fetchall() if cur.description is not None else []
        return Result([tuple(r) for r in rows], cur.rowcount)


# The ports under their C3 names; they take any `SqlStore`.
SqliteJournal = SqlJournal
SqliteCursors = SqlCursors
SqliteFilingJournal = SqlFilingJournal
SqliteEpisodes = SqlEpisodes
SqliteDeltaRuns = SqlDeltaRuns
