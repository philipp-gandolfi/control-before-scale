"""The store's conformance suite (C5 v3, O16): one behavior, both databases.

Every test runs on SQLite here and, in the CI job `sql-server`, on SQL Server with the T-SQL schema of
docs/sql/azure-sql.v1.sql. The tests write keys of their own and assert only on them, so they share one database.
"""

import datetime as dt

import pytest
from effects_support import T0, intended, payload, proposal
from store_support import code, digest, wid

from emh.adapters.sql.store import SqlStore
from emh.domain.enums import Effect
from emh.inbound.ports import Item
from emh.ports.journal import EntryKind, JournalEntry
from emh.ports.store import DuplicateKeyError, Hold, StoreError

LATER = T0 + dt.timedelta(seconds=60)
ALL = {e.value for e in Effect}


def test_a_transaction_commits_whole_or_not_at_all(store: SqlStore) -> None:
    box = code()

    def crashing() -> None:
        with store.transaction():
            store.set_cursor(box, "inbox", "MODEL-1")
            with store.transaction():  # a nested block joins the outer one
                store.crash(box, "inbox", "MODEL-1")
            raise RuntimeError("the item crashed")

    with pytest.raises(RuntimeError):
        crashing()
    assert store.get_cursor(box, "inbox") is None and store.crashes(box, "inbox", "MODEL-1") == 0
    with store.transaction():
        store.set_cursor(box, "inbox", "MODEL-2")
        store.crash(box, "inbox", "MODEL-2")
    assert store.get_cursor(box, "inbox") == "MODEL-2" and store.crashes(box, "inbox", "MODEL-2") == 1


def test_an_action_round_trips_and_a_second_insert_is_a_duplicate(store: SqlStore) -> None:
    row = intended(Effect.CATEGORY_SET, target=code())
    store.insert(row, payload(Effect.CATEGORY_SET))
    got = store.get(row["key_hash"])
    assert got is not None and got.lease_until is None and got.not_before is None
    assert {k: got.row[k] for k in ("key", "key_hash", "canonical_tuple_b64", "key_label", "status", "created_at")} == {
        k: row[k] for k in ("key", "key_hash", "canonical_tuple_b64", "key_label", "status", "created_at")
    }
    with pytest.raises(DuplicateKeyError):
        store.insert(row, payload(Effect.CATEGORY_SET))
    assert store.get(digest()) is None
    found = store.find_label(row["key_label"])
    assert found is not None and found.row["key_hash"] == row["key_hash"]


def test_a_call_moves_only_by_its_conditional_updates(store: SqlStore) -> None:
    row = intended(Effect.CATEGORY_SET, target=code())
    store.insert(row, {})
    k = row["key_hash"]
    assert store.claim(k, fence=1, lease_until=LATER, at=T0)
    assert not store.claim(k, fence=1, lease_until=LATER, at=T0)  # the single winner
    assert store.holds(k, fence=1, until=T0) is Hold.ROOM
    assert store.holds(k, fence=1, until=LATER) is Hold.NO_ROOM and store.holds(k, fence=2, until=T0) is Hold.LOST
    assert store.count_call(k, fence=1, until=T0, at=T0) and not store.count_call(k, fence=1, until=T0, at=T0)
    assert store.release(k, fence=1, not_before=LATER, at=T0)
    held = store.get(k)
    assert held is not None and held.row["status"] == "intended" and held.not_before == LATER
    assert store.claim(k, fence=2, lease_until=LATER, at=T0)
    assert not store.take_over(k, old_fence=2, fence=3, lease_until=LATER, at=T0)  # the lease still runs
    assert store.take_over(k, old_fence=2, fence=3, lease_until=LATER + dt.timedelta(minutes=5), at=LATER + dt.timedelta(1))
    native = digest()
    assert store.finish(k, fence=3, status="published", native_id_hash=native, last_result=None, attempts=0, at=LATER)
    done = store.get(k)
    assert done is not None and done.row["status"] == "published" and done.row["target_native_id_hash"] == native
    assert dt.datetime.fromisoformat(done.row["updated_at"]) == LATER


def test_a_shadow_row_is_promoted_once(store: SqlStore) -> None:
    row = proposal(Effect.DRAFT_CREATE, target=code())  # as the receiving end proposes it: shadow
    store.insert(row, {})
    assert store.promote(row["key_hash"], mode="write", stage=None, payload={"x": 1}, at=T0)
    assert not store.promote(row["key_hash"], mode="write", stage=None, payload={"x": 2}, at=T0)
    got = store.get(row["key_hash"])
    assert got is not None and got.row["status"] == "intended" and got.payload == {"x": 1}


def test_due_rows_come_in_their_order_and_a_frozen_mailbox_holds_its_own(store: SqlStore) -> None:
    target = code()
    first, second = intended(Effect.CATEGORY_SET, target=target), intended(Effect.DRAFT_CREATE, target=target)
    second["created_at"] = (T0 + dt.timedelta(seconds=1)).isoformat()
    for row in (second, first):
        store.insert(row, {})
    mine = {first["key_hash"], second["key_hash"]}
    due = [k for k in store.due(T0 + dt.timedelta(days=1), 100_000, effects=ALL) if k in mine]
    assert due == [first["key_hash"], second["key_hash"]]
    assert not mine & set(store.due(T0 + dt.timedelta(days=1), 100_000, effects=ALL, frozen={target}))
    assert store.due(T0, 10, effects=set()) == []
    before, _ = store.held(effects=ALL, frozen={code()})
    count, oldest = store.held(effects=ALL, frozen={target})
    assert count == before + 2 and oldest is not None and oldest <= T0
    everything, _ = store.held(effects=set())
    assert everything >= 2


def test_work_items_are_kept_and_never_carry_content(store: SqlStore) -> None:
    w = wid()
    store.put_workitem(w, {"state": "open"})
    store.put_workitem(w, {"state": "waiting"})
    assert store.get_workitem(w) == {"state": "waiting"} and store.get_workitem(wid()) is None
    with pytest.raises(ValueError, match="never carries"):
        store.put_workitem(w, {"nested": {"body": "MODEL"}})


def test_the_capture_journal_cursors_and_crashes(store: SqlStore) -> None:
    box = code()
    item = Item(f"AAMk-{box}", "ck-1", "2026-12-07T15:00:00Z")
    assert not store.done(box, item) and store.begin(box, item) and store.begin(box, item)  # begun, not finished
    store.finish_item(box, item)
    assert not store.begin(box, item) and store.done(box, item)
    store.dead_letter(box, "inbox", item, "item_crashed_twice")
    assert [d for d in store.dead_letters() if d[0] == box] == [
        (box, "inbox", f"AAMk-{box}", "2026-12-07T15:00:00Z", "item_crashed_twice")
    ]
    assert store.get_cursor(box, "inbox") is None
    store.set_cursor(box, "inbox", "MODEL-A")
    store.set_cursor(box, "inbox", None)
    assert store.get_cursor(box, "inbox") is None
    store.set_cursor(box, "inbox", "MODEL-B")
    assert store.get_cursor(box, "inbox") == "MODEL-B"
    store.crash(box, "inbox", None)
    store.crash(box, "inbox", None)
    assert store.crashes(box, "inbox", None) == 2 and store.crashes(box, "inbox", "MODEL-B") == 0


def test_graph_values_of_any_length_fit(store: SqlStore) -> None:
    """Graph publishes no maximum for an immutable ID, a change key or a delta link (EM19 G-F79): the keys hold their
    SHA-256 and the columns that hold them are MAX, so a long one neither fails an item nor stops a page."""
    box = code()
    long_item = Item("AAMk-" + "A" * 3000, "CQ-" + "B" * 700, "2026-12-07T15:00:00Z")
    assert store.begin(box, long_item)
    store.finish_item(box, long_item)
    assert store.done(box, long_item) and not store.begin(box, long_item)
    store.dead_letter(box, "inbox", long_item, "item_crashed_twice")
    assert [d[2] for d in store.dead_letters() if d[0] == box] == [long_item.immutable_id]
    link = "https://graph.microsoft.com/v1.0/users/x/mailFolders/inbox/messages/delta?$deltatoken=" + "t" * 5000
    store.set_cursor(box, "inbox", link)
    assert store.get_cursor(box, "inbox") == link
    store.crash(box, "inbox", link)
    assert store.crashes(box, "inbox", link) == 1


def test_a_delta_round_never_moves_back_and_the_database_clock_is_utc(store: SqlStore) -> None:
    box = code()
    store.delta_completed(box, "inbox", T0)
    store.delta_completed(box, "inbox", T0 - dt.timedelta(hours=1))
    assert store.delta_last(box, ("inbox",)) == T0 and store.delta_last(box, ("inbox", "sentitems")) is None
    store.delta_completed(box, "sentitems", T0 - dt.timedelta(minutes=5))
    store.delta_completed(box, "inbox", T0 + dt.timedelta(minutes=5))
    assert store.delta_last(box, ("inbox", "sentitems")) == T0 - dt.timedelta(minutes=5) and store.delta_last(box, ()) is None
    with pytest.raises(store.integrity_errors):
        store.delta_completed("clerk@example.com", "inbox", T0)  # a CHECK: a mailbox is a code
    now = store.database_time()
    assert now.utcoffset() == dt.timedelta(0) and abs(now - dt.datetime.now(dt.UTC)) < dt.timedelta(hours=1)


def test_the_snapshot_in_force_is_replaced_whole(store: SqlStore) -> None:
    store.save_snapshot("fixture", b"MODEL-1", {"rows": 1})
    store.save_snapshot("fixture", b"MODEL-2", {"rows": 2})
    assert store.last_snapshot("fixture") == (b"MODEL-2", {"rows": 2})


def test_the_filing_journal_appends_and_corrects_once(store: SqlStore) -> None:
    w = wid()
    first = store.journal_append(JournalEntry(EntryKind.PROPOSAL, "edocs_attach", T0, workitem_id=w, ref_hash=digest()))
    fix = store.journal_append(JournalEntry(EntryKind.CORRECTION, "edocs_attach", LATER, workitem_id=w, supersedes=first))
    assert [n for n, _ in store.journal_entries(workitem_id=w, job=None, current=False)] == [first, fix]
    current = store.journal_entries(workitem_id=w, job=None, current=True)
    assert [n for n, _ in current] == [fix] and current[0][1].at == LATER
    with pytest.raises(StoreError, match="superseded already"):
        store.journal_append(JournalEntry(EntryKind.CORRECTION, "edocs_attach", LATER, workitem_id=w, supersedes=first))
    with pytest.raises(StoreError):
        store.journal_append(JournalEntry(EntryKind.PROPOSAL, "Not A Code", T0, workitem_id=w))
    job = f"S{int(digest(), 16) % 10**12:012d}"  # a job number no other test uses
    store.journal_append(JournalEntry(EntryKind.KEPT, "kept_in_place", T0, job=job))
    assert [e.code for _, e in store.journal_entries(workitem_id=None, job=job, current=True)] == ["kept_in_place"]
    with pytest.raises(ValueError, match="name a work item or a job"):
        store.journal_entries(workitem_id=None, job=None, current=False)


def test_one_open_fail_open_episode_per_mailbox(store: SqlStore) -> None:
    box = code()
    assert store.open_episode(box, T0) and not store.open_episode(box, LATER)
    assert store.close_episode(box, T0 - dt.timedelta(minutes=1))  # a clock behind: it closes when it opened
    assert not store.close_episode(box, LATER)
    assert store.open_episode(box, LATER) and store.close_episode(box, LATER + dt.timedelta(minutes=2))
    t0, later = T0.isoformat(timespec="microseconds"), LATER.isoformat(timespec="microseconds")
    end = (LATER + dt.timedelta(minutes=2)).isoformat(timespec="microseconds")
    assert store.episodes(box) == [(t0, t0), (later, end)]
    with pytest.raises(store.integrity_errors):
        store.open_episode("clerk@example.com", T0)
