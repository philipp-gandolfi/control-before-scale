"""ADR-019: the store keeps no text, so an earlier message of a thread is read again from its mailbox when a reply
needs it. The text read again must be the one V2 counted then; a message that is gone, past the cap, changed, or that
names no place counts like a message V2 never saw, and a reply that quotes it goes to a person."""

import dataclasses
from collections.abc import Iterator
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from mails import raw
from receiving import BOX, NOW, receiver

from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.state import StateGrowsOnlyError, ThreadTable, receiving_state
from emh.domain.enums import ReviewReason
from emh.inbound import mime, separate
from emh.inbound.identity import fingerprint, sha256
from emh.inbound.mime import Caps
from emh.inbound.pipeline import Receiver
from emh.inbound.threads import ThreadEntry

REQUEST = raw(
    text="Please send the commercial invoice for S900000010.",
    subject="S900000010 commercial invoice",
    sender="jd@kinward-model.example.org",
    message_id="<rq-9@kinward-model.example.org>",
    auth=None,
)
REPLY = raw(
    text="Attached.\n\nOn Mon, Nov 30, 2026 at 9:00 AM Desk wrote:\n> Please send the commercial invoice for S900000010.",
    subject="Re: S900000010 commercial invoice",
    message_id="<rp-9@kelmora.example.net>",
    in_reply_to="<rq-9@kinward-model.example.org>",
    references="<rq-9@kinward-model.example.org>",
    attachments=[("commercial_invoice.pdf", "application/pdf", b"MODEL")],
)


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


def _answer(store: SqliteStore, mailbox: dict[tuple[str, str], bytes]) -> set[ReviewReason]:
    """Our request, sent from a receiver with this mailbox; then the client's reply, after a restart."""
    receiver(state=receiving_state(store), mail=lambda b, i: mailbox.get((b, i))).sent(
        REQUEST, BOX, "AAMk-RQ", request_type="commercial_invoice"
    )
    out = receiver(state=receiving_state(store), mail=lambda b, i: mailbox.get((b, i))).receive(REPLY, BOX, "AAMk-RP", NOW)
    return set(out.review_reasons)


def test_an_earlier_text_read_again_from_its_mailbox_counts(store: SqliteStore) -> None:
    assert ReviewReason.ARCHIVED_THREAD_REFERENCE not in _answer(store, {(BOX, "AAMk-RQ"): REQUEST})
    entry = ThreadTable(store)[sha256("<rq-9@kinward-model.example.org>")]
    assert entry.text is None and (entry.mailbox, entry.immutable_id, entry.lines) == (BOX, "AAMk-RQ", None)


@pytest.mark.parametrize(
    "mailbox",
    [
        {},  # deleted, or moved out of reach
        {(BOX, "AAMk-RQ"): REQUEST.replace(b"commercial invoice for", b"packing list for")},  # not the text V2 counted
    ],
    ids=["gone", "changed"],
)
def test_an_earlier_text_out_of_reach_sends_the_reply_to_a_person(
    store: SqliteStore, mailbox: dict[tuple[str, str], bytes]
) -> None:
    assert ReviewReason.ARCHIVED_THREAD_REFERENCE in _answer(store, mailbox)


def test_a_received_text_is_found_again_by_its_lines(store: SqliteStore) -> None:
    first = raw(
        text="Where is S900000010?\nThe vessel left on Monday.\n\nBest regards,\nNella", message_id="<q-1@kelmora.example.net>"
    )
    mailbox = {(BOX, "AAMk-Q1"): first}
    receiver(state=receiving_state(store), mail=lambda b, i: mailbox.get((b, i))).receive(first, BOX, "AAMk-Q1", NOW)
    entry = ThreadTable(store)[sha256("<q-1@kelmora.example.net>")]
    r = receiver(state=receiving_state(store), mail=lambda b, i: mailbox.get((b, i)))
    assert entry.lines == (0, 1, 2) and r._reread(entry) == "Where is S900000010?\nThe vessel left on Monday."
    assert r._reread(ThreadEntry(None, None, None, None, False, BOX, "AAMk-Q1", (0, 99), entry.text_sha256)) is None
    assert r._reread(ThreadEntry(None, None, None, None, False, None, None, (0,), entry.text_sha256)) is None
    assert r._reread(ThreadEntry(None, None, None, None, False, BOX, "AAMk-Q1", (0,), None)) is None
    assert receiver()._reread(entry) is None  # a receiver without a mailbox reads nothing again


@given(
    st.lists(
        st.sampled_from(["Where is S900000010?", "", "  ", "> quoted line", "Thanks!", "-- ", "Nella", "Best regards,"]),
        max_size=12,
    )
)
def test_the_lines_of_the_new_part_give_the_new_part_again(rows: list[str]) -> None:
    markers = receiver().markers
    text = "\n".join(rows)
    parts = separate.split(text, markers)
    assert separate.select(text, parts.new_lines) == parts.new
    assert separate.select(text, (len(text.splitlines()),)) is None and separate.select(text, (-1,)) is None


def _capped(**kwargs: object) -> Receiver:
    """A receiver whose byte cap a test message can pass."""
    r = receiver(**kwargs)  # type: ignore[arg-type]
    r.config["caps"]["mime_bytes"] = 2000  # type: ignore[index]
    return r


BIG = raw(text="Where is S900000010? " + "x" * 3000, message_id="<big-1@kelmora.example.net>")
BIG_REPLY = raw(
    text="Any news?\n\nOn Mon, Nov 30, 2026 at 9:00 AM Nella wrote:\n> Where is S900000010?",
    subject="Re: Status S900000010",
    message_id="<big-2@kelmora.example.net>",
    in_reply_to="<big-1@kelmora.example.net>",
    references="<big-1@kelmora.example.net>",
)


def test_a_message_past_the_cap_is_never_a_text_v2_knows(store: SqliteStore) -> None:
    """EM19 G-F71: V2 read nothing of it past its headers, so a reply that quotes it goes to a person, in memory and
    in the store alike, and it gives the reply no job."""
    mailbox = {(BOX, "AAMk-B1"): BIG}
    first = _capped(state=receiving_state(store), mail=lambda b, i: mailbox.get((b, i))).receive(BIG, BOX, "AAMk-B1", NOW)
    assert ReviewReason.CAP_EXCEEDED in first.review_reasons
    assert sha256("<big-1@kelmora.example.net>") not in ThreadTable(store)
    out = _capped(state=receiving_state(store), mail=lambda b, i: mailbox.get((b, i))).receive(BIG_REPLY, BOX, "AAMk-B2", NOW)
    assert ReviewReason.ARCHIVED_THREAD_REFERENCE in out.review_reasons
    memory = _capped()
    memory.receive(BIG, BOX, "AAMk-B1", NOW)
    assert dict(memory.threads.entries) == {}
    assert ReviewReason.ARCHIVED_THREAD_REFERENCE in memory.receive(BIG_REPLY, BOX, "AAMk-B2", NOW).review_reasons
    grown = ThreadEntry(None, None, None, None, True, BOX, "AAMk-B1", None, sha256(""))  # past the cap since
    assert _capped(mail=lambda _b, _i: BIG)._reread(grown) is None


def test_an_oversized_message_has_one_fingerprint_whatever_its_transport_headers() -> None:
    """EM19 G-F72: two deliveries of one message past the cap differ in their Received lines, not in their identity."""
    caps = Caps(2000, 100)
    one = raw(text="x" * 3000, message_id=None, received="from a.example.net by mx1.kinward-model.example.org")
    two = raw(text="x" * 3000, message_id=None, received="from b.example.net by mx2.kinward-model.example.org")
    parsed = [mime.parse(m, caps, hash_attachments=True) for m in (one, two)]
    assert all(p.cap_exceeded and p.body_bytes == mime.BODY_NOT_READ for p in parsed)
    assert fingerprint(parsed[0]) == fingerprint(parsed[1])


def test_a_collision_keeps_the_first_message_s_thread_entry(store: SqliteStore) -> None:
    """EM19 G-F74: a second message with the same Message-ID is a collision; the thread keeps the first one's locator,
    in memory and in the store, and the table refuses to replace an entry."""
    one = raw(text="Where is S900000010? Thanks", message_id="<a-1@kelmora.example.net>")
    two = raw(text="Another text, same ID", subject="Other", message_id="<a-1@kelmora.example.net>")
    mailbox = {(BOX, "AAMk-1"): one, (BOX, "AAMk-7"): two}
    outcomes = [
        receiver(state=receiving_state(store), mail=lambda b, i: mailbox.get((b, i))).receive(m, BOX, iid, NOW)
        for m, iid in ((one, "AAMk-1"), (two, "AAMk-7"))
    ]
    assert ReviewReason.IDENTITY_COLLISION in outcomes[1].review_reasons
    key = sha256("<a-1@kelmora.example.net>")
    entry = ThreadTable(store)[key]
    assert (entry.immutable_id, entry.workitem_id) == ("AAMk-1", outcomes[0].workitem.workitem_id)
    memory = receiver()
    for m, iid in ((one, "AAMk-1"), (two, "AAMk-7")):
        memory.receive(m, BOX, iid, NOW)
    assert memory.threads.entries[key].immutable_id == "AAMk-1"
    ThreadTable(store)[key] = entry  # the same entry again changes nothing
    with pytest.raises(StateGrowsOnlyError, match="never replaced"):
        ThreadTable(store)[key] = dataclasses.replace(entry, immutable_id="AAMk-9")
    with pytest.raises(TypeError, match="no default"):
        ThreadTable(store).setdefault(key)


def test_an_earlier_message_out_of_reach_gives_no_job_no_work_item_and_no_owner(store: SqliteStore) -> None:
    """EM19 G-F76: it counts like a message V2 never saw, all of it: not only its text."""
    sent = {(BOX, "AAMk-RQ"): REQUEST}
    receiver(state=receiving_state(store), mail=lambda b, i: sent.get((b, i))).sent(
        REQUEST, BOX, "AAMk-RQ", request_type="commercial_invoice"
    )
    readable = receiver(state=receiving_state(store), mail=lambda b, i: sent.get((b, i)))
    seen = readable.threads.view("<rq-9@kinward-model.example.org>", ["<rq-9@kinward-model.example.org>"])
    assert seen.parent_job == "S900000010" and seen.parent_workitem_id is not None and seen.unknown_ids == ()
    gone = receiver(state=receiving_state(store), mail=lambda _b, _i: None)
    view = gone.threads.view("<rq-9@kinward-model.example.org>", ["<rq-9@kinward-model.example.org>"])
    assert (view.texts, view.parent_job, view.parent_workitem_id, view.owner_ref) == ((), None, None, None)
    assert len(view.unknown_ids) == 1


def test_an_earlier_message_with_more_parts_than_the_cap_is_out_of_reach() -> None:
    """The cap counts parts too: a text read again from such a message is not one V2 counted whole."""
    many = raw(text="Where is S900000010?", attachments=[(f"p{i}.pdf", "application/pdf", b"MODEL") for i in range(5)])
    r = receiver(mail=lambda _b, _i: many)
    r.config["caps"]["parts"] = 3  # type: ignore[index]
    entry = ThreadEntry(None, None, None, None, True, BOX, "AAMk-P1", None, sha256("Where is S900000010?\n"))
    assert mime.parse(many, r.caps).cap_exceeded and r._reread(entry) is None
