"""The receiving pipeline's state in the SQL store (C5 v3, O28; ADR-019): the six mappings of `Receiver` as tables.

They run on both databases (tests/store/conftest.py). What a restart finds is what the last committed message left;
the tables keep hashes, identifiers and codes, never a text or a Message-ID in clear, and they only grow.
"""

import datetime as dt
import json

import pytest
from filing_support import item as valid_item
from hypothesis import given
from hypothesis import strategies as st
from store_support import code, digest, wid

from emh.adapters.sql import state
from emh.adapters.sql.state import StateGrowsOnlyError, decode_lines, encode_lines, receiving_state
from emh.adapters.sql.store import SqlStore
from emh.domain.enums import IdentityKind
from emh.inbound.identity import Entry, KnownDeliveries, sha256
from emh.inbound.threads import ThreadEntry, ThreadMemory

AT = "2026-11-30T09:00:00-06:00"


@given(st.lists(st.integers(min_value=0, max_value=400), unique=True).map(sorted))
def test_line_numbers_round_trip_as_ranges(lines: list[int]) -> None:
    text = encode_lines(tuple(lines))
    assert text is not None and decode_lines(text) == tuple(lines)


def test_no_lines_and_the_whole_text_stay_apart() -> None:
    assert encode_lines(None) is None and decode_lines(None) is None
    assert encode_lines(()) == "" and decode_lines("") == ()
    assert encode_lines((0, 1, 2, 5, 7, 8)) == "0-2,5,7-8"


def test_values_read_back_from_azure_sql_take_the_same_form() -> None:
    received = dt.datetime(2026, 11, 30, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))
    assert state._iso(received) == AT and state._iso(AT) == AT  # DATETIMEOFFSET or SQLite's text
    assert state._day(dt.date(2026, 11, 30)) == state._day("2026-11-30") == dt.date(2026, 11, 30)


def test_the_registry_finds_its_entries_again_after_a_restart(store: SqlStore) -> None:
    reg = receiving_state(store).registry
    box, other, mid = code(), code(), f"<{digest()[:16]}@kelmora.example.net>"
    fp = digest()
    first = reg.register(mid, fp, box, digest(), AT)
    again = receiving_state(store).registry.register(mid, fp, other, digest(), AT)  # a new process, the same store
    assert first.new_item and not again.new_item and again.new_delivery
    assert again.entry.workitem_id == first.entry.workitem_id and [d[0] for d in again.entry.deliveries] == [box, other]
    same = receiving_state(store).registry.register(mid, fp, other, again.entry.deliveries[1][1], AT)
    assert not same.new_item and not same.new_delivery
    value = sha256(mid)  # the Message-ID is normalized already
    assert value in reg.by_value and len(reg.by_value) >= 1
    (entry,) = reg.by_value[value]
    assert entry.kind is IdentityKind.INTERNET_MESSAGE_ID and entry.fingerprint == fp and entry.deliveries[0][2] == AT


def test_a_collision_gives_both_entries_one_collision_id(store: SqlStore) -> None:
    reg = receiving_state(store).registry
    mid = f"<{digest()[:16]}@kelmora.example.net>"
    one = reg.register(mid, digest(), code(), digest(), AT)
    two = receiving_state(store).registry.register(mid, digest(), code(), digest(), AT)
    assert two.new_item and two.collision_with == (one.entry.workitem_id,)
    entries = receiving_state(store).registry.by_value[one.entry.value_hash]
    assert [e.workitem_id for e in entries] == [one.entry.workitem_id, two.entry.workitem_id]
    assert {e.collision_id for e in entries} == {two.entry.collision_id} and two.entry.collision_id is not None


def test_the_identity_table_only_grows(store: SqlStore) -> None:
    table = state.IdentityTable(store)
    value, w = digest(), wid()
    entry = Entry(w, IdentityKind.FINGERPRINT, value, value, None, [(code(), digest(), AT)])
    table[value] = [entry]
    with pytest.raises(KeyError):
        table[digest()]
    with pytest.raises(StateGrowsOnlyError):
        table[value] = []  # an entry is never removed
    with pytest.raises(StateGrowsOnlyError):
        table[value] = [Entry(wid(), IdentityKind.FINGERPRINT, value, value, None, [(code(), digest(), AT)])]
    with pytest.raises(StateGrowsOnlyError):
        table[value] = [Entry(w, IdentityKind.FINGERPRINT, value, value, None, [(code(), digest(), AT)])]
    with pytest.raises(ValueError, match="its own identity value"):
        table[digest()] = [entry]
    with pytest.raises(StateGrowsOnlyError):
        del table[value]
    assert value in list(table)


def test_known_deliveries_keep_the_first_work_item(store: SqlStore) -> None:
    known = receiving_state(store).known
    quote, files = "Please find attached the commercial invoice " * 3, [digest()]
    first, second = wid(), wid()
    known.add(first, quote, files)
    KnownDeliveries(state.KnownTable(store)).add(second, quote, files)
    assert receiving_state(store).known.link(quote, files, 20).workitem_id == first
    table = state.KnownTable(store)
    key = KnownDeliveries.key(" ".join(quote.casefold().split()), files)
    assert table[key] == first and key in list(table) and len(table) >= 1
    table[key] = second  # a plain mapping: the receiver itself never replaces one
    assert table[key] == second
    with pytest.raises(StateGrowsOnlyError):
        del table[key]


def test_a_thread_entry_keeps_no_text_and_no_message_id(store: SqlStore) -> None:
    threads = receiving_state(store).threads
    mid = f"<{digest()[:16]}@kinward-model.example.org>"
    box, iid = code(), f"AAMk-{digest()[:20]}"
    text = "We need the commercial invoice for S900000010."
    threads.add(mid, ThreadEntry(text, "S900000010", wid(), "staff:0a1b2c3d4e5f6071", True, box, iid))
    threads.add(f"<{digest()[:16]}@kelmora.example.net>", ThreadEntry("Here it is.", None, wid(), None, False, box, iid, (0,)))
    stored = state.ThreadTable(store)[sha256(mid)]
    assert stored.text is None and stored.text_sha256 == sha256(text) and stored.lines is None
    assert (stored.mailbox, stored.immutable_id, stored.job, stored.ours) == (box, iid, "S900000010", True)
    rows = store._execute("SELECT * FROM thread_entry", ()).rows
    assert not any(mid in json.dumps(r, default=str) or text in json.dumps(r, default=str) for r in rows)
    seen: list[ThreadEntry] = []

    def read_again(entry: ThreadEntry) -> str:
        seen.append(entry)
        return text

    again = ThreadMemory(state.ThreadTable(store), texts=read_again)
    view = again.view(mid, [])
    assert view.texts == (text,) and view.parent_job == "S900000010" and seen == [stored]
    gone = ThreadMemory(state.ThreadTable(store), texts=lambda _e: None).view(mid, [])
    assert gone.texts == () and gone.unknown_ids == (mid,)  # a text out of reach counts as unknown (ADR-019)
    assert sha256(mid) in list(state.ThreadTable(store)) and len(state.ThreadTable(store)) >= 2
    blank = ThreadEntry(None, None, None, None, False, None, None, None, None)
    state.ThreadTable(store)[digest()] = blank  # no locator and no hash: it can never be read again
    assert ThreadMemory(state.ThreadTable(store)).view(None, []).texts == ()


def test_work_items_come_back_in_the_order_they_arrived(store: SqlStore) -> None:
    items = receiving_state(store).items
    first, second = valid_item(digest()), valid_item(digest())
    items[second.workitem_id] = second
    items[first.workitem_id] = first
    items[second.workitem_id] = second.evolve({"not_yet_resets": 1})  # an update keeps its place
    order = [k for k in state.WorkItemTable(store) if k in (first.workitem_id, second.workitem_id)]
    assert order == [second.workitem_id, first.workitem_id] and len(state.WorkItemTable(store)) >= 2
    assert state.WorkItemTable(store)[second.workitem_id].not_yet_resets == 1
    with pytest.raises(ValueError, match="its own ID"):
        items[wid()] = first
    with pytest.raises(KeyError):
        items[wid()]


def test_draft_counts_and_open_requests(store: SqlStore) -> None:
    s = receiving_state(store)
    day = (digest(), dt.date(2026, 11, 30))
    assert s.draft_counts.get(day, 0) == 0
    s.draft_counts[day] = 1
    s.draft_counts[day] = s.draft_counts[day] + 1
    assert receiving_state(store).draft_counts[day] == 2 and day in list(state.DraftCountTable(store))
    w = wid()
    s.requests[w] = "commercial_invoice"
    assert receiving_state(store).requests.get(w) == "commercial_invoice" and receiving_state(store).requests.get(wid()) is None
    assert w in list(state.RequestTable(store)) and len(state.RequestTable(store)) >= 1 and len(state.DraftCountTable(store)) >= 1
    with pytest.raises(store.integrity_errors):
        s.requests[wid()] = "Not A Code"


def test_a_day_comes_back_as_a_date_from_either_driver() -> None:
    """EM19, uncertain point 4: a DATE column may come back as a date, a datetime at midnight or text."""
    from emh.adapters.sql.state import _day

    day = dt.date(2026, 11, 30)
    assert _day(day) == _day(dt.datetime(2026, 11, 30, 0, 0)) == _day("2026-11-30") == day  # noqa: DTZ001
    assert type(_day(dt.datetime(2026, 11, 30, 0, 0))) is dt.date  # noqa: DTZ001
