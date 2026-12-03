"""The store's SQL, checked without SQL Server (C5 v3, O16; C5 v4).

T-SQL: every statement of docs/sql/azure-sql.v1.sql and of `emh.adapters.sql.azure.STATEMENTS` parses as T-SQL
(sqlglot), and every table and column a statement names is one the schema creates. Three kinds of statement are beyond
the parser and are matched whole instead: CREATE ROLE, the append-only trigger and the DENY. The parser accepts types
SQL Server refuses, such as VARBINARY(8192), so the length of every type and the width of every key are checked here
(EM19 G-F78). The runtime role may update exactly the columns the statements set (EM20-23). SQLite compiles every
statement of its own table against its schema (EXPLAIN). SQL Server runs both in the CI job `sql-server`.
"""

import re
import sqlite3
from pathlib import Path

import sqlglot
from sqlglot import exp

from emh.adapters.sql import azure, statements
from emh.adapters.sql import sqlite as sqlite_store

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = (ROOT / "docs" / "sql" / "azure-sql.v1.sql").read_text(encoding="utf-8")
RUNTIME_USER = (ROOT / "docs" / "sql" / "azure-sql.v1.runtime-user.sql").read_text(encoding="utf-8")
ROLE_MEMBER = (ROOT / "docs" / "sql" / "azure-sql.v1.role-member.sql").read_text(encoding="utf-8")
SAMPLE = {
    "kinds": "?, ?",
    "held": " AND target_instance NOT IN (?)",
    "where": " AND (effect NOT IN (?) OR target_instance IN (?))",
}
WHOLE = {  # statements beyond the parser, matched whole
    "CREATE ROLE": re.compile(r"CREATE ROLE emh_(runtime|loader|reader)"),
    "CREATE TRIGGER": re.compile(
        r"CREATE TRIGGER dbo\.tr_filing_journal_append_only ON dbo\.filing_journal INSTEAD OF UPDATE, DELETE AS\s+"
        r"BEGIN\s+THROW 51000, 'the filing journal is append-only', 1;\s+END;?"
    ),
    "DENY": re.compile(r"DENY UPDATE, DELETE ON dbo\.filing_journal TO emh_runtime"),
}


def batches(text: str) -> list[str]:
    """The batches of a script, as sqlcmd cuts it at its GO lines; comments off."""
    out: list[str] = [""]
    for line in text.splitlines():
        if line.strip() == "GO":
            out.append("")
        else:
            out[-1] += line.split("--", 1)[0] + "\n"
    return [b.strip() for b in out if b.strip()]


def split(batch: str) -> list[str]:
    """A batch's statements, cut at `;` outside parentheses and quotes; a trigger is one statement."""
    if batch.startswith("CREATE TRIGGER"):
        return [batch]
    out, part, depth, quoted = [], "", 0, False
    for ch in batch:
        quoted = not quoted if ch == "'" else quoted
        depth += (ch == "(") - (ch == ")") if not quoted else 0
        if ch == ";" and depth == 0 and not quoted:
            out.append(part.strip())
            part = ""
        else:
            part += ch
    return [s for s in [*out, part.strip()] if s]


def schema_statements() -> list[str]:
    return [s for b in batches(SCHEMA) for s in split(b)]


def trees() -> list[exp.Expression]:
    return [sqlglot.parse_one(t, read="tsql") for t in schema_statements() if not any(t.startswith(k) for k in WHOLE)]


def types() -> dict[str, dict[str, str]]:
    """Every table's columns with their T-SQL types, as `VARCHAR(32)` or `NVARCHAR(MAX)`."""
    out: dict[str, dict[str, str]] = {}
    for tree in trees():
        if isinstance(tree, exp.Create) and tree.kind == "TABLE":
            schema = tree.this
            out[schema.this.name] = {
                c.name: c.args["kind"].sql("tsql") for c in schema.expressions if isinstance(c, exp.ColumnDef)
            }
    return out


def tables() -> dict[str, set[str]]:
    return {table: set(columns) for table, columns in types().items()}


def views() -> dict[str, exp.Create]:
    return {t.this.name: t for t in trees() if isinstance(t, exp.Create) and t.kind == "VIEW"}


def grants(role: str) -> dict[str, dict[str, set[str] | None]]:
    """Object -> privilege -> the columns it names, None for the whole object."""
    out: dict[str, dict[str, set[str] | None]] = {}
    for tree in trees():
        if isinstance(tree, exp.Grant) and any(p.name == role for p in tree.args["principals"]):
            rights = out.setdefault(tree.args["securable"].name, {})
            for privilege in tree.args["privileges"]:
                rights[privilege.this.name] = {c.name for c in privilege.expressions} or None
    return out


def set_columns() -> dict[str, set[str]]:
    """Table -> every column an UPDATE statement of the store sets."""
    out: dict[str, set[str]] = {}
    for sql in azure.STATEMENTS.values():
        for tree in sqlglot.parse(sql.format(**SAMPLE) if "{" in sql else sql, read="tsql"):
            if isinstance(tree, exp.Update):
                out.setdefault(tree.this.name, set()).update(e.this.name for e in tree.expressions)
    return out


def test_every_statement_of_the_schema_parses_as_t_sql() -> None:
    whole: list[str] = []
    for text in schema_statements():
        head = next((k for k in WHOLE if text.startswith(k)), None)
        if head is not None:
            assert WHOLE[head].fullmatch(text), text[:80]
            whole.append(head)
            continue
        tree = sqlglot.parse_one(text, read="tsql")  # raises on a syntax error
        assert not isinstance(tree, exp.Command), text[:80]
    assert sorted(whole) == ["CREATE ROLE", "CREATE ROLE", "CREATE ROLE", "CREATE TRIGGER", "DENY"]
    assert set(tables()) == {
        "action", "workitem", "journal", "dead_letter", "delta_cursor", "crash", "snapshot", "filing_journal",
        "fail_open_episode", "delta_run", "identity_entry", "identity_delivery", "known_delivery", "thread_entry",
        "draft_count", "open_request", "locator",
    }  # fmt: skip


def test_the_runtime_role_updates_exactly_the_columns_v2_sets_and_deletes_nothing() -> None:
    runtime, setting = grants("emh_runtime"), set_columns()
    assert set(runtime) == set(tables())
    for table, rights in runtime.items():
        assert "SELECT" in rights and rights["SELECT"] is None and "DELETE" not in rights, table
        assert ("INSERT" in rights and rights["INSERT"] is None) == (table != "snapshot"), table  # the loader writes it
        assert rights.get("UPDATE") == (setting.get(table) if table != "snapshot" else None), table
    assert {t for t, r in runtime.items() if "UPDATE" not in r} == {
        "dead_letter", "filing_journal", "identity_delivery", "locator", "snapshot", "thread_entry"
    }  # fmt: skip
    assert setting["action"] >= {"status", "fence", "calls"} and "key_hash" not in setting["action"]
    assert "DENY UPDATE, DELETE ON dbo.filing_journal TO emh_runtime;" in SCHEMA


def test_the_loader_writes_the_snapshot_and_on_call_reads_the_views_alone() -> None:
    assert grants("emh_loader") == {"snapshot": {"SELECT": None, "INSERT": None, "UPDATE": None}}
    assert set(setting := set_columns()["snapshot"]) == {"export", "control"} and setting
    assert set(views()) == {"ops_progress", "ops_journal", "ops_actions", "ops_dead_letters", "ops_store"}
    assert grants("emh_reader") == {name: {"SELECT": None} for name in views()}
    hidden = {  # locators, links, hashes of messages and the content-bearing documents: never in an on-call view
        "immutable_id", "link", "message_hash", "text_sha256", "lines", "immutable_id_hash", "change_key_hash", "key_hash",
        "canonical_tuple", "payload", "doc", "export", "value_hash", "fingerprint", "domain_hash", "business_id",
        "target_instance", "owner_ref",
    }  # fmt: skip
    for name, view in views().items():
        query = view.expression
        used = {t.name for t in query.find_all(exp.Table)}
        named = {c.name for c in query.find_all(exp.Column)}
        assert used <= set(tables()) and named <= set().union(*(tables()[t] for t in used)), name
        assert not named & hidden, (name, named & hidden)


FIXED = {"BIGINT": 8, "INTEGER": 4, "TINYINT": 1, "BIT": 1, "DATE": 3, "DATETIMEOFFSET": 10, "UNIQUEIDENTIFIER": 16}


def _width(sql_type: str) -> int | None:
    """A key column's bytes; None for MAX, which no key may hold."""
    found = re.fullmatch(r"(\w+)(?:\((\w+)\))?", sql_type)
    assert found is not None, sql_type
    name, size = found.groups()
    if name in FIXED:
        return FIXED[name]
    assert size is not None, sql_type
    return None if size == "MAX" else int(size) * (2 if name.startswith("N") else 1)


def test_every_type_is_one_sql_server_takes() -> None:
    """sqlglot takes VARBINARY(8192); SQL Server takes 8000 bytes, 4000 characters for N types, or MAX (G-F78)."""
    for table, columns in types().items():
        for column, sql_type in columns.items():
            found = re.fullmatch(r"(\w+)(?:\((\w+)\))?", sql_type)
            assert found is not None, (table, column, sql_type)
            name, size = found.groups()
            if name in {"CHAR", "VARCHAR", "BINARY", "VARBINARY"}:
                assert size == "MAX" or 1 <= int(size) <= 8000, (table, column, sql_type)
            elif name in {"NCHAR", "NVARCHAR"}:
                assert size == "MAX" or 1 <= int(size) <= 4000, (table, column, sql_type)
            else:
                assert name in FIXED, (table, column, sql_type)


def test_every_key_fits_its_index() -> None:
    """A clustered key holds 900 bytes, a nonclustered one 1700, and no key holds a MAX column (F48, G-F79)."""
    typed = types()
    keys: list[tuple[str, list[str], int]] = []
    for text in schema_statements():
        table = re.match(r"CREATE TABLE dbo\.(\w+)", text)
        if table is not None:
            name = table.group(1)
            for column, kind in re.findall(r"^\s*(\w+) [A-Z].*?(PRIMARY KEY|UNIQUE)\b(?! \()", text, re.M):
                keys.append((name, [column], 900 if kind == "PRIMARY KEY" else 1700))
            for kind, columns in re.findall(r"CONSTRAINT \w+ (PRIMARY KEY|UNIQUE) \(([^)]*)\)", text):
                keys.append((name, [c.strip() for c in columns.split(",")], 900 if kind == "PRIMARY KEY" else 1700))
        for name, columns in re.findall(r"CREATE (?:UNIQUE )?INDEX \w+ ON dbo\.(\w+) \(([^)]*)\)", text):
            keys.append((name, [c.strip() for c in columns.split(",")], 1700))
    assert len(keys) >= 20
    for name, columns, limit in keys:
        widths = [_width(typed[name][c]) for c in columns]
        assert None not in widths and sum(w for w in widths if w is not None) <= limit, (name, columns)


def test_the_user_scripts_bind_a_principal_by_its_id_and_check_before_they_change_anything() -> None:
    assert "CREATE USER [$(RUNTIME_IDENTITY)] FROM EXTERNAL PROVIDER WITH OBJECT_ID = '$(RUNTIME_OBJECT_ID)';" in RUNTIME_USER
    assert "ALTER ROLE emh_runtime ADD MEMBER [$(RUNTIME_IDENTITY)];" in RUNTIME_USER
    assert RUNTIME_USER.index("THROW 50002") < RUNTIME_USER.index("CREATE USER")  # a name in use stops it first
    assert "CAST('$(RUNTIME_CLIENT_ID)' AS UNIQUEIDENTIFIER)" in RUNTIME_USER  # the SID is the client ID
    assert "IF '$(ROLE)' NOT IN ('emh_loader', 'emh_reader')" in ROLE_MEMBER and "emh_runtime ADD" not in ROLE_MEMBER
    assert "WITH OBJECT_ID = '$(GROUP_OBJECT_ID)'" in ROLE_MEMBER


def _columns(tree: exp.Expression) -> set[str]:
    named = {c.name for c in tree.find_all(exp.Column)}
    for insert in tree.find_all(exp.Insert):
        if isinstance(insert.this, exp.Schema):
            named |= {i.name for i in insert.this.expressions}
    return named


def test_every_t_sql_statement_parses_and_names_what_the_schema_creates() -> None:
    known = tables()
    for name, sql in azure.STATEMENTS.items():
        text = sql.format(**SAMPLE) if "{" in sql else sql
        for tree in sqlglot.parse(text, read="tsql"):
            assert tree is not None and not isinstance(tree, exp.Command), name
            if isinstance(tree, exp.Set):  # SET NOCOUNT, XACT_ABORT, LOCK_TIMEOUT: session options, no names
                continue
            used = {t.name for t in tree.find_all(exp.Table)}
            assert used <= set(known), (name, used - set(known))
            columns = set().union(*(known[t] for t in used)) if used else set()
            assert _columns(tree) <= columns, (name, _columns(tree) - columns)


def test_sqlite_compiles_every_statement_of_its_table() -> None:
    db = sqlite3.connect(":memory:")
    db.executescript(sqlite_store.SCHEMA)
    for sql in sqlite_store.STATEMENTS.values():
        text = sql.format(**SAMPLE) if "{" in sql else sql
        db.execute("EXPLAIN " + text, [None] * text.count("?"))  # an unknown table or column raises here
    db.close()


def test_both_dialects_have_the_same_statements_and_only_t_sql_locks() -> None:
    assert set(sqlite_store.STATEMENTS) == set(azure.STATEMENTS) - {"session"}
    assert set(statements.SQLITE) | {"session"} == set(statements.TSQL)
    assert not any("WITH (" in s for s in sqlite_store.STATEMENTS.values())
    locking = {n for n, s in azure.STATEMENTS.items() if statements.TSQL_LOCK in s}
    assert locking == {n for n, s in statements.PORTABLE.items() if "{lock}" in s} and len(locking) >= 19
    assert "thread.get" not in locking and "thread.insert" in locking  # a written-once entry is read without a lock
    assert azure.STATEMENTS["session"] == "SET NOCOUNT OFF; SET XACT_ABORT ON; SET LOCK_TIMEOUT 30000"
    assert not any("NOCOUNT ON" in s for s in azure.STATEMENTS.values())  # it would stay for the session (EM19)
