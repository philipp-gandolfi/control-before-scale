"""What the Functions do (Design 0.4 and 5.9), without Azure: the Functions host only passes the time and the trigger.

- `delta_timer`: keeps the subscriptions, alarms for a mailbox without a recent delta round (`capture.no_delta`) and
  for a read model older than its limit (`readmodel.stale`), and wakes every registered mailbox that is not frozen,
  so a mailbox that sends no notification is still read. A database it cannot reach is `store.unavailable`; the
  subscriptions and the wake-ups go on without it (C5 v4).
- `delta_page_worker`: one wake-up of one mailbox (its Service Bus session): a lifecycle action if the wake-up asks
  for one, then a delta round per folder. A run's status becomes an alarm where a person must look: a dead-lettered
  item (`capture.dead_letter`), a message gone before it was read (`capture.gone`), the database out of reach
  (`store.unavailable`).
- `outbox_sweeper`: the host's offset from the database's clock first (O21), then a dispatcher sweep.
Each records its metrics from the catalog and runs under one correlation ID.
"""

import datetime as dt
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from emh.app import wake as wakes
from emh.app.subscriptions import Keeper, KeepReport
from emh.effects.dispatch import Dispatcher
from emh.inbound.capture import Capture, RunResult, RunStatus, Step, freshness_alarms
from emh.inbound.ports import DeltaRuns, Item
from emh.obs import logs
from emh.obs.metrics import Metrics
from emh.ports.effects import Alarms
from emh.ports.queue import QueueError, Wake, WakeQueue, WakeReason
from emh.ports.store import DatabaseClock, KeyCollisionError, StoreUnavailableError

CAPTURE_ALARMS = {
    "denied": "capture.denied",
    "unknown_source_error": "capture.unknown_source_error",
    "mailbox_not_registered": "capture.mailbox_not_registered",
}
MAX_SKEW_S = 2.0  # the lease inequality assumes it (O21)


@dataclass(frozen=True, slots=True)
class Mailboxes:
    registered: Mapping[str, str]  # business code -> directory object ID
    frozen: frozenset[str] = frozenset()
    folders: tuple[str, ...] = ("inbox",)
    delta_window: dt.timedelta = dt.timedelta(minutes=30)


@dataclass(slots=True)
class TimerReport:
    subscriptions: KeepReport
    woken: list[str] = field(default_factory=list)
    stale: list[str] = field(default_factory=list)
    queued: bool = True


@dataclass(frozen=True, slots=True)
class ReadModelAge:
    exported: dt.datetime | None  # the snapshot in force (readmodel.v1 `snapshot.exported_at`); None before the first
    max_age: dt.timedelta  # config.v1 `readmodel.max_age_minutes`


def delta_timer(
    *,
    keeper: Keeper,
    queue: WakeQueue,
    runs: DeltaRuns | None,  # None until the SQL store is wired (O16): then no freshness is judged at all
    mailboxes: Mailboxes,
    readmodel: ReadModelAge,
    alarms: Alarms,
    metrics: Metrics,
    at: dt.datetime,
) -> TimerReport:
    run_id = wakes.message_id("TIMER", WakeReason.TIMER, wakes.stamp(at))
    with logs.correlation(run_id):
        report = TimerReport(keeper.keep(at))
        if readmodel.exported is not None:  # no snapshot at all is the loader's alarm, readmodel.absent
            metrics.record("emh.readmodel.age_s", max(0.0, (at - readmodel.exported).total_seconds()))
            if at - readmodel.exported > readmodel.max_age:
                alarms.alarm("readmodel.stale", run_id)
        if runs is not None:
            try:
                last = {code: runs.last(code, mailboxes.folders) for code in mailboxes.registered}
            except StoreUnavailableError:  # freshness unknown is an alarm of its own, never a zero
                alarms.alarm("store.unavailable", run_id)
            else:
                for code, when in sorted(last.items()):
                    if when is not None:
                        metrics.record("emh.capture.delta_age_s", (at - when).total_seconds(), mailbox=code)
                report.stale = freshness_alarms(last, mailboxes.registered, at, mailboxes.delta_window)
                for code in report.stale:
                    if code not in mailboxes.frozen:
                        alarms.alarm("capture.no_delta", code)
        report.woken = sorted(set(mailboxes.registered) - mailboxes.frozen)
        try:
            queue.send([wakes.timer(code, at) for code in report.woken])
        except QueueError:
            report.queued = False
            alarms.alarm("webhook.queue", run_id)
        return report


@dataclass(slots=True)
class WorkerReport:
    results: dict[str, list[RunResult]] = field(default_factory=dict)
    subscriptions: KeepReport | None = None
    skipped: str | None = None


def delta_page_worker(
    *,
    wake: Wake,
    capture: Capture,
    keeper: Keeper,
    runs: DeltaRuns,
    mailboxes: Mailboxes,
    alarms: Alarms,
    metrics: Metrics,
    clock: Callable[[], dt.datetime],
) -> WorkerReport:
    """One wake-up. The clock is the host's; the run's times come from it, its decisions do not."""
    report = WorkerReport()
    with logs.correlation(wake.message_id):
        if wake.mailbox not in mailboxes.registered:
            alarms.alarm("capture.mailbox_not_registered", wake.mailbox)
            report.skipped = "not_registered"
            return report
        if wake.mailbox in mailboxes.frozen:
            report.skipped = "frozen"
            return report
        if wake.subscription is not None and wake.reason in (WakeReason.REAUTHORIZE, WakeReason.RECREATE):
            report.subscriptions = keeper.lifecycle(wake.mailbox, wake.reason, wake.subscription, clock())
        for folder in mailboxes.folders:
            results = capture.run_round(wake.mailbox, folder)
            report.results[folder] = results
            _observe(results, wake.mailbox, folder, runs=runs, alarms=alarms, metrics=metrics, at=clock())
    return report


def guarded(prepare: Callable[[str, Item], Step], alarms: Alarms) -> Callable[[str, Item], Step]:
    """The pipeline as capture calls it: a key-hash collision alarms before the item fails (Design 3.3, 5.9)."""

    def run(code: str, item: Item) -> Step:
        step = prepare(code, item)

        def guarded_step() -> None:
            try:
                step()
            except KeyCollisionError:
                alarms.alarm("effect.key_collision", code)
                raise

        return guarded_step

    return run


def _observe(
    results: Sequence[RunResult], mailbox: str, folder: str, *, runs: DeltaRuns, alarms: Alarms, metrics: Metrics, at: dt.datetime
) -> None:
    for result in results:
        if result.status is RunStatus.ALARM:
            alarms.alarm(CAPTURE_ALARMS.get(result.reason or "", "capture.unknown_source_error"), mailbox)
        elif result.status is RunStatus.RESYNC:
            alarms.alarm("capture.resync", mailbox)
        elif result.reason == "store_unavailable":
            alarms.alarm("store.unavailable", mailbox)
        if result.dead:
            alarms.alarm("capture.dead_letter", mailbox)
            metrics.record("emh.capture.dead_letters", result.dead, mailbox=mailbox)
        if result.gone:
            alarms.alarm("capture.gone", mailbox)
        if result.oldest is not None:
            received = dt.datetime.fromisoformat(result.oldest.replace("Z", "+00:00"))
            metrics.record("emh.capture.lag_s", max(0.0, (at - received).total_seconds()), mailbox=mailbox)
        if result.status is RunStatus.COMPLETE:
            runs.completed(mailbox, folder, at)


@dataclass(slots=True)
class SweepReport:
    outcomes: dict[str, int] = field(default_factory=dict)
    skew_s: float = 0.0


def outbox_sweeper(
    *, dispatcher: Dispatcher, database: DatabaseClock, alarms: Alarms, metrics: Metrics, at: dt.datetime, limit: int = 100
) -> SweepReport:
    report = SweepReport()
    run_id = wakes.message_id("SWEEP", WakeReason.TIMER, wakes.stamp(at))
    with logs.correlation(run_id):
        report.skew_s = abs((at - database.database_time()).total_seconds())
        metrics.record("emh.clock.skew_s", report.skew_s)
        if report.skew_s > MAX_SKEW_S:
            alarms.alarm("clock.skew", run_id)
        for outcome in dispatcher.sweep(limit):
            report.outcomes[outcome.status] = report.outcomes.get(outcome.status, 0) + 1
        for status, count in sorted(report.outcomes.items()):
            metrics.record("emh.effects.outcomes", count, status=status)
        held, oldest = dispatcher.held()
        metrics.record("emh.outbox.held", held)
        metrics.record("emh.outbox.held_age_s", 0.0 if oldest is None else max(0.0, (at - oldest).total_seconds()))
    return report
