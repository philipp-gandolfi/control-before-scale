"""The SQL store (Design 3.3, 3.4): one row per key, conditional updates, no body column, the capture ports."""

import base64
import datetime as dt
from collections.abc import Iterator
from pathlib import Path

import pytest
from effects_support import EVERYTHING, MAILBOX, T0, intended, payload, proposal

from emh.adapters.sql.sqlite import SCHEMA, SqliteCursors, SqliteJournal, SqliteStore, hash_key, utc_text
from emh.domain.enums import Effect
from emh.domain.model import Action
from emh.effects.outbox import admit
from emh.inbound.ports import Item
from emh.ports.store import DuplicateKeyError, KeyCollisionError, StoreUnavailableError

LATER = T0 + dt.timedelta(seconds=60)
ALL = {e.value for e in Effect}


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


def test_a_row_round_trips_as_a_valid_action(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)
    store.insert(row, payload(Effect.CATEGORY_SET))
    got = store.get(row["key_hash"])
    assert got is not None and got.lease_until is None and got.payload == {}
    assert Action.from_obj(got.row).to_obj() == got.row
    assert {k: got.row[k] for k in ("key", "key_hash", "canonical_tuple_b64", "key_label", "status")} == {
        k: row[k] for k in ("key", "key_hash", "canonical_tuple_b64", "key_label", "status")
    }
    assert store.get("0" * 64) is None


def test_a_second_insert_of_the_same_key_fails(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)
    store.insert(row, {})
    with pytest.raises(DuplicateKeyError):
        store.insert(row, {})


def test_the_same_hash_with_another_tuple_is_an_incident(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)
    store.insert(row, {})
    store._db.execute("UPDATE action SET canonical_tuple = ? WHERE key_hash = ?", (b"forged", row["key_hash"]))
    with pytest.raises(KeyCollisionError):
        store.insert(row, {})


def test_no_payload_or_work_item_carries_a_body(store: SqliteStore) -> None:
    with pytest.raises(ValueError, match="body"):
        store.insert(intended(Effect.DRAFT_CREATE), {"body": "MODEL"})
    with pytest.raises(ValueError, match="body"):
        store.put_workitem("w", {"body": "MODEL"})
    store.put_workitem("w", {"state": "open"})
    store.put_workitem("w", {"state": "waiting"})
    assert store.get_workitem("w") == {"state": "waiting"}
    assert store.get_workitem("x") is None


def test_the_schema_has_no_body_and_no_address_column(store: SqliteStore) -> None:
    """Design 5.7: a `body` column may not exist; neither may a column for an address, a subject or a sender."""
    tables = [r[0] for r in store._db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    columns = {c[1] for t in tables for c in store._db.execute(f"PRAGMA table_info({t})")}
    assert {"action", "workitem", "journal", "delta_cursor", "thread_entry"} <= set(tables) and "payload" in columns
    assert not {c for c in columns if any(w in c.lower() for w in ("body", "address", "subject", "sender", "email"))}
    assert "CREATE TABLE" in SCHEMA


def test_only_one_dispatcher_wins_the_claim(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)
    store.insert(row, {})
    k = row["key_hash"]
    assert store.claim(k, fence=1, lease_until=LATER, at=T0)
    assert not store.claim(k, fence=1, lease_until=LATER, at=T0)
    got = store.get(k)
    assert got is not None and got.row["status"] == "calling" and got.row["fence"] == 1 and got.row["calls"] == 1
    assert got.lease_until == LATER


def test_a_take_over_needs_an_expired_lease_and_a_growing_generation(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)
    store.insert(row, {})
    k = row["key_hash"]
    store.claim(k, fence=1, lease_until=LATER, at=T0)
    assert not store.take_over(k, old_fence=1, fence=2, lease_until=LATER, at=T0)  # the lease still holds
    with pytest.raises(ValueError, match="grows"):
        store.take_over(k, old_fence=1, fence=1, lease_until=LATER, at=LATER)
    after = LATER + dt.timedelta(seconds=1)
    assert store.take_over(k, old_fence=1, fence=2, lease_until=after + dt.timedelta(seconds=60), at=after)
    assert not store.finish(k, fence=1, status="published", native_id_hash="a" * 64, last_result=None, attempts=0, at=after)
    got = store.get(k)
    assert got is not None and got.row["calls"] == 1 and got.row["fence"] == 2


def test_calls_are_capped_at_two(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)
    store.insert(row, {})
    k = row["key_hash"]
    store.claim(k, fence=1, lease_until=LATER, at=T0)
    assert not store.count_call(k, fence=2, until=T0, at=T0)
    assert not store.count_call(k, fence=1, until=LATER, at=T0)  # no room left in the lease (EM14 G-F18)
    assert store.count_call(k, fence=1, until=T0, at=T0)
    assert not store.count_call(k, fence=1, until=T0, at=T0)


def test_finish_checks_status_names_and_target(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)
    store.insert(row, {})
    k = row["key_hash"]
    store.claim(k, fence=1, lease_until=LATER, at=T0)
    with pytest.raises(ValueError, match="published or outcome_unknown"):
        store.finish(k, fence=1, status="intended", native_id_hash=None, last_result=None, attempts=0, at=T0)
    with pytest.raises(ValueError, match="names its target"):
        store.finish(k, fence=1, status="published", native_id_hash=None, last_result=None, attempts=0, at=T0)
    with pytest.raises(ValueError, match="names its target"):
        store.finish(k, fence=1, status="outcome_unknown", native_id_hash="a" * 64, last_result=None, attempts=0, at=T0)
    assert store.finish(k, fence=1, status="outcome_unknown", native_id_hash=None, last_result="unreadable", attempts=1, at=T0)
    got = store.get(k)
    assert got is not None and got.row["reconcile"] == {"attempts": 1, "last_result": "unreadable"}
    assert got.lease_until is None and dt.datetime.fromisoformat(got.row["updated_at"]) == T0


def test_due_lists_intended_rows_and_expired_leases(store: SqliteStore) -> None:
    a, b = intended(Effect.CATEGORY_SET), intended(Effect.DRAFT_CREATE)
    shadow = proposal(Effect.LIST_CREATE)
    store.insert(a, {})
    store.insert(b, {})
    store.insert(shadow, {})
    store.claim(b["key_hash"], fence=1, lease_until=LATER, at=T0)
    assert set(store.due(T0, 10, effects=ALL)) == {a["key_hash"]}
    assert set(store.due(LATER + dt.timedelta(microseconds=1), 10, effects=ALL)) == {a["key_hash"], b["key_hash"]}
    assert len(store.due(LATER + dt.timedelta(seconds=1), 1, effects=ALL)) == 1


def test_a_shadow_row_is_promoted_once(store: SqliteStore) -> None:
    shadow = proposal(Effect.CATEGORY_SET)
    store.insert(shadow, {})
    with pytest.raises(ValueError, match="only the scorecard's effects"):
        store.promote(shadow["key_hash"], mode="shadow", stage=None, payload={}, at=T0)
    assert store.promote(shadow["key_hash"], mode="limited", stage="L1", payload={}, at=T0)
    assert not store.promote(shadow["key_hash"], mode="limited", stage="L1", payload={}, at=T0)
    got = store.get(shadow["key_hash"])
    assert got is not None and got.row["status"] == "intended" and got.row["stage"] == "L1"


def test_times_need_an_offset() -> None:
    with pytest.raises(ValueError, match="offset"):
        utc_text(dt.datetime(2026, 12, 7, 15, 0))  # noqa: DTZ001 - the naive time under test
    assert utc_text(dt.datetime(2026, 12, 7, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))) == utc_text(T0)


def test_a_failed_transaction_leaves_nothing(store: SqliteStore) -> None:
    row = intended(Effect.CATEGORY_SET)

    def decide() -> None:
        with store.transaction():
            store.insert(row, {})
            store.put_workitem("w", {"state": "open"})
            raise RuntimeError("the decision failed")

    with pytest.raises(RuntimeError):
        decide()
    assert store.get(row["key_hash"]) is None and store.get_workitem("w") is None
    with store.transaction(), store.transaction():
        store.insert(row, {})
    assert store.get(row["key_hash"]) is not None


def test_the_tuple_is_stored_as_bytes(store: SqliteStore) -> None:
    row = intended(Effect.SCORECARD_PUBLISH)
    store.insert(row, payload(Effect.SCORECARD_PUBLISH))
    raw = store._db.execute("SELECT canonical_tuple FROM action").fetchone()[0]
    assert bytes(raw) == base64.b64decode(row["canonical_tuple_b64"])


def test_capture_runs_on_the_sql_journal_and_cursors(store: SqliteStore) -> None:
    journal, cursors = SqliteJournal(store), SqliteCursors(store)
    item = Item("AAMk-1", "ck-1", "2026-12-07T15:00:00Z")
    assert not journal.done(MAILBOX, item) and journal.begin(MAILBOX, item)
    assert journal.begin(MAILBOX, item) and not journal.done(MAILBOX, item)  # recorded but not finished: still to handle
    journal.finish(MAILBOX, item)
    assert not journal.begin(MAILBOX, item) and journal.done(MAILBOX, item)
    journal.dead_letter(MAILBOX, "inbox", item, "crashed twice")
    assert store.dead_letters() == [(MAILBOX, "inbox", "AAMk-1", "2026-12-07T15:00:00Z", "crashed twice")]
    (row,) = store._db.execute("SELECT immutable_id_hash, change_key_hash, received_at FROM journal").fetchall()
    assert row == (hash_key("AAMk-1"), hash_key("ck-1"), "2026-12-07T15:00:00Z")  # no Graph ID in the journal's key
    assert cursors.get(MAILBOX, "inbox") is None
    cursors.set(MAILBOX, "inbox", "delta-1")
    cursors.set(MAILBOX, "inbox", "delta-2")
    assert cursors.get(MAILBOX, "inbox") == "delta-2"
    assert cursors.crashes(MAILBOX, "inbox", None) == 0
    cursors.crash(MAILBOX, "inbox", None)
    cursors.crash(MAILBOX, "inbox", None)
    assert cursors.crashes(MAILBOX, "inbox", None) == 2


def test_two_stores_on_one_file_share_rows(tmp_path: Path) -> None:
    one, two = SqliteStore(tmp_path / "x.sqlite"), SqliteStore(tmp_path / "x.sqlite")
    row = admit(proposal(Effect.CATEGORY_SET), EVERYTHING)
    one.insert(row, {})
    assert two.claim(row["key_hash"], fence=1, lease_until=LATER, at=T0)
    assert not one.claim(row["key_hash"], fence=1, lease_until=LATER, at=T0)
    one.close()
    two.close()


def test_the_prepared_azure_sql_schema_has_no_body_column_either() -> None:
    ddl = (Path(__file__).resolve().parents[2] / "docs" / "sql" / "azure-sql.v1.sql").read_text(encoding="utf-8")
    columns = [line.split()[0] for line in ddl.splitlines() if line.startswith("  ") and line.split()[0].islower()]
    assert "key_hash" in columns and "payload" in columns
    assert not [c for c in columns if any(w in c for w in ("body", "address", "subject", "sender", "email"))]


def test_a_store_whose_connection_is_gone_is_unavailable_not_a_crash(tmp_path: Path) -> None:
    """C5 v4: SQLite's own errors (here a closed connection) leave the store as StoreUnavailableError, by class only."""
    store = SqliteStore(tmp_path / "gone.sqlite")
    store.close()
    with pytest.raises(StoreUnavailableError, match=r"^cursor\.get: ProgrammingError$"):
        store.get_cursor(MAILBOX, "inbox")
