"""The SQL store on Azure SQL (Design 3.4; C5 v3, O16), with mssql-python, Microsoft's driver.

The driver carries its own ODBC driver, so the Function's host needs nothing installed. The store signs in as the
Function's user-assigned managed identity (`Authentication=ActiveDirectoryMsi`, the identity's client ID as UID) and
encrypts the connection with a checked server certificate. An operator's command (`emh readmodel load`, C5 v4) signs in
as the person, in the browser or with an Azure CLI sign-in (`ActiveDirectoryInteractive`, `ActiveDirectoryDefault`).
The logic is the one SQLite runs (`emh.adapters.sql.store`); this module adds the T-SQL statements
(`emh.adapters.sql.statements.TSQL`), explicit transactions on an autocommit connection, times bound as DATETIMEOFFSET,
and the session's settings: row counts on, a run-time error ends the whole transaction (`XACT_ABORT`), and a lock
wait of at most 30 seconds, the wait SQLite's busy timeout allows.

Every driver error except a broken constraint or a refused value leaves the store as `StoreUnavailableError`, named by
its class and the driver's fixed description of its SQLSTATE, never the server's message.

Not run against SQL Server in this workspace: the conformance suite (tests/store) runs on SQLite in every gate, and
against SQL Server in the CI job `sql-server` (EMH_SQLSERVER_CONNECTION). Every T-SQL statement is checked here for its
syntax and for the tables and columns it names (tests/static/test_tsql.py).
"""

import datetime as dt
import re
from collections.abc import Sequence
from typing import Any, Self

from emh.adapters.sql import statements
from emh.adapters.sql.store import Result, SqlStore, utc_text
from emh.ports.store import StoreUnavailableError

STATEMENTS = statements.table(statements.TSQL, lock=statements.TSQL_LOCK)
SERVER = re.compile(r"[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\.database\.windows\.net")  # Azure SQL Database, public cloud
DATABASE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
CLIENT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
RUNTIME = "ActiveDirectoryMsi"
OPERATOR = frozenset({"ActiveDirectoryInteractive", "ActiveDirectoryDefault"})  # a person, never a stored secret


def connection_string(server: str, database: str, client_id: str | None, *, authentication: str = RUNTIME) -> str:
    """The connection string of the runtime identity, or of an operator. Each part is checked first, so none can add a
    keyword."""
    if not SERVER.fullmatch(server):
        raise ValueError("the server is an Azure SQL Database name, <name>.database.windows.net")
    if not DATABASE.fullmatch(database):
        raise ValueError("the database is a name of letters, digits, '_' and '-'")
    if authentication == RUNTIME:
        if client_id is None or not CLIENT_ID.fullmatch(client_id):
            raise ValueError("the identity is the client ID (a GUID) of the user-assigned managed identity")
        who = f"Authentication={RUNTIME};UID={client_id};"
    elif authentication in OPERATOR and client_id is None:
        who = f"Authentication={authentication};"
    else:
        raise ValueError(f"an operator signs in with one of {sorted(OPERATOR)} and names no client ID")
    return (
        f"Server=tcp:{server},1433;Database={database};{who}"
        "Encrypt=yes;TrustServerCertificate=no;HostNameInCertificate=*.database.windows.net;"
        "ConnectRetryCount=3;ConnectRetryInterval=10"
    )


def _driver() -> Any:
    import mssql_python  # noqa: PLC0415 - the driver loads a native library; only the Function app and the loader need it

    return mssql_python


def integrity_errors() -> tuple[type[Exception], ...]:
    return (_driver().IntegrityError,)


def _describe(exc: Exception) -> str:
    """The driver's class and its fixed description of the SQLSTATE; the server's own message is never kept."""
    fixed = getattr(exc, "driver_error", "")
    return f"{type(exc).__name__}: {fixed}" if isinstance(fixed, str) and fixed else type(exc).__name__


class AzureSqlStore(SqlStore):
    """The store on one Azure SQL database, through a DB-API connection in autocommit mode."""

    limit_first = True  # TOP (?) comes first

    def __init__(
        self,
        connection: Any,
        *,
        integrity: tuple[type[Exception], ...] | None = None,
        unavailable: tuple[type[Exception], ...] | None = None,
        data: tuple[type[Exception], ...] | None = None,
    ) -> None:
        if integrity is None or unavailable is None or data is None:
            driver = _driver()
            integrity = integrity if integrity is not None else (driver.IntegrityError,)
            unavailable = unavailable if unavailable is not None else (driver.Error,)
            data = data if data is not None else (driver.DataError,)
        super().__init__(STATEMENTS, integrity, unavailable, data)
        self._db = connection
        self.run("session")  # row counts on, XACT_ABORT on, and a lock waits at most 30 seconds

    @classmethod
    def connect(
        cls, server: str, database: str, client_id: str | None, *, authentication: str = RUNTIME, timeout: int = 30
    ) -> Self:
        driver = _driver()
        text = connection_string(server, database, client_id, authentication=authentication)
        try:
            connection = driver.connect(text, autocommit=True, timeout=timeout)
        except driver.Error as exc:
            raise StoreUnavailableError(f"connect: {_describe(exc)}") from None
        return cls(connection)

    @staticmethod
    def describe(exc: Exception) -> str:
        return _describe(exc)

    def close(self) -> None:
        self._db.close()

    def _time(self, at: dt.datetime) -> Any:
        """The same instant as SQLite's text, bound as a DATETIMEOFFSET in UTC."""
        return dt.datetime.fromisoformat(utc_text(at))

    def _execute(self, sql: str, args: Sequence[Any]) -> Result:
        cur = self._db.cursor()
        try:
            cur.execute(sql, tuple(args))
            while cur.description is None and cur.nextset():  # INSERT ...; SELECT: the row comes after the count
                pass
            rows = [tuple(r) for r in cur.fetchall()] if cur.description is not None else []
            return Result(rows, int(cur.rowcount))
        finally:
            cur.close()
