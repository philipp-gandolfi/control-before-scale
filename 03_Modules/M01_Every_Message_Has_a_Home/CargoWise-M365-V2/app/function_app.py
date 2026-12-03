"""The Azure Functions entry point (Python v2 programming model; Design 0.4 and 5.8). C5.

It stays thin: it reads the environment and the clock, builds the parts once per instance, and hands every call to
`emh.app`, where the work is tested without Azure. The managed identity is the only credential; Service Bus, Graph and
Azure Monitor are reached with it. Telemetry leaves through V2's redaction (`emh.obs.telemetry`), never directly.

C5 v3 wires the page worker and the sweeper to the SQL store on Azure SQL (O16), with the pipeline's state in it (O28).
Both stay switched off by the app settings that Bicep writes (`AzureWebJobs.<name>.Disabled`, parameter `pageWorker`)
until the CI job `sql-server` and the tenant tests have passed and Kinward Freight's receiving configuration is in place:
- `delta_page_worker` opens a connection of its own for each wake-up (sessions run side by side), brings the stored read
  model back into force and runs capture with one transaction per item and no Graph read inside it
  (`emh.app.worker`); without a read model in force it reads nothing and the loader's alarm says why;
- `outbox_sweeper` measures the host's offset from the database's clock and counts the outbox; it has no target to call
  (O18, O19), so in `report` and `shadow` every row stays where it is.
`delta_timer` reads the store too while the worker is meant to run (EMH_PAGE_WORKER, C5 v4): the last delta round of
each mailbox (`capture.no_delta`) and the age of the snapshot in force (`readmodel.stale`). Whatever cannot reach the
database raises `store.unavailable`, through telemetry that needs no database; the timer then still keeps the
subscriptions and wakes the mailboxes.

C6 v1 closes O30 and adds the Monday Scorecard, behind the same switch:
- `delta_page_worker` files each delivery it receives (IN8) when config.v1 switches IN8 on;
- `deadline_sweeper` sweeps the waits whose time has come, every five minutes (`emh.app.sweeps.deadline_sweep`);
- `scorecard_sweeper` records each week's scorecards once Monday 08:00 in the branch has come, computed in code from
  UTC (F45), from the charter and the catalog in the receiving folder (`emh.app.sweeps.scorecard_sweep`).
A database lost during either sweep raises `store.unavailable`; the next run picks up where it left off. A
receiving configuration or database setting that is missing or broken raises `config.missing`, a charter or catalog
that is missing, broken or in conflict with the configuration `charter.invalid` (EM22 G-F86), and Azure Monitor alerts
when either sweeper stops reporting (`deadline.silent`, `scorecard.silent`).
"""

import datetime as dt
import json
import logging
import os
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import azure.functions as func
import yaml
from azure.identity import ManagedIdentityCredential
from azure.monitor.opentelemetry.exporter import AzureMonitorLogExporter, AzureMonitorMetricExporter, AzureMonitorTraceExporter
from azure.servicebus import ServiceBusClient, ServiceBusMessage
from opentelemetry import metrics as otel_metrics
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from emh.adapters.cargowise.export_reader import ReadModelLoader
from emh.adapters.graph.client import GraphReader
from emh.adapters.graph.subscriptions import SubscriptionWriter
from emh.adapters.sql.azure import AzureSqlStore
from emh.adapters.sql.state import receiving_state
from emh.adapters.sql.store import SqlCursors, SqlDeltaRuns, SqlJournal, SqlStore
from emh.app import handlers, probe, sweeps, worker
from emh.app import writers as app_writers
from emh.app.settings import AppSettings, from_env
from emh.app.subscriptions import Keeper, KeeperSettings
from emh.app.wake import decode, encode, message_id, stamp
from emh.app.webhook import Request, Response, Settings, Webhook, client_state
from emh.domain.enums import Effect
from emh.effects.dispatch import Dispatcher
from emh.effects.fence import LeasePolicy
from emh.effects.outbox import Admission
from emh.inbound.capture import Capture
from emh.inbound.pipeline import Receiver
from emh.measure.charter import Measurement
from emh.obs.alarms import AlarmLog
from emh.obs.metrics import OtelMetrics
from emh.obs.telemetry import OtelLogHandler, RedactingLogExporter, RedactingSpanExporter
from emh.ports.effects import EffectTarget
from emh.ports.queue import QueueError, Wake, WakeReason
from emh.ports.store import StoreUnavailableError

APP_DIR = Path(__file__).resolve().parent  # a relative EMH_RECEIVING_DIR is read from the deployed package
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
SERVICE_BUS_SCOPE = "https://servicebus.azure.net/.default"
TIMER = "0 */5 * * * *"  # every five minutes: subscriptions, freshness, wake-ups
SWEEP = "*/30 * * * * *"
DEADLINES = "30 */5 * * * *"  # every five minutes, half a minute after the timer
SCORECARD = "0 */10 * * * *"  # every ten minutes; the run itself decides whether a week's Monday 08:00 has come

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
log = logging.getLogger("emh.functions")


class NotWiredError(RuntimeError):
    """A function whose store or configuration is not set in this deployment (O16, O28)."""


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


class ServiceBusWakeQueue:
    """The `WakeQueue` port on Service Bus: the mailbox is the session, the wake-up's hash its message ID."""

    def __init__(self, sender: Any, message: Any) -> None:
        self._sender = sender
        self._message = message  # azure.servicebus.ServiceBusMessage, passed in so the tests need no namespace

    def send(self, wakes: Sequence[Wake]) -> None:
        batch = [
            self._message(encode(w), session_id=w.mailbox, message_id=w.message_id, content_type="application/json")
            for w in wakes
        ]
        try:
            self._sender.send_messages(batch)
        except Exception as exc:  # the SDK's errors carry the namespace in their text; only the type is kept
            raise QueueError(type(exc).__name__) from None


@dataclass
class Parts:
    settings: AppSettings
    webhook: Webhook
    keeper: Keeper
    queue: ServiceBusWakeQueue
    alarms: AlarmLog
    metrics: OtelMetrics
    reader: GraphReader
    token: Callable[[], str]  # Graph's token for the runtime identity: the effect writers sign in with it (C7)


def telemetry(settings: AppSettings, credential: Any) -> Any:
    """OpenTelemetry with V2's redaction before Azure Monitor; returns the meter for the metrics port. Application
    Insights takes Entra ID only (`DisableLocalAuth`), so each exporter signs in with the runtime identity."""
    if settings.monitor_connection is None:
        return otel_metrics.get_meter("emh")
    connection = settings.monitor_connection
    tracer = TracerProvider()
    tracer.add_span_processor(
        BatchSpanProcessor(RedactingSpanExporter(AzureMonitorTraceExporter(connection_string=connection, credential=credential)))
    )
    logs = LoggerProvider()
    logs.add_log_record_processor(
        BatchLogRecordProcessor(
            RedactingLogExporter(AzureMonitorLogExporter(connection_string=connection, credential=credential))
        )
    )
    root = logging.getLogger("emh")
    root.addHandler(OtelLogHandler(logs, logging.INFO))
    root.setLevel(logging.INFO)
    reader = PeriodicExportingMetricReader(AzureMonitorMetricExporter(connection_string=connection, credential=credential))
    return MeterProvider(metric_readers=[reader]).get_meter("emh")


@cache
def parts() -> Parts:
    settings = from_env(dict(os.environ))
    credential = ManagedIdentityCredential(client_id=settings.identity_client_id)
    alarms = AlarmLog(logging.getLogger("emh.alarms"))
    metrics = OtelMetrics(telemetry(settings, credential))
    sender = ServiceBusClient(settings.namespace, credential).get_queue_sender(settings.queue)
    queue = ServiceBusWakeQueue(sender, ServiceBusMessage)
    hook = Webhook(Settings(settings.tenant, settings.mailboxes, settings.secret, settings.previous), queue, alarms, metrics)
    writer = SubscriptionWriter(lambda: credential.get_token(GRAPH_SCOPE).token)
    keeper_settings = KeeperSettings(
        settings.mailboxes,
        settings.notification_url,
        settings.lifecycle_url,
        lambda code: client_state(settings.secret, settings.tenant, code),
    )
    reader = GraphReader(lambda: credential.get_token(GRAPH_SCOPE).token)
    token = lambda: credential.get_token(GRAPH_SCOPE).token  # noqa: E731 - the same sign-in as the reader's
    return Parts(settings, hook, Keeper(writer, keeper_settings, alarms, metrics), queue, alarms, metrics, reader, token)


def http(answer: Response) -> func.HttpResponse:
    return func.HttpResponse(
        answer.body,
        status_code=answer.status,
        mimetype=answer.content_type.split(";")[0],
        charset="utf-8",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


def request(req: func.HttpRequest) -> Request:
    return Request(req.method.upper(), dict(req.params), req.get_body())


@app.route(route="graph/notify", methods=["POST"])
def webhook(req: func.HttpRequest) -> func.HttpResponse:
    return http(parts().webhook.notify(request(req), now()))


@app.route(route="graph/lifecycle", methods=["POST"])
def lifecycle(req: func.HttpRequest) -> func.HttpResponse:
    return http(parts().webhook.lifecycle(request(req), now()))


@app.route(route="ops/rbac-probe", methods=["GET"], auth_level=func.AuthLevel.ADMIN)
def rbac_probe(req: func.HttpRequest) -> func.HttpResponse:
    """T3 from the runtime identity; the admin key only. 200 when every verdict is the expected one, else 409."""
    del req
    p = parts()
    results = probe.rbac(p.reader.get_json, p.settings.mailboxes, p.settings.control)
    body = json.dumps([{"code": r.code, "expected": r.expected, "found": r.found, "error": r.error} for r in results])
    status = 200 if results and all(r.passed for r in results) else 409
    return func.HttpResponse(body, status_code=status, mimetype="application/json", headers={"Cache-Control": "no-store"})


def open_store(settings: AppSettings) -> SqlStore:
    """A connection of its own for one invocation: invocations run side by side, and a connection is not shared."""
    if settings.sql_server is None or settings.sql_database is None or settings.identity_client_id is None:
        raise NotWiredError("the SQL store needs EMH_SQL_SERVER, EMH_SQL_DATABASE and AZURE_CLIENT_ID (O16)")
    return AzureSqlStore.connect(settings.sql_server, settings.sql_database, settings.identity_client_id)


def reach_store(p: Parts, key: str) -> SqlStore:
    """`open_store`, raising `store.unavailable` with the key (a mailbox, or the run's hash) when it cannot connect."""
    try:
        return open_store(p.settings)
    except StoreUnavailableError:
        p.alarms.alarm("store.unavailable", key)
        raise


def receiving_folder(value: str) -> Path:
    """EMH_RECEIVING_DIR: absolute, or relative to the deployed package, where the release puts the reviewed files."""
    folder = Path(value)
    return folder if folder.is_absolute() else APP_DIR / folder


def receiving_path() -> Path:
    folder = parts().settings.receiving_dir
    if folder is None:
        raise NotWiredError("the page worker needs EMH_RECEIVING_DIR, the receiving configuration of Kinward Freight (O28)")
    return receiving_folder(folder)


@cache
def configuration() -> worker.Configuration:
    conf = worker.Configuration.load(receiving_path())
    log.info("worker.configuration", extra={"emh": {"digest": conf.digest}})  # the digest the change record names
    return conf


@cache
def measurement() -> Measurement:
    """The charter and the metric catalog from the receiving folder, with a digest of their own (C6 v1)."""
    found = Measurement.load(receiving_path())
    log.info("scorecard.configuration", extra={"emh": {"digest": found.digest}})
    return found


def readmodel_in_force(p: Parts, store: SqlStore, key: str) -> Any | None:
    """The stored read model brought back into force; None, after the loader's alarm or `store.unavailable`, if none."""
    loader = ReadModelLoader(p.alarms, snapshots=store)
    try:
        refused = loader.restore()
    except StoreUnavailableError:
        p.alarms.alarm("store.unavailable", key)
        return None
    if refused is not None or loader.current is None:
        log.warning("worker.no_readmodel")  # the loader's alarm names the reason; the next run tries again
        return None
    return loader.current.readmodel


def timer_inputs(p: Parts, store: SqlStore | None, run: str) -> handlers.ReadModelAge:
    """The age of the snapshot in force, when the store and the receiving configuration are both there."""
    fallback = handlers.ReadModelAge(None, dt.timedelta(minutes=60))
    if store is None:
        return fallback
    try:
        return worker.readmodel_age(store, configuration())
    except NotWiredError:
        return fallback
    except StoreUnavailableError:
        p.alarms.alarm("store.unavailable", run)
        return fallback


@app.timer_trigger(arg_name="timer", schedule=TIMER, run_on_startup=False, use_monitor=True)
def delta_timer(timer: func.TimerRequest) -> None:
    if timer.past_due:
        log.warning("timer.past_due")
    p = parts()
    at = now()
    run = message_id("TIMER", WakeReason.TIMER, stamp(at))
    mailboxes = handlers.Mailboxes(p.settings.mailboxes, p.settings.frozen)
    store: SqlStore | None = None
    if p.settings.page_worker:  # the store is watched only while the worker is meant to read (EMH_PAGE_WORKER)
        try:
            store = reach_store(p, run)
        except (NotWiredError, StoreUnavailableError):
            store = None  # not configured, or alarmed: the subscriptions and the wake-ups need no database
    try:
        report = handlers.delta_timer(
            keeper=p.keeper,
            queue=p.queue,
            runs=None if store is None else SqlDeltaRuns(store),
            mailboxes=mailboxes,
            readmodel=timer_inputs(p, store, run),
            alarms=p.alarms,
            metrics=p.metrics,
            at=at,
        )
    finally:
        if store is not None:
            store.close()
    log.info("timer.done", extra={"emh": {"count": len(report.woken), "items": len(report.subscriptions.created)}})


def admission(settings: AppSettings) -> Admission:
    """Only the effects whose writer passed its tenant test are dispatchable (EMH_WRITERS, C7; O18, O19)."""
    return Admission(settings.mode, settings.stages, settings.writers)


def wired(p: Parts, store: SqlStore) -> dict[Effect, EffectTarget]:
    """The writers of EMH_WRITERS. The draft writer composes its text from the read model in force: without one it is
    not wired, and the draft rows wait for the next sweep."""
    if not p.settings.writers:
        return {}
    conf = configuration()
    readmodel = readmodel_in_force(p, store, "SWEEP") if Effect.DRAFT_CREATE in p.settings.writers else None
    compose = (
        None if readmodel is None else app_writers.composer(store, conf.config, readmodel, conf.settings.draft.portal_hint_url)
    )
    return app_writers.targets(
        p.settings,
        p.token,
        locate=app_writers.locator(store),
        names=app_writers.category_names(conf.template),
        compose=compose,
        clock=time.monotonic,  # the deadline of one call to Graph (EM25 G-F114)
    )


@app.service_bus_queue_trigger(
    arg_name="message", connection="SERVICEBUS", queue_name="%EMH_WAKE_QUEUE%", is_sessions_enabled=True
)
def delta_page_worker(message: func.ServiceBusMessage) -> None:
    wake = decode(message.get_body(), str(message.message_id), str(message.session_id))  # refuses what is not a wake-up
    p = parts()
    conf = configuration()
    store = reach_store(p, wake.mailbox)  # the host retries the wake-up; the timer sends the next one anyway
    try:
        readmodel = readmodel_in_force(p, store, wake.mailbox)
        if readmodel is None:
            return
        source = worker.mail_source(p.reader, p.settings.mailboxes, int(conf.config["caps"]["mime_bytes"]))

        def build(mail: worker.Mail) -> Receiver:
            return worker.build_receiver(conf, readmodel, receiving_state(store), mail=mail, clock=now)

        filing_on = bool(conf.config["steps"]["IN8"])
        prepare = worker.item_steps(
            receiver=build,
            source=source,
            reader=p.reader,
            registry=p.settings.mailboxes,
            store=store,
            admission=admission(p.settings),
            clock=now,
            file=worker.filer(conf, readmodel, store, admission=admission(p.settings), alarms=p.alarms, clock=now)
            if filing_on
            else None,
            remember=store.remember,
        )
        capture = Capture(
            p.reader,
            SqlJournal(store),
            SqlCursors(store),
            p.settings.mailboxes,
            atomic=store.transaction,
            prepare=handlers.guarded(prepare, p.alarms),
        )
        report = handlers.delta_page_worker(
            wake=wake,
            capture=capture,
            keeper=p.keeper,
            runs=SqlDeltaRuns(store),
            mailboxes=handlers.Mailboxes(p.settings.mailboxes, p.settings.frozen),
            alarms=p.alarms,
            metrics=p.metrics,
            clock=now,
        )
        log.info("worker.done", extra={"emh": {"count": sum(r.handled for rs in report.results.values() for r in rs)}})
    finally:
        store.close()


@app.timer_trigger(arg_name="timer", schedule=SWEEP, run_on_startup=False, use_monitor=False)
def outbox_sweeper(timer: func.TimerRequest) -> None:
    if timer.past_due:
        log.warning("timer.past_due")
    p = parts()
    store = reach_store(p, message_id("SWEEP", WakeReason.TIMER, stamp(now())))
    try:
        dispatcher = Dispatcher(
            store,
            wired(p, store),
            p.alarms,
            admission=admission(p.settings),
            lease=LeasePolicy(lease_seconds=120),
            clock=now,
            wait=time.sleep,
            frozen=p.settings.frozen,
        )
        report = handlers.outbox_sweeper(dispatcher=dispatcher, database=store, alarms=p.alarms, metrics=p.metrics, at=now())
        log.info("sweeper.done", extra={"emh": {"count": sum(report.outcomes.values())}})
    finally:
        store.close()


CONFIG_ERRORS = (NotWiredError, worker.ConfigurationError, ValueError, OSError, yaml.YAMLError)


def sweep_inputs(p: Parts, run: str) -> tuple[worker.Configuration, SqlStore] | None:
    """The receiving configuration and a store for a sweep; None, after `config.missing`, when either is not there.
    A database that cannot be reached raises `store.unavailable` in `reach_store` instead."""
    try:
        conf = configuration()
        return conf, reach_store(p, run)
    except CONFIG_ERRORS:  # nothing to sweep with: say so every run until it is there (EM22 G-F86)
        p.alarms.alarm(sweeps.CONFIG_MISSING, run)
        return None


@app.timer_trigger(arg_name="timer", schedule=DEADLINES, run_on_startup=False, use_monitor=True)
def deadline_sweeper(timer: func.TimerRequest) -> None:
    if timer.past_due:
        log.warning("timer.past_due")
    p = parts()
    at = now()
    run = message_id("DEADLINES", WakeReason.TIMER, stamp(at))
    inputs = sweep_inputs(p, run)
    if inputs is None:
        return
    conf, store = inputs
    try:
        report = sweeps.deadline_sweep(
            store=store, conf=conf, admission=admission(p.settings), alarms=p.alarms, metrics=p.metrics, at=at
        )
        log.info("deadlines.done", extra={"emh": {"count": report.looked_at}})
    except StoreUnavailableError:  # the next run sweeps again; each mailbox's transaction is whole or absent
        p.alarms.alarm("store.unavailable", run)
    finally:
        store.close()


@app.timer_trigger(arg_name="timer", schedule=SCORECARD, run_on_startup=False, use_monitor=True)
def scorecard_sweeper(timer: func.TimerRequest) -> None:
    if timer.past_due:
        log.warning("timer.past_due")
    p = parts()
    at = now()
    run = message_id("SCORECARD", WakeReason.TIMER, stamp(at))
    inputs = sweep_inputs(p, run)
    if inputs is None:
        return
    conf, store = inputs
    try:
        try:
            found = measurement()
        except CONFIG_ERRORS:  # MeasurementError is a ValueError: the charter or the catalog (EM22 G-F86)
            p.alarms.alarm(sweeps.CHARTER_INVALID, run)
            return
        readmodel = readmodel_in_force(p, store, run)
        if readmodel is None:
            return
        report = sweeps.scorecard_sweep(
            store=store,
            conf=conf,
            measurement=found,
            readmodel=readmodel,
            exported_at=worker.readmodel_age(store, conf).exported,
            runs=SqlDeltaRuns(store),
            mailboxes=handlers.Mailboxes(p.settings.mailboxes, p.settings.frozen),
            admission=admission(p.settings),
            alarms=p.alarms,
            metrics=p.metrics,
            at=at,
        )
        log.info("scorecard.done", extra={"emh": {"count": len(report.recorded), "items": report.remaining}})
    except StoreUnavailableError:  # a week recorded before the break stays; the next run records the rest
        p.alarms.alarm("store.unavailable", run)
    finally:
        store.close()
