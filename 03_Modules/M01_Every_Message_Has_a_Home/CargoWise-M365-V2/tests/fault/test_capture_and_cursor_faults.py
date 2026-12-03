"""IN2 capture with the Graph read adapter against the Graph fake: pages, cursor, journal, resync, dead letters,
and the fault injection of Engineering Standard v2, section 3 (429, 503, timeout, abort mid-page, rejected delta token,
denied permissions, partial success, a lost response after success)."""

import datetime as dt

import httpx
import pytest
from graph_fake import BASE, FakeGraph, FakeMessage

from emh.adapters.graph.client import GraphReader
from emh.adapters.memory import MemoryCursors, MemoryJournal
from emh.inbound.capture import Capture, RunStatus, freshness_alarms
from emh.inbound.ports import CaptureError, GoneError, Item

USER = "0f8fad5b-d9cb-469f-a165-70867728950e"  # MODEL mailbox GUID
REGISTRY = {"OCEAN-IMPORT-HOU01": USER}
BOX = "OCEAN-IMPORT-HOU01"


def fake(n: int = 5, page_size: int = 2) -> FakeGraph:
    msgs = [FakeMessage(f"AAMkAGI2-{i:03d}", f"CQAAABYAAAA{i}", f"2026-11-30T20:0{i}:00Z") for i in range(n)]
    return FakeGraph(folders={(USER, "inbox"): msgs}, page_size=page_size)


def capture(
    g: FakeGraph, handle=None, journal: MemoryJournal | None = None
) -> tuple[Capture, list[str], MemoryJournal, MemoryCursors]:
    seen: list[str] = []
    j = journal or MemoryJournal()
    c = MemoryCursors()

    def default(_mailbox: str, item: Item) -> None:
        seen.append(item.immutable_id)

    reader = GraphReader(lambda: "MODEL-TOKEN", transport=g.transport())
    return Capture(reader, j, c, REGISTRY, handle or default), seen, j, c


def test_a_round_reads_every_page_and_ends_on_the_delta_link() -> None:
    g = fake(5)
    cap, seen, journal, cursors = capture(g)
    results = cap.run_round(BOX, "inbox")
    assert [r.status for r in results] == [RunStatus.ADVANCED, RunStatus.ADVANCED, RunStatus.COMPLETE]
    assert seen == [f"AAMkAGI2-{i:03d}" for i in range(5)] and all(journal.entries.values())
    assert cursors.get(BOX, "inbox") == f"{BASE}/users/{USER}/mailFolders/inbox/messages/delta?$deltatoken=5"
    assert all(r.method == "GET" and 'IdType="ImmutableId"' in r.headers.get_list("prefer") for r in g.requests)
    assert all(r.headers["authorization"] == "Bearer MODEL-TOKEN" for r in g.requests)
    again = cap.run_round(BOX, "inbox")  # the next round from the delta link: nothing new
    assert [r.status for r in again] == [RunStatus.COMPLETE] and seen == [f"AAMkAGI2-{i:03d}" for i in range(5)]


def test_removed_items_are_skipped_and_nothing_is_deleted() -> None:
    g = fake(2)
    g.folders[(USER, "inbox")][1].removed = True
    cap, seen, _, _ = capture(g)
    result = cap.run_page(BOX, "inbox")
    assert result.status is RunStatus.COMPLETE and (result.handled, result.skipped) == (1, 1) and seen == ["AAMkAGI2-000"]


def test_an_unregistered_mailbox_is_an_alarm() -> None:
    cap, _, _, _ = capture(fake())
    assert cap.run_page("OTHER-MAILBOX", "inbox").reason == "mailbox_not_registered"


@pytest.mark.parametrize(
    ("fault", "status", "reason"),
    [
        ("429", RunStatus.RETRY_AFTER, "throttled"),
        ("503", RunStatus.STAYED, "transient"),
        ("timeout", RunStatus.STAYED, "transient"),
        ("abort", RunStatus.STAYED, "transient"),
        ("lost", RunStatus.STAYED, "transient"),
        ("403", RunStatus.ALARM, "denied"),
        ("404", RunStatus.ALARM, "unknown_source_error"),
        ("bad-json", RunStatus.ALARM, "unknown_source_error"),
        ("bad-shape", RunStatus.ALARM, "unknown_source_error"),
    ],
)
def test_fault_injection_leaves_the_cursor_where_it_was(fault: str, status: RunStatus, reason: str) -> None:
    g = fake(4)
    cap, seen, _, cursors = capture(g)
    assert cap.run_page(BOX, "inbox").status is RunStatus.ADVANCED
    before = cursors.get(BOX, "inbox")
    g.faults = [fault]
    result = cap.run_page(BOX, "inbox")
    assert (result.status, result.reason) == (status, reason)
    assert cursors.get(BOX, "inbox") == before and len(seen) == 2
    if fault == "429":
        assert result.retry_after == 7.0
    assert cap.run_page(BOX, "inbox").status is RunStatus.COMPLETE  # the same page again, then on
    assert seen == [f"AAMkAGI2-{i:03d}" for i in range(4)]


def test_an_unreadable_retry_after_waits_a_minute() -> None:
    g = fake(1)
    g.faults = ["429-bad"]
    cap, _, _, _ = capture(g)
    assert cap.run_page(BOX, "inbox").retry_after == 60.0


def test_a_rejected_delta_token_starts_a_named_resync_with_dedupe() -> None:
    g = fake(3, page_size=5)
    cap, seen, journal, cursors = capture(g)
    assert cap.run_page(BOX, "inbox").status is RunStatus.COMPLETE
    g.expired_tokens.add("3")
    result = cap.run_page(BOX, "inbox")
    assert (result.status, result.reason) == (RunStatus.RESYNC, f"resync:{BOX}/inbox:1")
    assert cursors.get(BOX, "inbox") is None
    full = cap.run_page(BOX, "inbox")  # the full resynchronization reads everything again
    assert full.status is RunStatus.COMPLETE and (full.handled, full.skipped) == (0, 3)
    assert len(seen) == 3 and len(journal.entries) == 3


def test_partial_success_then_a_crash_handles_every_item_exactly_once() -> None:
    """Restart after partial failure (Design 5.1): items before the crash stay finished, the crashed one is retried."""
    g = fake(2, page_size=2)
    calls: list[str] = []
    boom = {"AAMkAGI2-001": 1}

    def handle(_mailbox: str, item: Item) -> None:
        if boom.get(item.immutable_id, 0):
            boom[item.immutable_id] -= 1
            raise RuntimeError("MODEL crash mid-page")
        calls.append(item.immutable_id)

    cap, _, journal, cursors = capture(g, handle)
    first = cap.run_page(BOX, "inbox")
    assert (first.status, first.handled, first.reason) == (RunStatus.STAYED, 1, "item_crashed") and cursors.get(
        BOX, "inbox"
    ) is None
    second = cap.run_page(BOX, "inbox")
    assert (second.status, second.handled, second.skipped) == (RunStatus.COMPLETE, 1, 1)
    assert calls == ["AAMkAGI2-000", "AAMkAGI2-001"] and all(journal.entries.values()) and journal.dead_letters == []


def test_a_poison_item_is_dead_lettered_even_when_its_change_key_changes_between_attempts() -> None:
    """C5 v5 (EM21 G-F80): failures count per message, not per change key. A person who flags or categorizes the
    message between two attempts gives it a new change key; it is still dead-lettered on its second failure, as the
    version read then, and the page goes on. Keyed by the change key, the count restarted and the page never moved."""
    g = fake(2, page_size=2)
    calls: list[tuple[str, str]] = []

    def handle(_mailbox: str, item: Item) -> None:
        calls.append((item.immutable_id, item.change_key))
        if item.immutable_id == "AAMkAGI2-000":
            raise RuntimeError("MODEL poison item")

    cap, _, journal, cursors = capture(g, handle)
    first = cap.run_page(BOX, "inbox")
    assert (first.status, first.reason, first.dead) == (RunStatus.STAYED, "item_crashed", 0)
    g.folders[(USER, "inbox")][0].change_key = "CQAAABYAAAA0-flag"  # flagged in Outlook before the retry
    second = cap.run_page(BOX, "inbox")
    assert (second.status, second.handled, second.dead) == (RunStatus.COMPLETE, 1, 1)
    assert journal.dead_letters == [(BOX, "inbox", "AAMkAGI2-000", "2026-11-30T20:00:00Z", "item_crashed_twice")]
    assert calls == [("AAMkAGI2-000", "CQAAABYAAAA0"), ("AAMkAGI2-000", "CQAAABYAAAA0-flag"), ("AAMkAGI2-001", "CQAAABYAAAA1")]
    assert cursors.get(BOX, "inbox") == f"{BASE}/users/{USER}/mailFolders/inbox/messages/delta?$deltatoken=2"
    # the version read the second time is finished; the memory journal keeps the first version's unfinished entry,
    # which the SQL store's transaction rolls back (tests/store/test_item_transaction.py)
    assert journal.entries[(BOX, "AAMkAGI2-000", "CQAAABYAAAA0-flag")] and journal.entries[(BOX, "AAMkAGI2-001", "CQAAABYAAAA1")]


def test_an_item_that_crashes_twice_is_dead_lettered_and_the_page_goes_on() -> None:
    """C5 v4 (EM20-17): the dead letter is the item, with what a person needs to find it; its page goes on, and the
    cursor never moves past an item that is not finished."""
    g = fake(4, page_size=2)
    calls: list[str] = []

    def handle(_mailbox: str, item: Item) -> None:
        calls.append(item.immutable_id)
        if item.immutable_id == "AAMkAGI2-000":
            raise RuntimeError("MODEL poison item")

    cap, _, journal, cursors = capture(g, handle)
    first = cap.run_page(BOX, "inbox")
    assert (first.status, first.reason, first.dead) == (RunStatus.STAYED, "item_crashed", 0)
    dead = cap.run_page(BOX, "inbox")
    assert (dead.status, dead.handled, dead.dead) == (RunStatus.ADVANCED, 1, 1)
    assert journal.dead_letters == [(BOX, "inbox", "AAMkAGI2-000", "2026-11-30T20:00:00Z", "item_crashed_twice")]
    assert cursors.get(BOX, "inbox") == f"{BASE}/users/{USER}/mailFolders/inbox/messages/delta?$skiptoken=2"
    assert calls == ["AAMkAGI2-000", "AAMkAGI2-000", "AAMkAGI2-001"]
    assert cap.run_page(BOX, "inbox").status is RunStatus.COMPLETE and all(journal.entries.values())
    again = cap.run_page(BOX, "inbox")  # the round is complete: the delta link reads nothing new
    assert again.dead == 0 and calls[-2:] == ["AAMkAGI2-002", "AAMkAGI2-003"]


def test_a_dead_letter_on_the_last_page_moves_to_the_delta_link() -> None:
    g = fake(1)
    cap, _, journal, cursors = capture(g, lambda _m, _i: (_ for _ in ()).throw(RuntimeError("MODEL")))
    cap.run_page(BOX, "inbox")
    last = cap.run_page(BOX, "inbox")
    assert (last.status, last.dead) == (RunStatus.COMPLETE, 1) and len(journal.dead_letters) == 1
    assert cursors.get(BOX, "inbox") == f"{BASE}/users/{USER}/mailFolders/inbox/messages/delta?$deltatoken=1"


def test_run_round_stops_at_the_page_limit() -> None:
    cap, _, _, _ = capture(fake(6))
    assert len(cap.run_round(BOX, "inbox", max_pages=2)) == 2


def test_freshness_is_an_alarm_never_a_zero() -> None:
    now = dt.datetime(2026, 11, 30, 20, 0, tzinfo=dt.UTC)
    registry = {"A-HOU01": "1", "B-HOU01": "2", "C-HOU01": "3"}
    last = {"A-HOU01": now - dt.timedelta(minutes=5), "B-HOU01": now - dt.timedelta(hours=2)}
    assert freshness_alarms(last, registry, now, dt.timedelta(minutes=30)) == ["B-HOU01", "C-HOU01"]


def test_the_reader_never_follows_a_link_outside_graph() -> None:
    g = fake(1)
    reader = GraphReader(lambda: "MODEL-TOKEN", transport=g.transport())
    cursors = MemoryCursors()
    cursors.set(BOX, "inbox", "https://collector.example.com/steal?$skiptoken=0")
    cap = Capture(reader, MemoryJournal(), cursors, REGISTRY, lambda _m, _i: None)
    assert cap.run_page(BOX, "inbox").reason == "unknown_source_error" and g.requests == []
    cursors.set(BOX, "inbox", f"http://graph.microsoft.com/v1.0/users/{USER}/mailFolders/inbox/messages/delta")
    assert cap.run_page(BOX, "inbox").reason == "unknown_source_error" and g.requests == []


def test_a_request_without_immutable_ids_is_refused_before_it_leaves() -> None:
    g = fake(1)
    reader = GraphReader(lambda: "MODEL-TOKEN", transport=g.transport())
    with pytest.raises(Exception, match="immutable"):
        reader._get(f"{BASE}/users/{USER}/messages", [("Authorization", "Bearer MODEL")])
    assert g.requests == []
    reader.close()


def test_mime_is_streamed_within_the_cap() -> None:
    g = fake(1)
    g.folders[(USER, "inbox")][0].mime = b"From: x@kelmora.example.net\r\n\r\nMODEL\r\n"
    reader = GraphReader(lambda: "MODEL-TOKEN", transport=g.transport())
    assert reader.mime(USER, "AAMkAGI2-000", 1000) == b"From: x@kelmora.example.net\r\n\r\nMODEL\r\n"
    assert reader.mime(USER, "AAMkAGI2-000", 10) == b"From: x@kel"  # past the cap: the first 11 bytes, headers only
    assert g.requests[-1].url.path.endswith("/messages/AAMkAGI2-000/$value")
    for fault, kind in (
        ("503", "TransientError"),
        ("timeout", "TransientError"),
        ("abort", "TransientError"),
        ("403", "DeniedError"),
        ("404", "GoneError"),
    ):
        g.faults = [fault]
        with pytest.raises(CaptureError) as exc:
            reader.mime(USER, "AAMkAGI2-000", 1000)
        assert type(exc.value).__name__ == kind


def test_mime_of_an_unknown_message_is_not_found() -> None:
    reader = GraphReader(lambda: "MODEL-TOKEN", transport=fake(1).transport())
    with pytest.raises(GoneError, match="404") as gone:
        reader.mime(USER, "AAMkAGI2-404", 1000)
    assert gone.value.code == "ErrorItemNotFound"  # Graph's code, so capture can tell this 404 from the others


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (
            b'{"error": {"code": "ResourceNotFound", "message": "MODEL: the mailbox of nella@kelmora.example.net"}}',
            "ResourceNotFound",
        ),
        (b"<html>not Graph</html>", "unknown"),
        (b'{"error": {"code": "a code with spaces and an address x@kelmora.example.net"}}', "unknown"),
        (b'{"error": "flat"}', "unknown"),
    ],
)
def test_a_404_keeps_graph_s_error_code_and_nothing_else_of_the_body(body: bytes, code: str) -> None:
    """EM19 G-F75 and R3: only `error.code`, and only when it looks like one; never the message."""
    reader = GraphReader(lambda: "MODEL-TOKEN", transport=httpx.MockTransport(lambda _r: httpx.Response(404, content=body)))
    with pytest.raises(GoneError) as gone:
        reader.mime(USER, "AAMkAGI2-000", 1000)
    assert gone.value.code == code and "kelmora" not in str(gone.value)


def test_mime_timeout_from_the_transport() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("MODEL", request=request)

    reader = GraphReader(lambda: "MODEL-TOKEN", transport=httpx.MockTransport(timeout))
    with pytest.raises(Exception, match="timeout"):
        reader.mime(USER, "x", 10)
