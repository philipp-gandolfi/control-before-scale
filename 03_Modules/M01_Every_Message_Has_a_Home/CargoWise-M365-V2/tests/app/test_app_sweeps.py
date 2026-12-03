"""C6 v1 (O30, Design 2A.10, 2B.4 and 6.4): the deadline sweep and the scorecard sweep on the SQL store.

Times are Houston's business calendar (Monday to Friday, 08:00 to 17:00, America/Chicago). A client wait received on
Monday, November 30, 2026 at 09:00 is due at 17:00 the same day; after twice that, in business time, at 16:00 on
Tuesday, the desk lead is told. The pilot mailbox's scorecard for 2026-W49 is due Monday, December 7, 08:00.
"""

import datetime as dt
import json
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from app_support import FakeAlarms, RecordingMetrics
from measure_support import BOX, DUE49, ROOT, W49, client_wait, in_review, new, our_request, readmodel, shipments, step

from emh.adapters.memory import MemoryDeltaRuns
from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.state import WorkItemTable
from emh.app import sweeps, worker
from emh.app.handlers import Mailboxes
from emh.domain.enums import Effect, Mode, State
from emh.domain.facts import FactKind
from emh.effects.outbox import Admission
from emh.measure import publish, scorecard
from emh.measure.charter import Measurement

SHADOW = Admission(Mode.SHADOW, frozenset(), frozenset())
MONDAY_9 = dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)
MONDAY_17 = dt.datetime(2026, 11, 30, 23, 0, tzinfo=dt.UTC)
TUESDAY_16 = dt.datetime(2026, 12, 1, 22, 0, tzinfo=dt.UTC)
FILES = {
    "receiving.yaml": "config/examples/receiving-hou01.yaml",
    "config.yaml": "config/examples/pilot-hou01.yaml",
    "template.yaml": "config/examples/templates/ocean-import-clerk.v5.yaml",
    "intent-rules.yaml": "config/rules/intent-model.v1.yaml",
    "quote-markers.yaml": "config/examples/quote-markers.yaml",
    "confusables.txt": "data/unicode/18.0.0/confusables.txt",
    "filing-matrix.yaml": "config/examples/filing-matrix.yaml",
    "scorecard.yaml": "config/examples/scorecard-hou01.yaml",
    "metrics.yaml": "config/examples/metrics.yaml",
}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for name, source in FILES.items():
        shutil.copyfile(ROOT / source, tmp_path / name)
    return tmp_path


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


def _rows(store: SqliteStore) -> list[tuple[str, str]]:
    return store._db.execute("SELECT effect, status FROM action ORDER BY created_at, effect").fetchall()


def test_a_passed_wait_on_them_escalates_and_a_client_wait_gets_od_then_its_desk_lead(folder: Path, store: SqliteStore) -> None:
    conf = worker.Configuration.load(folder)
    table = WorkItemTable(store)
    theirs = our_request("sweep-theirs", received=MONDAY_9, due=MONDAY_17)
    ours = client_wait("sweep-ours", received=MONDAY_9, due=MONDAY_17)
    for item in (theirs, ours):
        table[item.workitem_id] = item
    alarms, metrics = FakeAlarms(), RecordingMetrics()

    def run(at: dt.datetime) -> sweeps.DeadlineReport:
        return sweeps.deadline_sweep(store=store, conf=conf, admission=SHADOW, alarms=alarms, metrics=metrics, at=at)

    assert run(MONDAY_17 - dt.timedelta(seconds=1)).looked_at == 0
    first = run(MONDAY_17 + dt.timedelta(minutes=5))
    assert (first.looked_at, first.escalated, first.proposed) == (2, 1, {"shadow": 1})
    assert table[theirs.workitem_id].state is State.ESCALATED and _rows(store) == [("category.set", "shadow")]
    assert run(MONDAY_17 + dt.timedelta(minutes=10)).looked_at == 0  # OD is proposed: not again until the desk lead
    assert run(TUESDAY_16 - dt.timedelta(seconds=1)).looked_at == 0
    second = run(TUESDAY_16)
    assert second.proposed == {"shadow": 2}  # OD again, which the key keeps once, and the escalation
    assert sorted(_rows(store)) == [("category.set", "shadow"), ("escalate", "shadow")]
    assert run(TUESDAY_16 + dt.timedelta(days=2)).looked_at == 0  # nothing left for this wait
    assert table[ours.workitem_id].state is State.WAITING_ON_US and alarms.codes() == []
    assert metrics.names().count("emh.sweep.due") == 6 and "emh.review.length" in metrics.names()


def test_more_due_than_one_run_takes_is_a_backlog_and_the_rest_waits_for_the_next_run(folder: Path, store: SqliteStore) -> None:
    conf = worker.Configuration.load(folder)
    table = WorkItemTable(store)
    for n in range(3):
        item = our_request(f"sweep-backlog-{n}", received=MONDAY_9, due=MONDAY_17 + dt.timedelta(minutes=n))
        table[item.workitem_id] = item
    alarms, metrics = FakeAlarms(), RecordingMetrics()
    at = MONDAY_17 + dt.timedelta(hours=1)
    report = sweeps.deadline_sweep(store=store, conf=conf, admission=SHADOW, alarms=alarms, metrics=metrics, at=at, batch=2)
    assert (report.looked_at, report.backlog, alarms.codes()) == (2, True, ["deadline.backlog"])
    rest = sweeps.deadline_sweep(store=store, conf=conf, admission=SHADOW, alarms=alarms, metrics=metrics, at=at, batch=2)
    assert (rest.looked_at, rest.backlog) == (1, False)
    assert {i.state for i in table.values()} == {State.ESCALATED}


def test_the_review_list_is_measured_per_mailbox(folder: Path, store: SqliteStore) -> None:
    conf = worker.Configuration.load(folder)
    table = WorkItemTable(store)
    for n in range(2):
        item = in_review(f"sweep-review-{n}", received=MONDAY_9 + dt.timedelta(hours=n), due=TUESDAY_16)
        table[item.workitem_id] = item
    metrics = RecordingMetrics()
    sweeps.deadline_sweep(store=store, conf=conf, admission=SHADOW, alarms=FakeAlarms(), metrics=metrics, at=MONDAY_17)
    gauges = {n: (v, a) for n, v, a in metrics.recorded if n.startswith("emh.review")}
    assert gauges["emh.review.length"] == (2, {"mailbox": BOX})
    assert gauges["emh.review.age_s"] == (8 * 3600, {"mailbox": BOX})
    empty = RecordingMetrics()
    sweeps.review_gauges([], [BOX], empty, MONDAY_17)
    assert [v for _, v, _ in empty.recorded] == [0, 0.0]


def _week(store: SqliteStore, n: int, at: dt.datetime) -> None:
    table = WorkItemTable(store)
    for i in range(n):
        item = new(f"card-{at:%j}-{i}", received=at, job="S900000001")
        table[item.workitem_id] = item


def _sweep(folder: Path, store: SqliteStore, at: dt.datetime, *, rounds_at: dt.datetime | None = None,
           alarms: FakeAlarms | None = None, exported: object = "fresh") -> sweeps.ScorecardReport:  # fmt: skip
    runs = MemoryDeltaRuns()
    runs.completed(BOX, "inbox", rounds_at or at - dt.timedelta(minutes=3))
    return sweeps.scorecard_sweep(
        store=store,
        conf=worker.Configuration.load(folder),
        measurement=Measurement.load(folder),
        readmodel=readmodel(shipments(ocean=30)),
        exported_at=at - dt.timedelta(minutes=20) if exported == "fresh" else exported,  # type: ignore[arg-type]
        runs=runs,
        mailboxes=Mailboxes({BOX: "0a1b2c3d-0000-4000-8000-000000000001"}),
        admission=SHADOW,
        alarms=alarms or FakeAlarms(),
        metrics=RecordingMetrics(),
        at=at,
    )


def test_nothing_is_recorded_before_monday_eight_and_each_audience_once_after_it(folder: Path, store: SqliteStore) -> None:
    _week(store, 9, W49 + dt.timedelta(days=1))
    assert _sweep(folder, store, DUE49 - dt.timedelta(minutes=1)).due == []
    report = _sweep(folder, store, DUE49)
    assert sorted(report.recorded) == [("2026-W49", a) for a in ("branch_manager", "it", "operations")]
    assert all(v == {"scorecard.publish": "shadow", "scorecard.mail.draft": "shadow"} for v in report.recorded.values())
    again = _sweep(folder, store, DUE49 + dt.timedelta(minutes=10))
    assert (again.due, again.recorded) == ([], {})  # never twice
    charter = Measurement.load(folder).charter
    doc = publish.published(store, charter, "2026-W49", "branch_manager", "America/Chicago")
    assert doc is not None and doc["rows"][0]["numerator"] == 9


def test_stale_data_raises_the_alarm_instead_of_the_report_and_a_later_run_catches_up(folder: Path, store: SqliteStore) -> None:
    _week(store, 9, W49 + dt.timedelta(days=1))
    _week(store, 7, W49 + dt.timedelta(days=8))
    alarms = FakeAlarms()
    stale = _sweep(folder, store, DUE49, rounds_at=DUE49 - dt.timedelta(hours=3), alarms=alarms)
    assert stale.stale and stale.recorded == {} and alarms.raised == [("scorecard.stale", BOX)]  # names the mailbox
    caught = _sweep(folder, store, DUE49 + dt.timedelta(hours=2))  # fresh again the same morning: still on time
    assert sorted(caught.recorded) == [("2026-W49", a) for a in ("branch_manager", "it", "operations")]
    _sweep(folder, store, DUE49 + dt.timedelta(days=7, minutes=10))
    charter = Measurement.load(folder).charter
    w50 = publish.published(store, charter, "2026-W50", "operations", "America/Chicago")
    assert w50 is not None
    row = next(r for r in w50["rows"] if (r["metric"], r["mode"]) == ("status_inquiries_per_shipment", "ocean"))
    assert (row["numerator"], row["comparison"]["previous_week"]) == (7, round(9 / 30, 6))  # W49 as it was published


def test_a_week_caught_up_late_leaves_out_what_its_monday_would_have_shown(folder: Path, store: SqliteStore) -> None:
    """EM22 G-F84: the export and the states of that Monday are not kept, so a late week carries neither."""
    _week(store, 9, W49 + dt.timedelta(days=1))
    _sweep(folder, store, DUE49 + dt.timedelta(days=8))  # W49 and W50 both late
    charter = Measurement.load(folder).charter
    w49 = publish.published(store, charter, "2026-W49", "operations", "America/Chicago")
    assert w49 is not None and scorecard.LATE in w49["not_measured"]
    assert {r["metric"] for r in w49["rows"]} == {"share_linked_to_job", "client_waits_closed_by_phone"}  # weekly only


def test_a_reply_committed_after_the_index_was_read_wins_over_the_sweep(
    folder: Path, store: SqliteStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sweep reads its batch before its transaction; a work item the page worker closed in between is read again
    under the lock, so the sweep never writes the older copy back over the reply."""
    conf = worker.Configuration.load(folder)
    table = WorkItemTable(store)
    waiting = our_request("sweep-race", received=MONDAY_9, due=MONDAY_17)
    table[waiting.workitem_id] = step(waiting, FactKind.PERSON_CONFIRMED, MONDAY_17 - dt.timedelta(minutes=1))  # closed
    monkeypatch.setattr(sweeps.WorkItemTable, "due", lambda _self, _at, _limit: [waiting])  # the index read before it
    report = sweeps.deadline_sweep(
        store=store,
        conf=conf,
        admission=SHADOW,
        alarms=FakeAlarms(),
        metrics=RecordingMetrics(),
        at=MONDAY_17 + dt.timedelta(minutes=5),
    )
    assert (report.looked_at, report.escalated) == (1, 0) and table[waiting.workitem_id].state is State.DONE


# ---------------------------------------------------------------- C6 v2: EM22


def _sweep_with(folder: Path, store: SqliteStore, at: dt.datetime, admission: Admission, **kw: object) -> sweeps.ScorecardReport:
    runs = MemoryDeltaRuns()
    runs.completed(BOX, "inbox", at - dt.timedelta(minutes=3))
    args: dict[str, object] = {
        "store": store,
        "conf": worker.Configuration.load(folder),
        "measurement": Measurement.load(folder),
        "readmodel": readmodel(shipments(ocean=30)),
        "exported_at": at - dt.timedelta(minutes=20),
        "runs": runs,
        "mailboxes": Mailboxes({BOX: "0a1b2c3d-0000-4000-8000-000000000001"}),
        "admission": admission,
        "alarms": FakeAlarms(),
        "metrics": RecordingMetrics(),
        "at": at,
    } | kw
    return sweeps.scorecard_sweep(**args)  # type: ignore[arg-type]


def _card_rows(store: SqliteStore, week: str = "2026-W49") -> dict[tuple[str, str], str]:
    found = store._db.execute("SELECT effect, business_id, status FROM action WHERE window_id = ?", (f"{week}@America/Chicago",))
    return {(e, b.removeprefix("scorecard:")): s for e, b, s in found.fetchall()}


def test_a_week_kept_in_shadow_is_published_as_recorded_once_its_writer_is_admitted(folder: Path, store: SqliteStore) -> None:
    """EM22 G-F82: the page that is published is the one counted on its Monday; the mail follows its page."""
    _week(store, 9, W49 + dt.timedelta(days=1))
    _sweep_with(folder, store, DUE49, SHADOW)
    charter = Measurement.load(folder).charter
    page_key = publish.publish_key(charter, "2026-W49", "operations", "America/Chicago")
    recorded = store.get(page_key.key_hash())
    assert recorded is not None and recorded.row["status"] == "shadow"
    _week(store, 4, W49 + dt.timedelta(days=2))  # later mail must not change the published week
    pages = Admission(Mode.SHADOW, frozenset(), frozenset({Effect.SCORECARD_PUBLISH}))
    first = _sweep_with(folder, store, DUE49 + dt.timedelta(days=2), pages)
    assert first.recorded == {} and set(first.promoted) == {("2026-W49", a) for a in ("branch_manager", "operations", "it")}
    assert first.promoted[("2026-W49", "it")] == {"scorecard.publish": "intended"}  # no draft writer yet
    promoted = store.get(page_key.key_hash())
    assert promoted is not None and promoted.row["status"] == "intended" and promoted.row["calls"] == 0
    assert promoted.payload == recorded.payload  # the document and the page as they were recorded
    both = Admission(Mode.SHADOW, frozenset(), frozenset({Effect.SCORECARD_PUBLISH, Effect.SCORECARD_MAIL_DRAFT}))
    second = _sweep_with(folder, store, DUE49 + dt.timedelta(days=3), both)
    assert second.promoted[("2026-W49", "it")] == {"scorecard.mail.draft": "intended"}  # now that its page is
    assert set(_card_rows(store).values()) == {"intended"}
    assert _sweep_with(folder, store, DUE49 + dt.timedelta(days=4), both).promoted == {}  # nothing left to promote


def test_a_draft_is_never_ahead_of_its_page(folder: Path, store: SqliteStore) -> None:
    _week(store, 9, W49 + dt.timedelta(days=1))
    drafts = Admission(Mode.SHADOW, frozenset(), frozenset({Effect.SCORECARD_MAIL_DRAFT}))
    report = _sweep_with(folder, store, DUE49, drafts)
    assert report.recorded[("2026-W49", "operations")] == {"scorecard.publish": "shadow", "scorecard.mail.draft": "shadow"}
    assert _sweep_with(folder, store, DUE49 + dt.timedelta(hours=1), drafts).promoted == {}


def test_a_long_outage_is_caught_up_eight_weeks_per_run_and_no_week_falls_away(folder: Path, store: SqliteStore) -> None:
    """EM22 G-F83: with the charter's first week twelve weeks back, every week is recorded, eight per run."""
    shutil.copyfile(ROOT / "config/examples/scorecard-hou01.yaml", folder / "scorecard.yaml")
    text = (folder / "scorecard.yaml").read_text(encoding="utf-8")
    text = text.replace("first_week: 2026-W49", "first_week: 2026-W38").replace(
        "baseline_weeks: [2026-W49, 2026-W50]", "baseline_weeks: [2026-W38]"
    )
    (folder / "scorecard.yaml").write_text(text, encoding="utf-8")
    at = DUE49 + dt.timedelta(days=1, hours=1)
    first = _sweep_with(folder, store, at, SHADOW)
    assert len({w for w, _ in first.recorded}) == 8 and first.remaining == 4 * 3  # W38 to W49 are due
    assert sorted({w for w, _ in first.recorded})[0] == "2026-W38"
    second = _sweep_with(folder, store, at + dt.timedelta(minutes=10), SHADOW)
    assert sorted({w for w, _ in second.recorded}) == ["2026-W46", "2026-W47", "2026-W48", "2026-W49"]
    assert second.remaining == 0
    assert _sweep_with(folder, store, at + dt.timedelta(minutes=20), SHADOW).due == []


def test_a_comparison_mailbox_that_is_also_a_pilot_mailbox_stops_the_run(folder: Path, store: SqliteStore) -> None:
    """EM22 G-F91: its mail would fall out of its own team's counts, so nothing is recorded."""
    text = (
        (folder / "scorecard.yaml").read_text(encoding="utf-8").replace("comparison_mailbox: null", f"comparison_mailbox: {BOX}")
    )
    (folder / "scorecard.yaml").write_text(text, encoding="utf-8")
    alarms = FakeAlarms()
    report = _sweep_with(folder, store, DUE49, SHADOW, alarms=alarms)
    assert report.refused and report.recorded == {} and alarms.codes() == ["charter.invalid"]


def test_the_sweep_names_the_copy_its_proposals_are_for(folder: Path, store: SqliteStore) -> None:
    """EM22, point 1: a promoted OD or escalation row must know which copy it is for."""
    conf = worker.Configuration.load(folder)
    wait = client_wait("sweep-where", received=MONDAY_9, due=MONDAY_17)
    WorkItemTable(store)[wait.workitem_id] = wait
    sweeps.deadline_sweep(
        store=store, conf=conf, admission=SHADOW, alarms=FakeAlarms(), metrics=RecordingMetrics(), at=TUESDAY_16
    )
    payloads = {json.loads(p)["immutable_id_hash"] for (p,) in store._db.execute("SELECT payload FROM action").fetchall()}
    assert payloads == {wait.deliveries[0].immutable_id_hash}


def test_promoting_a_key_without_a_row_is_the_caller_s_error(store: SqliteStore) -> None:
    from measure_support import charter

    key = publish.publish_key(charter(), "2026-W49", "it", "America/Chicago")
    assert store.status_of(key.key_hash()) is None
    with pytest.raises(LookupError):
        publish.promote(store, key, SHADOW, at=DUE49)


def test_a_missing_export_names_the_run_beside_the_late_mailbox(folder: Path, store: SqliteStore) -> None:
    """EM23 G-F101: the export names no mailbox, so the run is alarmed too; a late round alone names its mailbox only."""
    _week(store, 9, W49 + dt.timedelta(days=1))
    alarms = FakeAlarms()
    stale = _sweep(folder, store, DUE49, rounds_at=DUE49 - dt.timedelta(hours=3), alarms=alarms, exported=None)
    assert stale.stale and alarms.raised[0] == ("scorecard.stale", BOX) and len(alarms.raised) == 2
    assert alarms.raised[1][1] != BOX
    fresh_export = FakeAlarms()
    _sweep(folder, store, DUE49, rounds_at=DUE49 - dt.timedelta(hours=3), alarms=fresh_export)
    assert fresh_export.raised == [("scorecard.stale", BOX)]
