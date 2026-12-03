"""The V1 risks of Design v2, section 5.1, that the receiving end touches: one test or more each, through capture,
the Graph fake and the pipeline together. (Cancellation and correction of events, scorecard file versions, parallel
runs and moves belong to C3, C4 and C6; ACCEPTANCE.md lists them.)"""

from graph_fake import FakeGraph, FakeMessage
from mails import raw
from receiving import NOW, receiver

from emh.adapters.graph.client import GraphReader
from emh.adapters.memory import MemoryCursors, MemoryJournal
from emh.inbound.capture import Capture, RunStatus
from emh.inbound.ports import Item

USER = "0f8fad5b-d9cb-469f-a165-70867728950e"
BOX = "OCEAN-IMPORT-HOU01"


def setup(messages: list[bytes], page_size: int = 2):
    graph = FakeGraph(
        folders={
            (USER, "inbox"): [
                FakeMessage(f"AAMkAGI2-{i:03d}", f"CK{i}", "2026-11-30T15:00:00Z", m) for i, m in enumerate(messages)
            ]
        },
        page_size=page_size,
    )
    reader = GraphReader(lambda: "MODEL-TOKEN", transport=graph.transport())
    r = receiver()
    handled: list[str] = []

    def handle(mailbox: str, item: Item) -> None:
        data = reader.mime(USER, item.immutable_id, int(r.config["caps"]["mime_bytes"]))
        assert data is not None
        r.receive(data, mailbox, item.immutable_id, NOW)
        handled.append(item.immutable_id)

    journal, cursors = MemoryJournal(), MemoryCursors()
    return graph, Capture(reader, journal, cursors, {BOX: USER}, handle), r, handled, journal, cursors


def test_v1_mime_equality_two_transport_paths_are_one_work_item() -> None:
    a = raw(received="from relay1.example.com by mx1.kinward-model.example.org")
    b = raw(received="from relay2.example.com by mx2.kinward-model.example.org")
    _, cap, r, _, _, _ = setup([a, b])
    cap.run_round(BOX, "inbox")
    assert len(r.items) == 1 and len(next(iter(r.items.values())).deliveries) == 2


def test_v1_technical_duplicates_the_same_item_twice_is_one_journal_entry() -> None:
    graph, cap, r, handled, journal, _ = setup([raw(), raw(message_id="<m-2@kelmora.example.net>", text="Hello")])
    graph.folders[(USER, "inbox")].append(graph.folders[(USER, "inbox")][0])  # the delta repeats an item
    cap.run_round(BOX, "inbox")
    assert handled == ["AAMkAGI2-000", "AAMkAGI2-001"] and len(journal.entries) == 2 and len(r.items) == 2


def test_v1_content_reprobe_after_a_transient_graph_error_loses_nothing_and_duplicates_nothing() -> None:
    graph, cap, r, handled, journal, _ = setup(
        [raw(message_id=f"<m-{i}@kelmora.example.net>", text=f"Hello {i}") for i in range(4)]
    )
    assert cap.run_page(BOX, "inbox").status is RunStatus.ADVANCED
    graph.faults = ["503"]
    assert cap.run_page(BOX, "inbox").status is RunStatus.STAYED
    assert [x.status for x in cap.run_round(BOX, "inbox")] == [RunStatus.COMPLETE]
    assert handled == [f"AAMkAGI2-{i:03d}" for i in range(4)] and len(journal.entries) == 4 and len(r.items) == 4


def test_v1_delta_cursor_advances_only_after_the_page_and_resyncs_by_name() -> None:
    graph, cap, r, handled, _journal, cursors = setup(
        [raw(message_id=f"<c-{i}@kelmora.example.net>", text=f"Hi {i}") for i in range(3)], page_size=3
    )
    graph.faults = ["", "", "abort"]  # the delta page arrives, the first MIME read works, the second aborts
    result = cap.run_page(BOX, "inbox")
    assert result.status is RunStatus.STAYED and cursors.get(BOX, "inbox") is None and len(handled) == 1
    assert cap.run_page(BOX, "inbox").status is RunStatus.COMPLETE and len(handled) == 3
    graph.expired_tokens.add("3")
    assert cap.run_page(BOX, "inbox").reason == f"resync:{BOX}/inbox:1"
    assert cap.run_page(BOX, "inbox").status is RunStatus.COMPLETE and len(handled) == 3 and len(r.items) == 3


def test_v1_restart_after_partial_failure_resumes_from_the_cursor_with_dedupe() -> None:
    messages = [raw(message_id=f"<p-{i}@kelmora.example.net>", text=f"Hi {i}") for i in range(4)]
    graph, cap, r, handled, journal, cursors = setup(messages)
    cap.run_page(BOX, "inbox")
    graph.faults = ["", "", "timeout"]  # the second page: first item read, the second's MIME times out: a kill mid-page
    assert cap.run_page(BOX, "inbox").status is RunStatus.STAYED
    # a new process: the same journal and cursor store, a fresh capture
    reader = GraphReader(lambda: "MODEL-TOKEN", transport=graph.transport())

    def handle(mailbox: str, item: Item) -> None:
        r.receive(reader.mime(USER, item.immutable_id, 10**7) or b"", mailbox, item.immutable_id, NOW)
        handled.append(item.immutable_id)

    again = Capture(reader, journal, cursors, {BOX: USER}, handle)
    assert again.run_page(BOX, "inbox").status is RunStatus.COMPLETE
    assert sorted(set(handled)) == [f"AAMkAGI2-{i:03d}" for i in range(4)] and len(handled) == 4 and len(r.items) == 4
