"""The page worker's parts (C5 v3, emh.app.worker): the receiving configuration from one folder, an earlier text read
again from its mailbox, and one item through the pipeline with its draft proposal as a shadow row of the outbox."""

import datetime as dt
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from app_support import FakeAlarms
from mails import raw
from measure_support import in_review
from receiving import BOX, ROOT, readmodel

from emh.adapters.sql.sqlite import SqliteFilingJournal, SqliteStore
from emh.adapters.sql.state import WorkItemTable, receiving_state
from emh.app import worker
from emh.app.handlers import ReadModelAge
from emh.domain.enums import Mode
from emh.domain.errors import DomainError
from emh.effects.outbox import Admission
from emh.inbound.pipeline import Receiver
from emh.inbound.ports import GoneError, Item, Page, UnknownSourceError

USER = "7f3c2b1a-0d4e-4f5a-8b6c-1d2e3f4a5b6c"
NOW = dt.datetime(2026, 11, 30, 15, 5, tzinfo=dt.UTC)
SOURCES = {
    "receiving.yaml": "config/examples/receiving-hou01.yaml",
    "config.yaml": "config/examples/pilot-hou01.yaml",
    "template.yaml": "config/examples/templates/ocean-import-clerk.v3.yaml",
    "intent-rules.yaml": "config/rules/intent-model.v1.yaml",
    "quote-markers.yaml": "config/examples/quote-markers.yaml",
    "confusables.txt": "data/unicode/18.0.0/confusables.txt",
    "filing-matrix.yaml": "config/examples/filing-matrix.yaml",
}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for name, source in SOURCES.items():
        shutil.copyfile(ROOT / source, tmp_path / name)
    return tmp_path


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


class Reader:
    def __init__(self, answer: bytes | Exception | None) -> None:
        self.answer = answer

    def delta_page(self, _mailbox: str, _folder: str, _link: str | None) -> Page:
        return Page((), None, None)

    def mime(self, _mailbox: str, _immutable_id: str, _max_bytes: int) -> bytes | None:
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_the_configuration_comes_from_one_folder_and_is_checked(folder: Path) -> None:
    conf = worker.Configuration.load(folder)
    assert conf.config["mailboxes"][0]["code"] == BOX and conf.markers.active()
    (folder / "confusables.txt").unlink()
    (folder / "template.yaml").unlink()
    with pytest.raises(worker.ConfigurationError, match=r"lacks template\.yaml, confusables\.txt"):
        worker.Configuration.load(folder)
    shutil.copyfile(ROOT / SOURCES["confusables.txt"], folder / "confusables.txt")
    shutil.copyfile(ROOT / SOURCES["template.yaml"], folder / "template.yaml")
    (folder / "config.yaml").write_text("schema_version: config.v1\n", encoding="utf-8")
    with pytest.raises(worker.ConfigurationError, match=r"config\.yaml breaks config\.v1"):
        worker.Configuration.load(folder)


def test_an_earlier_text_is_read_again_unless_it_is_gone() -> None:
    assert worker.mail_source(Reader(b"MIME"), {BOX: USER}, 100)(BOX, "AAMk-1") == b"MIME"
    assert worker.mail_source(Reader(b"MIME"), {BOX: USER}, 100)("OTHER-HOU01", "AAMk-1") is None
    assert worker.mail_source(Reader(GoneError("ErrorItemNotFound")), {BOX: USER}, 100)(BOX, "AAMk-1") is None
    assert worker.mail_source(Reader(GoneError("ResourceNotFound")), {BOX: USER}, 100)(BOX, "AAMk-1") is None


class Mailbox:
    """A reader that answers by immutable ID, and counts every MIME it is asked for."""

    def __init__(self, mails: dict[str, bytes]) -> None:
        self.mails = mails
        self.asked: list[str] = []

    def delta_page(self, _mailbox: str, _folder: str, _link: str | None) -> Page:
        return Page((), None, None)

    def mime(self, _mailbox: str, immutable_id: str, _max_bytes: int) -> bytes | None:
        self.asked.append(immutable_id)
        return self.mails.get(immutable_id)


def _steps(
    folder: Path, store: SqliteStore, reader: Reader | Mailbox, source: worker.Mail | None = None
) -> Callable[[str, Item], Callable[[], None]]:
    conf = worker.Configuration.load(folder)
    model = readmodel(NOW)

    def build(mail: worker.Mail) -> Receiver:
        return worker.build_receiver(conf, model, receiving_state(store), mail=mail, clock=lambda: NOW)

    admission = Admission(Mode.SHADOW, frozenset(), frozenset())
    return worker.item_steps(
        receiver=build,
        source=source or (lambda _b, _i: None),
        reader=reader,
        registry={BOX: USER},
        store=store,
        admission=admission,
        clock=lambda: NOW,
    )


def test_an_item_goes_through_the_pipeline_and_its_draft_stays_shadow(folder: Path, store: SqliteStore) -> None:
    step = _steps(folder, store, Reader(raw()))(BOX, Item("AAMk-1", "ck-1", "2026-11-30T15:00:00Z"))
    assert len(WorkItemTable(store)) == 0  # prepare reads; nothing is decided before the step
    with store.transaction():
        step()
    (item,) = WorkItemTable(store).values()
    (row,) = store._db.execute("SELECT status, mode, effect, payload FROM action").fetchall()
    assert row == ("shadow", "shadow", "draft.create", '{"language":"en","text_id":"status.v1"}') and item.job == "S900000010"


def test_a_message_gone_before_its_mime_is_read_is_capture_s_to_decide(folder: Path, store: SqliteStore) -> None:
    with pytest.raises(GoneError) as gone:
        _steps(folder, store, Reader(GoneError("ErrorItemNotFound")))(BOX, Item("AAMk-1", "ck-1", "2026-11-30T15:00:00Z"))
    assert gone.value.code == "ErrorItemNotFound" and len(WorkItemTable(store)) == 0
    with pytest.raises(UnknownSourceError, match="no MIME"):
        _steps(folder, store, Reader(None))(BOX, Item("AAMk-2", "ck-1", "2026-11-30T15:00:00Z"))


def test_an_item_without_a_draft_leaves_no_row(folder: Path, store: SqliteStore) -> None:
    message = raw(text="Any update?", subject="Shipment", message_id="<n-1@kelmora.example.net>")  # no job: no draft
    _steps(folder, store, Reader(message))(BOX, Item("AAMk-3", "ck-1", "2026-11-30T15:00:00Z"))()
    (item,) = WorkItemTable(store).values()
    assert item.job is None and store._db.execute("SELECT count(*) FROM action").fetchone() == (0,)


FIRST = raw(text="Where is S900000010?\nThe vessel left on Monday.", message_id="<w-1@kelmora.example.net>")
REPLY = raw(
    text="Any news?\n\nOn Mon, Nov 30, 2026 at 9:00 AM Nella wrote:\n> Where is S900000010?\n> The vessel left on Monday.",
    subject="Re: Status S900000010",
    message_id="<w-2@kelmora.example.net>",
    in_reply_to="<w-1@kelmora.example.net>",
    references="<w-1@kelmora.example.net>",
)


def test_the_earlier_texts_are_read_before_the_transaction_and_never_inside_it(folder: Path, store: SqliteStore) -> None:
    """EM19 G-F73: no Graph read while the item's transaction holds its locks."""
    mailbox = Mailbox({"AAMk-W1": FIRST, "AAMk-W2": REPLY})
    prepare = _steps(folder, store, mailbox, worker.mail_source(mailbox, {BOX: USER}, 157_286_400))
    with store.transaction():
        prepare(BOX, Item("AAMk-W1", "ck-1", "2026-11-30T15:00:00Z"))()
    step = prepare(BOX, Item("AAMk-W2", "ck-1", "2026-11-30T15:02:00Z"))
    assert mailbox.asked == ["AAMk-W1", "AAMk-W2", "AAMk-W1"]  # the first item, the reply, and the reply's parent
    with store.transaction():
        step()
    assert mailbox.asked == ["AAMk-W1", "AAMk-W2", "AAMk-W1"]  # nothing more inside the transaction
    first, reply = WorkItemTable(store).values()
    assert reply.review is None or reply.review.reason != "archived_thread_reference"
    assert reply.owner == first.owner  # the thread's owner, found through the text read before


def test_a_sealed_prefetch_reads_nothing_more() -> None:
    asked: list[str] = []
    texts = worker.Prefetched(lambda _b, i: asked.append(i) or b"MIME")
    assert texts(BOX, "AAMk-1") == b"MIME" and texts(BOX, "AAMk-1") == b"MIME" and asked == ["AAMk-1"]
    texts.sealed = True
    assert texts(BOX, "AAMk-2") is None and asked == ["AAMk-1"] and len(texts) == 1


def test_the_manifest_names_every_file_and_one_digest(folder: Path) -> None:
    files = worker.manifest(folder)
    assert set(files) == {*worker.FILES, "*"} and all(len(v) == 64 for v in files.values())
    assert worker.Configuration.load(folder).digest == files["*"]
    (folder / "quote-markers.yaml").write_text((folder / "quote-markers.yaml").read_text(encoding="utf-8") + "\n", "utf-8")
    assert worker.manifest(folder)["*"] != files["*"]  # one byte changes the digest the change record names
    (folder / "receiving.yaml").unlink()
    with pytest.raises(worker.ConfigurationError, match=r"lacks receiving\.yaml"):
        worker.manifest(folder)


def test_the_read_model_age_comes_from_the_control_document(folder: Path, store: SqliteStore) -> None:
    conf = worker.Configuration.load(folder)
    assert worker.readmodel_age(store, conf) == ReadModelAge(None, dt.timedelta(minutes=60))
    control = {"exported_at": "2026-11-30T08:00:00-00:00", "row_counts": {"jobs": 0, "organizations": 0}, "sha256": "0" * 64}
    store.save_snapshot("production", b"{}", control)
    age = worker.readmodel_age(store, conf)
    assert age.exported == dt.datetime(2026, 11, 30, 14, 0, tzinfo=dt.UTC)  # -00:00 is branch time, Houston (U16)


# ---------------------------------------------------------------- C6 v1: IN8 in the item's transaction (O30)


@pytest.fixture
def desk(folder: Path) -> Path:
    """The pilot's own template, so its mailbox is a desk: config.v1 names ocean-import-clerk@5."""
    shutil.copyfile(ROOT / "config/examples/templates/ocean-import-clerk.v5.yaml", folder / "template.yaml")
    return folder


def _filing_steps(
    folder: Path, store: SqliteStore, reader: Reader | Mailbox, **kw: Any
) -> Callable[[str, Item], Callable[[], None]]:
    conf = worker.Configuration.load(folder)
    model = readmodel(NOW)
    admission = Admission(Mode.SHADOW, frozenset(), frozenset())

    def build(mail: worker.Mail) -> Receiver:
        return worker.build_receiver(conf, model, receiving_state(store), mail=mail, clock=lambda: NOW)

    return worker.item_steps(
        receiver=build,
        source=lambda _b, _i: None,
        reader=reader,
        registry={BOX: USER},
        store=store,
        admission=admission,
        clock=lambda: NOW,
        file=worker.filer(conf, model, store, admission=admission, alarms=FakeAlarms(), clock=lambda: NOW, **kw),
    )


def _effects(store: SqliteStore) -> list[tuple[str, str, str]]:
    return store._db.execute("SELECT effect, status, business_id FROM action ORDER BY effect, business_id").fetchall()


def test_a_received_item_is_filed_in_its_transaction_and_every_row_stays_shadow(desk: Path, store: SqliteStore) -> None:
    prepare = _filing_steps(desk, store, Reader(FIRST))
    with store.transaction():
        prepare(BOX, Item("AAMk-F1", "ck-1", "2026-11-30T15:00:00Z"))()
    (item,) = WorkItemTable(store).values()
    effects = _effects(store)
    assert {e for e, _, _ in effects} == {"draft.create", "edocs.attach", "folder.move"}
    assert {s for _, s, _ in effects} == {"shadow"}  # report and shadow: nothing leaves (Design 5.10)
    assert (f"workitem:{item.workitem_id}|filing:1") in {b for _, _, b in effects}
    journal = SqliteFilingJournal(store).entries(workitem_id=item.workitem_id)
    assert {(e.kind.value, e.code) for _, e in journal} == {("proposal", "edocs_attach"), ("proposal", "folder_move")}
    with store.transaction():  # the same message seen again in its mailbox, changed by a person: not filed again
        prepare(BOX, Item("AAMk-F1", "ck-2", "2026-11-30T15:00:00Z"))()
    assert _effects(store) == effects and len(SqliteFilingJournal(store).entries(workitem_id=item.workitem_id)) == len(journal)


def test_a_second_copy_in_one_mailbox_takes_the_next_filing_number(desk: Path, store: SqliteStore) -> None:
    prepare = _filing_steps(desk, store, Mailbox({"AAMk-F1": FIRST, "AAMk-F2": FIRST}))
    for immutable in ("AAMk-F1", "AAMk-F2"):
        with store.transaction():
            prepare(BOX, Item(immutable, "ck-1", "2026-11-30T15:00:00Z"))()
    (item,) = WorkItemTable(store).values()
    moves = [b for e, _, b in _effects(store) if e == "folder.move"]
    assert moves == [f"workitem:{item.workitem_id}|filing:1", f"workitem:{item.workitem_id}|filing:2"]


def test_a_filing_number_another_move_holds_is_skipped_and_a_search_that_finds_none_fails(desk: Path, store: SqliteStore) -> None:
    """EM16 G-F59: a number whose key holds another move is never reused and never dropped; the next one is taken."""
    conf, model = worker.Configuration.load(desk), readmodel(NOW)
    admission = Admission(Mode.SHADOW, frozenset(), frozenset())
    receiver = worker.build_receiver(conf, model, receiving_state(store), mail=lambda _b, _i: None, clock=lambda: NOW)
    outcome = receiver.receive(FIRST, BOX, "AAMk-F1", NOW)
    file = worker.filer(conf, model, store, admission=admission, alarms=FakeAlarms(), clock=lambda: NOW)
    file(outcome, BOX, "AAMk-F1")
    first = f"workitem:{outcome.workitem.workitem_id}|filing:1"
    other = '{"folder_label":"MODEL","message":"AAMk-OTHER","source":"inbox"}'  # as another decision left it
    store._db.execute("UPDATE action SET payload = ? WHERE business_id = ?", (other, first))
    file(outcome, BOX, "AAMk-F1")
    moves = [b for e, _, b in _effects(store) if e == "folder.move"]
    assert moves == [first, f"workitem:{outcome.workitem.workitem_id}|filing:2"]
    store._db.execute(
        "UPDATE action SET payload = ? WHERE business_id LIKE ?", (other, f"%{outcome.workitem.workitem_id}|filing:%")
    )
    with pytest.raises(DomainError, match="no free filing number in 2"):
        worker.filer(conf, model, store, admission=admission, alarms=FakeAlarms(), clock=lambda: NOW, max_filings=2)(
            outcome, BOX, "AAMk-F1"
        )


def test_the_desks_are_the_mailboxes_of_the_template_in_force(folder: Path, desk: Path) -> None:
    del folder
    conf = worker.Configuration.load(desk)
    ctx = worker.filing_context(conf, readmodel(NOW))
    assert set(ctx.desks) == {BOX} and ctx.edocs_target == "cargowise:HOU-01" and ctx.rule_version == "ocean-import-clerk@5"
    assert ctx.desks[BOX].clients == frozenset({"CUS-KEL", "CUS-ALD"})  # the desk's client assignment (W21)
    shutil.copyfile(ROOT / "config/examples/templates/ocean-import-clerk.v4.yaml", desk / "template.yaml")
    assert worker.filing_context(worker.Configuration.load(desk), readmodel(NOW)).desks == {}  # another version: no desk


def test_the_fail_open_gate_reads_the_review_list_each_time_it_looks(store: SqliteStore) -> None:
    table = WorkItemTable(store)
    review = worker.ReviewItems(table, limit=5)
    assert list(review) == []
    item = in_review("gate-1", received=NOW, due=NOW + dt.timedelta(hours=8))
    table[item.workitem_id] = item
    assert [i.workitem_id for i in review] == [item.workitem_id]
