"""The backends of the store's conformance suite (C5 v3, O16): SQLite in every run, and SQL Server when the CI job
`sql-server` names a database in EMH_SQLSERVER_CONNECTION (a container with docs/sql/azure-sql.v1.sql applied, and a
login in the role `emh_runtime`). The suite shares that database across tests, so every test writes keys of its own
(`store_support`) and asserts only on them."""

import os
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.store import SqlStore

SQLSERVER = os.environ.get("EMH_SQLSERVER_CONNECTION")
BACKENDS = ["sqlite", *(["sqlserver"] if SQLSERVER else [])]


def _open(backend: str, path: Path) -> SqlStore:
    if backend == "sqlite":
        return SqliteStore(path)
    import mssql_python  # only in the CI job sql-server

    from emh.adapters.sql.azure import AzureSqlStore

    return AzureSqlStore(mssql_python.connect(SQLSERVER or "", autocommit=True))


@pytest.fixture(params=BACKENDS)
def store(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[SqlStore]:
    s = _open(request.param, tmp_path / "emh.sqlite")
    yield s
    s.close()


@pytest.fixture(params=BACKENDS)
def sessions(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Callable[[], SqlStore]]:
    """Opens sessions on one database, as two processes have them (EM19 G-F78). A session is opened, used and closed in
    one thread: SQLite's connections belong to theirs. The ones the test's own thread opened are closed here."""
    opened: list[tuple[SqlStore, int]] = []

    def open_session() -> SqlStore:
        s = _open(request.param, tmp_path / "emh.sqlite")
        opened.append((s, threading.get_ident()))
        return s

    yield open_session
    for s, thread in opened:
        if thread == threading.get_ident():
            s.close()
