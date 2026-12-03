"""C5: the Functions entry point is thin and maps the host's objects onto `emh.app` (Design 0.4 and 5.8).

No namespace, tenant or Azure Monitor is reached: the Service Bus sender, the subscription API and the exporters are
replaced after the parts are built, and the managed identity is never asked for a token."""

import datetime as dt
import hashlib
import json
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import azure.functions as func
import pytest
from app_support import ENV, MAILBOX, MAILBOX_ID, TENANT, FakeAlarms, FakeSender, FakeSubscriptionApi, batch, note
from graph_fake import FakeGraph, FakeMessage
from mails import raw
from measure_support import DUE49, our_request
from receiving import ROOT, readmodel

import function_app
from emh.adapters.cargowise.export_reader import ReadModelLoader
from emh.adapters.graph.client import GraphReader
from emh.adapters.sql.azure import AzureSqlStore
from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.state import WorkItemTable
from emh.app.settings import from_env
from emh.app.wake import WakeError, encode, timer
from emh.domain.enums import Effect, State
from emh.inbound.ports import Item
from emh.ports.queue import QueueError
from emh.ports.store import StoreUnavailableError


def _http(params: dict[str, str], body: bytes = b"", method: str = "POST") -> func.HttpRequest:
    return func.HttpRequest(method, "https://emh-model.example.com/api/graph/notify", params=params, body=body)


def _call(fn: Any, *args: Any) -> Any:
    return fn.build().get_user_function()(*args)


@pytest.mark.usefixtures("parts")
def test_the_validation_handshake_through_the_host() -> None:
    answer = _call(function_app.webhook, _http({"validationToken": "Validation: Testing"}))
    assert (answer.status_code, answer.get_body(), answer.mimetype) == (200, b"Validation: Testing", "text/plain")
    assert answer.headers["X-Content-Type-Options"] == "nosniff"
    assert _call(function_app.lifecycle, _http({"validationToken": "Validation: Testing"})).status_code == 200


def test_a_notification_through_the_host_is_queued_on_its_session(parts: function_app.Parts) -> None:
    body = batch(note(clientState=_state()))
    assert _call(function_app.webhook, _http({}, body)).status_code == 202
    (sent,) = parts.queue._sender.sent
    (message,) = sent
    assert (message.session_id, len(message.message_id), message.content_type) == (MAILBOX, 64, "application/json")
    assert json.loads(str(message))["reason"] == "notified"


def _state() -> str:
    from emh.app.webhook import client_state

    return client_state(from_env(ENV).secret, TENANT, MAILBOX)


def test_a_sender_error_keeps_only_its_type() -> None:
    sender = FakeSender(fail=True)
    queue = function_app.ServiceBusWakeQueue(sender, lambda *a, **k: (a, k))
    with pytest.raises(QueueError) as raised:
        queue.send([timer(MAILBOX, dt.datetime(2026, 11, 29, 14, tzinfo=dt.UTC))])
    assert str(raised.value) == "ConnectionError"


class _Timer:
    def __init__(self, past_due: bool) -> None:
        self.past_due = past_due


def test_the_timer_keeps_subscriptions_and_wakes(parts: function_app.Parts) -> None:
    _call(function_app.delta_timer, _Timer(past_due=True))
    _call(function_app.delta_timer, _Timer(past_due=False))
    api = parts.keeper.api
    assert isinstance(api, FakeSubscriptionApi)
    assert api.calls == ["list", f"create:{MAILBOX_ID}", "list"]
    first, second = parts.queue._sender.sent
    assert [m.session_id for m in first] == [MAILBOX] == [m.session_id for m in second]


@dataclass
class _Message:
    body: bytes
    message_id: str
    session_id: str

    def get_body(self) -> bytes:
        return self.body


@pytest.mark.usefixtures("parts")
def test_the_worker_and_the_sweeper_need_the_store_and_the_configuration() -> None:
    wake_up = timer(MAILBOX, dt.datetime(2026, 11, 29, 14, tzinfo=dt.UTC))
    function_app.configuration.cache_clear()
    with pytest.raises(function_app.NotWiredError, match="EMH_RECEIVING_DIR"):
        _call(function_app.delta_page_worker, _Message(encode(wake_up).encode(), wake_up.message_id, MAILBOX))
    with pytest.raises(WakeError):
        _call(function_app.delta_page_worker, _Message(b"not a wake-up", wake_up.message_id, MAILBOX))
    for past_due in (False, True):
        with pytest.raises(function_app.NotWiredError, match="EMH_SQL_SERVER"):
            _call(function_app.outbox_sweeper, _Timer(past_due=past_due))
    function_app.configuration.cache_clear()


def _receiving_dir(folder: Path) -> Path:
    for source, name in (
        ("config/examples/receiving-hou01.yaml", "receiving.yaml"),
        ("config/examples/pilot-hou01.yaml", "config.yaml"),
        ("config/examples/templates/ocean-import-clerk.v3.yaml", "template.yaml"),
        ("config/rules/intent-model.v1.yaml", "intent-rules.yaml"),
        ("config/examples/quote-markers.yaml", "quote-markers.yaml"),
        ("data/unicode/18.0.0/confusables.txt", "confusables.txt"),
        ("config/examples/filing-matrix.yaml", "filing-matrix.yaml"),
        ("config/examples/scorecard-hou01.yaml", "scorecard.yaml"),
        ("config/examples/metrics.yaml", "metrics.yaml"),
    ):
        shutil.copyfile(ROOT / source, folder / name)
    return folder


def export_of(doc: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    """A MODEL read model as the export and control file the loader checks (Design 3.2)."""
    body = json.dumps({k: doc[k] for k in ("branch", "organizations", "jobs")}, sort_keys=True).encode()
    counts = {"jobs": len(doc["jobs"]), "organizations": len(doc["organizations"])}
    return body, {"exported_at": doc["snapshot"]["exported_at"], "row_counts": counts, "sha256": hashlib.sha256(body).hexdigest()}


@pytest.fixture
def wired(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Path, FakeGraph]]:
    """The worker on SQLite, MODEL configuration files and a fake Graph: what Azure SQL and Kinward Freight's files give it."""
    folder = tmp_path / "receiving"
    folder.mkdir()
    for key, value in (ENV | {"EMH_RECEIVING_DIR": str(_receiving_dir(folder)), "EMH_PAGE_WORKER": "true"}).items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("APPLICATIONINSIGHTS_CONNECTION_STRING", raising=False)
    function_app.parts.cache_clear()
    function_app.configuration.cache_clear()
    db = tmp_path / "emh.sqlite"
    monkeypatch.setattr(function_app, "open_store", lambda _s: SqliteStore(db))
    graph = FakeGraph(folders={(MAILBOX_ID, "inbox"): [FakeMessage("AAMk-W1", "ck-1", "2026-11-30T15:00:00Z", raw())]})
    function_app.parts().reader = GraphReader(lambda: "MODEL-TOKEN", transport=graph.transport())
    yield db, graph
    function_app.parts.cache_clear()
    function_app.configuration.cache_clear()


def test_the_wired_worker_reads_nothing_without_a_read_model(wired: tuple[Path, FakeGraph]) -> None:
    db, graph = wired
    wake_up = timer(MAILBOX, dt.datetime(2026, 11, 30, 15, 5, tzinfo=dt.UTC))
    _call(function_app.delta_page_worker, _Message(encode(wake_up).encode(), wake_up.message_id, MAILBOX))
    store = SqliteStore(db)
    assert graph.requests == [] and len(WorkItemTable(store)) == 0
    store.close()


def test_the_wired_worker_receives_a_page_into_the_store(wired: tuple[Path, FakeGraph]) -> None:
    db, graph = wired
    store = SqliteStore(db)
    store.save_snapshot("production", *export_of(readmodel(dt.datetime.now(dt.UTC))))
    wake_up = timer(MAILBOX, dt.datetime(2026, 11, 30, 15, 5, tzinfo=dt.UTC))
    _call(function_app.delta_page_worker, _Message(encode(wake_up).encode(), wake_up.message_id, MAILBOX))
    (item,) = WorkItemTable(store).values()
    assert item.deliveries[0].mailbox_code == MAILBOX and store.get_cursor(MAILBOX, "inbox") is not None
    assert not store.begin(MAILBOX, Item("AAMk-W1", "ck-1", "2026-11-30T15:00:00Z"))  # journaled and finished
    assert store.delta_last(MAILBOX, ("inbox",)) is not None
    assert [r.url.path.rsplit("/", 1)[-1] for r in graph.requests][-1] == "$value"
    store.close()


def test_the_wired_sweeper_measures_the_clock_and_calls_nothing(wired: tuple[Path, FakeGraph]) -> None:
    db, _ = wired
    _call(function_app.outbox_sweeper, _Timer(past_due=False))
    store = SqliteStore(db)
    assert store.due(dt.datetime.now(dt.UTC), 10, effects={"draft.create"}) == []
    store.close()


def test_the_sweeper_wires_the_tested_writers_and_the_draft_writer_only_with_a_read_model(
    wired: tuple[Path, FakeGraph], monkeypatch: pytest.MonkeyPatch
) -> None:
    """C7: EMH_WRITERS decides the writers; the draft writer composes from the read model in force, so it waits for one."""
    db, _ = wired
    store = SqliteStore(db)
    assert function_app.wired(function_app.parts(), store) == {}  # no writer named: nothing to wire
    monkeypatch.setenv("EMH_WRITERS", "category.set,draft.create")
    function_app.parts.cache_clear()
    p = function_app.parts()
    assert set(function_app.wired(p, store)) == {Effect.CATEGORY_SET}
    store.save_snapshot("production", *export_of(readmodel(dt.datetime.now(dt.UTC))))
    assert set(function_app.wired(p, store)) == {Effect.CATEGORY_SET, Effect.DRAFT_CREATE}
    assert function_app.admission(p.settings).dispatchable == {Effect.CATEGORY_SET, Effect.DRAFT_CREATE}
    store.close()


def test_the_store_signs_in_with_the_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str, str, str]] = []
    monkeypatch.setattr(AzureSqlStore, "connect", classmethod(lambda _cls, *a: seen.append(a) or "store"))
    sql = {"EMH_SQL_SERVER": "emh-pilot-sql.database.windows.net", "EMH_SQL_DATABASE": "emh"}
    settings = from_env({k: v for k, v in ENV.items() if k != "AZURE_CLIENT_ID"} | sql)
    with pytest.raises(function_app.NotWiredError, match="AZURE_CLIENT_ID"):
        function_app.open_store(settings)
    client = "0a1b2c3d-4e5f-4061-8a7b-9c0d1e2f3a4b"
    assert function_app.open_store(from_env(ENV | sql | {"AZURE_CLIENT_ID": client})) == "store"
    assert seen == [("emh-pilot-sql.database.windows.net", "emh", client)]


def test_the_clock_is_utc() -> None:
    assert function_app.now().utcoffset() == dt.timedelta(0)


class _Exporter:
    def __init__(self, connection_string: str, credential: object) -> None:
        self.connection_string, self.credential = connection_string, credential

    def export(self, *_: Any) -> Any: ...

    def shutdown(self, *_: Any, **__: Any) -> None: ...

    def force_flush(self, *_: Any, **__: Any) -> bool:
        return True


def test_telemetry_goes_through_redaction_before_azure_monitor(monkeypatch: pytest.MonkeyPatch) -> None:
    made: list[Any] = []
    monkeypatch.setattr(function_app, "AzureMonitorTraceExporter", lambda **k: made.append(("trace", k)) or _Exporter(**k))
    monkeypatch.setattr(function_app, "AzureMonitorLogExporter", lambda **k: made.append(("log", k)) or _Exporter(**k))
    monkeypatch.setattr(function_app, "AzureMonitorMetricExporter", lambda **k: made.append(("metric", k)) or None)

    class _Reader:
        def __init__(self, exporter: Any) -> None:
            self.exporter = exporter

    class _Processor:
        def __init__(self, exporter: Any) -> None:
            self.exporter = exporter

    providers: list[Any] = []

    class _Provider:
        def __init__(self, metric_readers: Any = None) -> None:
            self.readers, self.processors = metric_readers, []
            providers.append(self)

        def add_span_processor(self, processor: Any) -> None:
            self.processors.append(processor)

        def add_log_record_processor(self, processor: Any) -> None:
            self.processors.append(processor)

        def get_meter(self, name: str) -> str:
            return f"meter:{name}"

    for name in ("TracerProvider", "LoggerProvider", "MeterProvider"):
        monkeypatch.setattr(function_app, name, _Provider)
    monkeypatch.setattr(function_app, "BatchSpanProcessor", _Processor)
    monkeypatch.setattr(function_app, "BatchLogRecordProcessor", _Processor)
    monkeypatch.setattr(function_app, "PeriodicExportingMetricReader", _Reader)
    settings = from_env(ENV | {"APPLICATIONINSIGHTS_CONNECTION_STRING": "InstrumentationKey=MODEL"})
    root = function_app.logging.getLogger("emh")
    before = list(root.handlers)
    try:
        assert function_app.telemetry(settings, "MODEL-credential") == "meter:emh"
    finally:
        root.handlers = before
    assert [kind for kind, _ in made] == ["trace", "log", "metric"]
    assert all(k["credential"] == "MODEL-credential" for _, k in made)
    trace, logs_ = (p.processors[0].exporter for p in providers[:2])
    assert type(trace).__name__ == "RedactingSpanExporter" and type(logs_).__name__ == "RedactingLogExporter"
    assert function_app.telemetry(from_env(ENV), None) is not None


def _network(parts: function_app.Parts) -> FakeSender:
    sender = FakeSender()
    parts.queue._sender = sender
    parts.keeper.api = FakeSubscriptionApi()  # type: ignore[assignment]
    return sender


def test_the_wired_timer_judges_freshness_and_the_snapshot_age_from_the_store(
    wired: tuple[Path, FakeGraph], caplog: pytest.LogCaptureFixture
) -> None:
    """EM20-18 and EM20-20: with the store configured, a mailbox without a completed round is `capture.no_delta`, and
    a snapshot past its age is `readmodel.stale`; the configuration's digest is logged once for the change record."""
    db, _ = wired
    store = SqliteStore(db)
    store.save_snapshot("production", *export_of(readmodel(dt.datetime.now(dt.UTC) - dt.timedelta(hours=3))))
    store.close()
    p = function_app.parts()
    sender = _network(p)
    with caplog.at_level("INFO", logger="emh.functions"):
        _call(function_app.delta_timer, _Timer(past_due=False))
    codes = [code for code, _ in p.alarms.raised]
    assert "readmodel.stale" in codes and "capture.no_delta" in codes and "store.unavailable" not in codes
    assert [m.session_id for batch_ in sender.sent for m in batch_] == [MAILBOX]
    (logged,) = [r for r in caplog.records if r.getMessage() == "worker.configuration"]
    assert len(logged.__dict__["emh"]["digest"]) == 64


@pytest.mark.usefixtures("wired")
def test_a_database_out_of_reach_is_store_unavailable_and_the_timer_still_wakes(monkeypatch: pytest.MonkeyPatch) -> None:
    """EM20-07 and EM20-16: an alarm through telemetry that needs no database; the worker's wake-up is retried."""

    def down(_settings: object) -> SqliteStore:
        raise StoreUnavailableError("connect: OperationalError: Client unable to establish connection")

    monkeypatch.setattr(function_app, "open_store", down)
    p = function_app.parts()
    sender = _network(p)
    _call(function_app.delta_timer, _Timer(past_due=False))
    assert [code for code, _ in p.alarms.raised] == ["store.unavailable"] and len(sender.sent) == 1
    wake_up = timer(MAILBOX, dt.datetime(2026, 11, 30, 15, 5, tzinfo=dt.UTC))
    with pytest.raises(StoreUnavailableError):
        _call(function_app.delta_page_worker, _Message(encode(wake_up).encode(), wake_up.message_id, MAILBOX))
    with pytest.raises(StoreUnavailableError):
        _call(function_app.outbox_sweeper, _Timer(past_due=False))
    assert p.alarms.raised[1:] == [("store.unavailable", 1), ("store.unavailable", 1)]


def test_a_snapshot_the_database_cannot_give_is_store_unavailable(
    wired: tuple[Path, FakeGraph], monkeypatch: pytest.MonkeyPatch
) -> None:
    db, graph = wired

    def down(_self: ReadModelLoader) -> str | None:
        raise StoreUnavailableError("snapshot.get: OperationalError")

    monkeypatch.setattr(ReadModelLoader, "restore", down)
    wake_up = timer(MAILBOX, dt.datetime(2026, 11, 30, 15, 5, tzinfo=dt.UTC))
    _call(function_app.delta_page_worker, _Message(encode(wake_up).encode(), wake_up.message_id, MAILBOX))
    assert function_app.parts().alarms.raised == [("store.unavailable", 1)] and graph.requests == []
    store = SqliteStore(db)
    assert store.snapshot_control("production") is None and len(WorkItemTable(store)) == 0
    store.close()


def test_a_relative_receiving_folder_is_the_deployed_package_s() -> None:
    assert function_app.receiving_folder("receiving") == function_app.APP_DIR / "receiving"
    assert function_app.receiving_folder("/srv/receiving") == Path("/srv/receiving")


def test_the_timer_without_a_receiving_configuration_or_its_snapshot_reports_no_age(
    wired: tuple[Path, FakeGraph], monkeypatch: pytest.MonkeyPatch
) -> None:
    db, _ = wired
    p = function_app.parts()
    store = SqliteStore(db)
    monkeypatch.setattr(function_app, "configuration", lambda: (_ for _ in ()).throw(function_app.NotWiredError("MODEL")))
    assert function_app.timer_inputs(p, store, "ab" * 32).exported is None and p.alarms.raised == []
    monkeypatch.setattr(function_app.worker, "readmodel_age", lambda *_a: (_ for _ in ()).throw(StoreUnavailableError("MODEL")))
    monkeypatch.setattr(function_app, "configuration", lambda: None)
    assert function_app.timer_inputs(p, store, "ab" * 32).exported is None
    assert p.alarms.raised == [("store.unavailable", 1)]
    store.close()
    monkeypatch.undo()  # the fixture's teardown clears the cache of the real `configuration`


@pytest.mark.usefixtures("wired")
def test_the_timer_leaves_the_store_alone_while_the_worker_is_meant_to_be_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Before the store and its users exist, or while the worker is held, no `store.unavailable` and no `capture.no_delta`."""
    monkeypatch.setenv("EMH_PAGE_WORKER", "false")
    function_app.parts.cache_clear()
    monkeypatch.setattr(function_app, "open_store", lambda _s: pytest.fail("the timer opens no store"))
    p = function_app.parts()
    _network(p)
    _call(function_app.delta_timer, _Timer(past_due=False))
    assert p.alarms.raised == []


# ---------------------------------------------------------------- C6 v1: the deadline and scorecard sweepers


def test_the_wired_deadline_sweeper_escalates_a_passed_wait_on_them(wired: tuple[Path, FakeGraph]) -> None:
    db, _ = wired
    store = SqliteStore(db)
    passed = our_request(
        "fa-due", received=dt.datetime.now(dt.UTC) - dt.timedelta(days=3), due=dt.datetime.now(dt.UTC) - dt.timedelta(days=1)
    )
    WorkItemTable(store)[passed.workitem_id] = passed
    for past_due in (False, True):
        _call(function_app.deadline_sweeper, _Timer(past_due=past_due))
    assert WorkItemTable(store)[passed.workitem_id].state is State.ESCALATED
    store.close()


def test_the_wired_scorecard_sweeper_waits_for_a_read_model_and_then_records_the_due_week(
    wired: tuple[Path, FakeGraph], monkeypatch: pytest.MonkeyPatch
) -> None:
    db, _ = wired
    at = DUE49 + dt.timedelta(minutes=5)
    monkeypatch.setattr(function_app, "now", lambda: at)
    function_app.measurement.cache_clear()
    _call(function_app.scorecard_sweeper, _Timer(past_due=True))  # no read model in force: nothing, the loader alarms
    store = SqliteStore(db)
    assert store._db.execute("SELECT count(*) FROM action").fetchone() == (0,)
    store.save_snapshot("production", *export_of(readmodel(at - dt.timedelta(minutes=10))))
    store.delta_completed(MAILBOX, "inbox", at - dt.timedelta(minutes=2))
    _call(function_app.scorecard_sweeper, _Timer(past_due=False))
    rows = store._db.execute("SELECT effect, status FROM action ORDER BY effect").fetchall()
    assert rows == [("scorecard.mail.draft", "shadow")] * 3 + [("scorecard.publish", "shadow")] * 3
    store.close()
    function_app.measurement.cache_clear()


def test_a_database_lost_during_a_sweep_is_store_unavailable(
    wired: tuple[Path, FakeGraph], monkeypatch: pytest.MonkeyPatch
) -> None:
    db, _ = wired
    store = SqliteStore(db)
    store.save_snapshot("production", *export_of(readmodel(dt.datetime.now(dt.UTC))))
    store.close()

    def down(**_: Any) -> None:
        raise StoreUnavailableError("run: OperationalError")

    monkeypatch.setattr(function_app.sweeps, "deadline_sweep", down)
    monkeypatch.setattr(function_app.sweeps, "scorecard_sweep", down)
    function_app.measurement.cache_clear()
    alarms = FakeAlarms()
    monkeypatch.setattr(function_app.parts(), "alarms", alarms)
    _call(function_app.deadline_sweeper, _Timer(past_due=False))
    _call(function_app.scorecard_sweeper, _Timer(past_due=False))
    assert alarms.codes() == ["store.unavailable", "store.unavailable"]
    function_app.measurement.cache_clear()


def test_a_sweep_without_its_configuration_or_its_charter_raises_an_alarm(
    wired: tuple[Path, FakeGraph], monkeypatch: pytest.MonkeyPatch
) -> None:
    """EM22 G-F86: a sweeper that cannot start says so every run; it never dies without an alarm."""
    db, _ = wired
    store = SqliteStore(db)
    store.save_snapshot("production", *export_of(readmodel(dt.datetime.now(dt.UTC))))
    store.close()
    folder = Path(function_app.parts().settings.receiving_dir or "")
    alarms = FakeAlarms()
    monkeypatch.setattr(function_app.parts(), "alarms", alarms)
    function_app.measurement.cache_clear()
    (folder / "scorecard.yaml").unlink()
    _call(function_app.scorecard_sweeper, _Timer(past_due=False))
    assert alarms.codes() == ["charter.invalid"]
    function_app.configuration.cache_clear()
    (folder / "template.yaml").write_text("schema_version: template.v1\n", encoding="utf-8")
    _call(function_app.deadline_sweeper, _Timer(past_due=False))
    _call(function_app.scorecard_sweeper, _Timer(past_due=False))
    assert alarms.codes()[1:] == ["config.missing", "config.missing"]
    monkeypatch.setattr(
        function_app, "open_store", lambda _s: (_ for _ in ()).throw(function_app.NotWiredError("EMH_SQL_SERVER"))
    )
    function_app.configuration.cache_clear()
    _receiving_dir(folder)
    _call(function_app.deadline_sweeper, _Timer(past_due=False))
    assert alarms.codes()[-1] == "config.missing"
    function_app.configuration.cache_clear()
    function_app.measurement.cache_clear()
