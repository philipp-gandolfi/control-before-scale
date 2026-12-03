"""The Azure SQL adapter (C5 v3, O16) without a database: its connection string, its session, its time form, the row
limit of T-SQL and how it reads a batch whose row comes last. The behavior on SQL Server is the conformance suite's,
in the CI job `sql-server`."""

import datetime as dt
from typing import Any

import mssql_python
import pytest
from effects_support import T0

from emh.adapters.sql import azure
from emh.adapters.sql.azure import AzureSqlStore, connection_string
from emh.adapters.sql.store import as_text, as_time
from emh.inbound.ports import Item
from emh.ports.journal import EntryKind, JournalEntry
from emh.ports.store import StoreError, StoreUnavailableError

CLIENT = "0a1b2c3d-4e5f-4061-8a7b-9c0d1e2f3a4b"


class BrokenError(Exception):
    """Stands in for the driver's IntegrityError."""


class FakeCursor:
    def __init__(self, conn: "FakeConnection") -> None:
        self.conn = conn
        self.sets: list[list[tuple[Any, ...]] | None] = []
        self.rowcount = -1

    @property
    def description(self) -> list[tuple[str]] | None:
        return [("column",)] if self.sets and self.sets[0] is not None else None

    def execute(self, sql: str, args: tuple[Any, ...]) -> None:
        self.conn.log.append((sql, args))
        failure = self.conn.failures.pop(0) if self.conn.failures else None
        if failure is not None:
            raise failure
        self.sets, self.rowcount = self.conn.answers.pop(0) if self.conn.answers else ([None], 0)

    def nextset(self) -> bool:
        self.sets.pop(0)
        return bool(self.sets)

    def fetchall(self) -> list[tuple[Any, ...]]:
        rows = self.sets[0]
        assert rows is not None
        return rows

    def close(self) -> None:
        self.conn.closed += 1


class FakeConnection:
    def __init__(self) -> None:
        self.log: list[tuple[str, tuple[Any, ...]]] = []
        self.answers: list[tuple[list[list[tuple[Any, ...]] | None], int]] = []
        self.failures: list[Exception | None] = []  # per execute, in order; None lets one pass
        self.closed = 0
        self.shut = False

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)

    def close(self) -> None:
        self.shut = True


def test_the_connection_string_names_the_identity_and_checks_the_certificate() -> None:
    text = connection_string("emh-pilot-sql.database.windows.net", "emh", CLIENT)
    assert text.startswith("Server=tcp:emh-pilot-sql.database.windows.net,1433;Database=emh;")
    assert f"Authentication=ActiveDirectoryMsi;UID={CLIENT};" in text
    assert "Encrypt=yes;TrustServerCertificate=no;" in text and "PWD" not in text


@pytest.mark.parametrize(
    ("server", "database", "client"),
    [
        ("emh.database.windows.net;Authentication=SqlPassword", "emh", CLIENT),
        ("collector.example.com", "emh", CLIENT),
        ("emh-pilot-sql.database.windows.net", "emh;Encrypt=no", CLIENT),
        ("emh-pilot-sql.database.windows.net", "emh", "not-a-guid"),
    ],
)
def test_no_part_can_add_a_keyword(server: str, database: str, client: str) -> None:
    with pytest.raises(ValueError, match=r"^the (server|database|identity) is "):
        connection_string(server, database, client)


def test_an_operator_signs_in_as_a_person_and_names_no_client_id() -> None:
    text = connection_string("emh-pilot-sql.database.windows.net", "emh", None, authentication="ActiveDirectoryInteractive")
    assert "Authentication=ActiveDirectoryInteractive;Encrypt=yes;" in text and "UID" not in text
    assert "Authentication=ActiveDirectoryDefault;" in connection_string(
        "emh-pilot-sql.database.windows.net", "emh", None, authentication="ActiveDirectoryDefault"
    )
    for client, method in ((None, "ActiveDirectoryMsi"), (CLIENT, "ActiveDirectoryInteractive"), (None, "SqlPassword")):
        with pytest.raises(ValueError, match=r"identity|operator"):
            connection_string("emh-pilot-sql.database.windows.net", "emh", client, authentication=method)


def test_a_session_counts_rows_aborts_a_failed_transaction_and_waits_at_most_thirty_seconds() -> None:
    conn = FakeConnection()
    store = AzureSqlStore(conn, integrity=(BrokenError,))
    assert conn.log == [("SET NOCOUNT OFF; SET XACT_ABORT ON; SET LOCK_TIMEOUT 30000", ())] and conn.closed == 1
    store.close()
    assert conn.shut


def test_a_driver_error_that_is_not_the_data_s_fault_is_the_store_unavailable() -> None:
    conn = FakeConnection()
    store = AzureSqlStore(conn)
    conn.failures = [mssql_python.OperationalError("Serialization failure", "[MODEL] deadlocked, the server's text")]
    with pytest.raises(StoreUnavailableError, match=r"^cursor\.get: OperationalError: Serialization failure$") as err:
        store.get_cursor("OCEAN-IMPORT-HOU01", "inbox")
    assert err.value.__cause__ is None and "MODEL" not in str(err.value)  # the server's message is never kept
    conn.failures = [mssql_python.IntegrityError("Integrity constraint violation", "[MODEL]")]
    with pytest.raises(mssql_python.IntegrityError):
        store.get_cursor("OCEAN-IMPORT-HOU01", "inbox")
    conn.failures = [mssql_python.DataError("String data, right-truncated", "[MODEL]")]
    with pytest.raises(mssql_python.DataError):
        store.get_cursor("OCEAN-IMPORT-HOU01", "inbox")
    conn.answers = [([None], -1), ([None], -1)]  # BEGIN; a write whose row count the driver does not know (NOCOUNT)
    with pytest.raises(StoreUnavailableError, match="no row count"):
        store.finish_item("OCEAN-IMPORT-HOU01", Item("AAMk-1", "ck-1", "2026-12-07T15:00:00Z"))


def test_a_commit_that_fails_is_rolled_back_and_the_next_transaction_is_new() -> None:
    """EM19 G-F77: the connection never keeps a transaction that a failed COMMIT left open."""
    conn = FakeConnection()
    store = AzureSqlStore(conn)
    conn.answers = [([None], -1), ([None], 1)]  # BEGIN, the UPDATE that found its row
    conn.failures = [None, None, mssql_python.OperationalError("Communication link failure", "[MODEL]")]
    with pytest.raises(StoreUnavailableError, match="commit"):
        store.set_cursor("OCEAN-IMPORT-HOU01", "inbox", "MODEL")
    assert [sql for sql, _ in conn.log[-2:]] == ["COMMIT TRANSACTION", "IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION"]
    conn.answers = [([None], -1), ([None], 1)]
    store.set_cursor("OCEAN-IMPORT-HOU01", "inbox", "MODEL")
    assert conn.log[-3][0] == "BEGIN TRANSACTION"  # a transaction of its own, not a nested one


def test_times_are_bound_as_utc_datetimes_and_top_comes_first() -> None:
    conn = FakeConnection()
    store = AzureSqlStore(conn, integrity=(BrokenError,))
    conn.answers = [([[("k1",), ("k2",)]], -1)]
    local = T0.astimezone(dt.timezone(dt.timedelta(hours=-6)))
    assert store.due(local, 5, effects={"category_set"}) == ["k1", "k2"]
    sql, args = conn.log[-1]
    assert sql.startswith("SELECT TOP (?) key_hash FROM action") and args[0] == 5
    assert args[2] == T0 and args[2].utcoffset() == dt.timedelta(0)  # the instant, in UTC
    with pytest.raises(ValueError, match="offset"):
        store.claim("k", fence=1, lease_until=dt.datetime(2026, 12, 7), at=T0)  # noqa: DTZ001 - the naive time it refuses


def test_the_row_of_a_batch_comes_after_its_counts() -> None:
    conn = FakeConnection()
    store = AzureSqlStore(conn, integrity=(BrokenError,))
    conn.answers = [([None, [(42,)]], -1)]  # INSERT ...: its count; SELECT SCOPE_IDENTITY(): the row
    entry = JournalEntry(EntryKind.PROPOSAL, "edocs_attach", T0, workitem_id="7f3c1a2b-4d5e-4f60-8a71-0b2c3d4e5f60")
    assert store.journal_append(entry) == 42
    assert conn.log[-1][0].startswith("INSERT INTO filing_journal") and "NOCOUNT" not in conn.log[-1][0]
    conn.failures = [BrokenError("ck_filing_code")]
    with pytest.raises(StoreError):
        store.journal_append(entry)
    assert conn.closed == 3  # every cursor is closed, also after an error


def test_a_statement_that_returns_nothing_is_an_empty_result() -> None:
    conn = FakeConnection()
    store = AzureSqlStore(conn, integrity=(BrokenError,))
    conn.answers = [([None], -1), ([None], 1)]  # BEGIN, then the UPDATE that found its row: no INSERT
    store.set_cursor("OCEAN-IMPORT-HOU01", "inbox", "MODEL")
    update = "UPDATE delta_cursor WITH (UPDLOCK, HOLDLOCK) SET link = ? WHERE mailbox = ? AND folder = ?"
    assert [s for s, _ in conn.log[1:]] == ["BEGIN TRANSACTION", update, "COMMIT TRANSACTION"]
    conn.failures = [None, BrokenError("deadlock victim")]  # BEGIN passes, the UPDATE fails
    with pytest.raises(BrokenError):
        store.set_cursor("OCEAN-IMPORT-HOU01", "inbox", "MODEL")
    assert conn.log[-1][0] == "IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION"


def test_the_driver_gives_its_integrity_error_and_signs_in_with_the_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    assert azure.integrity_errors() == (mssql_python.IntegrityError,)
    calls: list[tuple[str, dict[str, Any]]] = []

    def connect(text: str, **kwargs: Any) -> FakeConnection:
        calls.append((text, kwargs))
        return FakeConnection()

    monkeypatch.setattr(mssql_python, "connect", connect)
    store = AzureSqlStore.connect("emh-pilot-sql.database.windows.net", "emh", CLIENT, timeout=15)
    assert calls == [
        (connection_string("emh-pilot-sql.database.windows.net", "emh", CLIENT), {"autocommit": True, "timeout": 15})
    ]
    assert store.integrity_errors == (mssql_python.IntegrityError,)
    assert store.unavailable_errors == (mssql_python.Error,) and store.data_errors == (mssql_python.DataError,)

    def refuse(_text: str, **_kwargs: Any) -> FakeConnection:
        raise mssql_python.OperationalError("Client unable to establish connection", "[MODEL] firewall, the server's text")

    monkeypatch.setattr(mssql_python, "connect", refuse)
    with pytest.raises(StoreUnavailableError, match=r"^connect: OperationalError: Client unable to establish connection$"):
        AzureSqlStore.connect("emh-pilot-sql.database.windows.net", "emh", CLIENT)


def test_times_read_back_from_azure_sql_are_the_same_instants() -> None:
    local = T0.astimezone(dt.timezone(dt.timedelta(hours=-6)))  # a DATETIMEOFFSET keeps the offset it was given
    assert as_time(local) == T0 and as_text(local) == "2026-12-07T15:00:00.000000+00:00"
    assert as_time(dt.datetime(2026, 12, 7, 15, 0)).utcoffset() == dt.timedelta(0)  # noqa: DTZ001 - SYSUTCDATETIME() has none


def test_a_store_given_every_error_class_loads_no_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(azure, "_driver", lambda: pytest.fail("the driver is not loaded"))
    store = AzureSqlStore(FakeConnection(), integrity=(BrokenError,), unavailable=(OSError,), data=(ValueError,))
    assert (store.integrity_errors, store.unavailable_errors, store.data_errors) == ((BrokenError,), (OSError,), (ValueError,))
