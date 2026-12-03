"""The filing journal (EM03 F08): metadata only, appended, never changed; a correction supersedes once."""

import sqlite3
from pathlib import Path

import pytest
from filing_support import AT, sha, wid

from emh.adapters.sql.sqlite import SqliteFilingJournal, SqliteStore
from emh.ports.journal import EntryKind, JournalEntry
from emh.ports.store import StoreError

W = wid("journal")


def entry(code: str = "edocs_attach", **fields: object) -> JournalEntry:
    return JournalEntry(EntryKind(fields.pop("kind", "proposal")), code, AT, **{"workitem_id": W, **fields})  # type: ignore[arg-type]


def test_entries_are_appended_and_read_back_in_order(store: SqliteStore) -> None:
    j = SqliteFilingJournal(store)
    first = j.append(entry(job="S900000039", ref_hash=sha("event"), key_label="0" * 8 + "-0000-5000-8000-" + "0" * 12))
    second = j.append(entry("folder_move", mailbox_code="OCEAN-IMPORT-HOU01", data_type="shipment_correspondence"))
    assert [n for n, _ in j.entries(workitem_id=W)] == [first, second]
    (_, back) = j.entries(job="S900000039")[0]
    assert back == entry(job="S900000039", ref_hash=sha("event"), key_label="0" * 8 + "-0000-5000-8000-" + "0" * 12)


def test_a_correction_supersedes_once_and_the_current_view_follows(store: SqliteStore) -> None:
    j = SqliteFilingJournal(store)
    bad = j.append(entry("retry_result", job="S900000039"))
    fix = j.append(entry("retry_result", kind="correction", job="S900000039", supersedes=bad))
    assert [n for n, _ in j.current(job="S900000039")] == [fix] and len(j.entries(job="S900000039")) == 2
    with pytest.raises(StoreError, match="superseded already"):
        j.append(entry("retry_result", kind="correction", job="S900000039", supersedes=bad))
    with pytest.raises(StoreError):
        j.append(entry("retry_result", kind="correction", supersedes=999))  # names no entry
    with pytest.raises(StoreError):
        j.append(entry("retry_result", supersedes=bad))  # only a correction supersedes
    with pytest.raises(StoreError):
        j.append(entry("retry_result", kind="correction"))  # and a correction always does


@pytest.mark.parametrize(
    "fields",
    [
        {"workitem_id": None},  # an entry names a work item or a job
        {"code": "Free text"},
        {"code": "x"},
        {"job": "s9-lower"},
        {"ref_hash": "z" * 64},
        {"ref_hash": "ab"},
        {"mailbox_code": "box with space"},
        {"data_type": "Shipment"},
        {"key_label": "short"},
    ],
)
def test_the_journal_takes_codes_and_hashes_never_text(store: SqliteStore, fields: dict[str, object]) -> None:
    code = str(fields.pop("code", "edocs_attach"))
    with pytest.raises(StoreError):
        SqliteFilingJournal(store).append(entry(code, **fields))


def test_nothing_in_the_journal_is_changed_or_removed(store: SqliteStore) -> None:
    j = SqliteFilingJournal(store)
    j.append(entry())
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        store._db.execute("UPDATE filing_journal SET code = 'other'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        store._db.execute("DELETE FROM filing_journal")
    assert len(j.entries(workitem_id=W)) == 1
    with pytest.raises(ValueError, match="a work item or a job"):
        j.entries()
    with pytest.raises(ValueError, match="a work item or a job"):
        j.current(workitem_id=W, job="S900000039")


def test_g_f55_the_prepared_azure_sql_journal_keeps_the_sqlite_rules() -> None:
    root = Path(__file__).resolve().parents[2]
    azure = (root / "docs" / "sql" / "azure-sql.v1.sql").read_text(encoding="utf-8")
    table = azure[azure.index("CREATE TABLE dbo.filing_journal") : azure.index("GRANT INSERT, SELECT ON dbo.filing_journal")]
    for check in (
        "ck_filing_code",
        "ck_filing_mailbox",
        "ck_filing_data_type",
        "ck_filing_job",
        "ck_filing_ref",
        "ck_filing_item",
    ):
        assert f"CONSTRAINT {check}" in table, check
    assert "LIKE '[a-z]%'" in table  # a code starts with a letter, as SQLite's GLOB has it
    assert "INSTEAD OF UPDATE, DELETE" in table and "THROW 51000" in table  # append-only in the database itself
    assert "DENY UPDATE, DELETE ON dbo.filing_journal TO emh_runtime;" in table
    assert "CREATE UNIQUE INDEX ux_fail_open_one" in azure  # one open fail-open episode per mailbox (EM16 G-F51)
