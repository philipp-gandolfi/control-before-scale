"""C5: the delta timer, the page worker and the outbox sweeper, without Azure (Design 0.4 and 5.9)."""

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass, field

import pytest
from app_support import (
    AT,
    LIFECYCLE_URL,
    MAILBOX,
    MAILBOX_ID,
    NOTIFY_URL,
    OTHER,
    OTHER_ID,
    SUBSCRIPTION,
    FakeAlarms,
    FakeQueue,
    FakeSub,
    FakeSubscriptionApi,
    RecordingMetrics,
    inbox,
)

from emh.adapters.memory import MemoryCursors, MemoryDeltaRuns, MemoryJournal
from emh.app import handlers, wake
from emh.app.handlers import Mailboxes, ReadModelAge
from emh.app.subscriptions import Keeper, KeeperSettings
from emh.effects.dispatch import Outcome
from emh.inbound.capture import Capture, RunResult, RunStatus, Step
from emh.inbound.ports import DeniedError, Item, Page, SyncStateNotFoundError, UnknownSourceError
from emh.ports.queue import WakeReason
from emh.ports.store import KeyCollisionError, StoreUnavailableError

ITEM = Item("AAMkAD-MODEL-1=", "CQ-MODEL-1", "2026-11-29T13:59:00Z")


@dataclass
class ScriptedReader:
    pages: list[Page | Exception] = field(default_factory=list)

    def delta_page(self, _mailbox: str, _folder: str, _link: str | None) -> Page:
        step = self.pages.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    def mime(self, _mailbox: str, _immutable_id: str, _max_bytes: int) -> bytes | None:
        return b""


@dataclass
class World:
    capture: Capture
    keeper: Keeper
    runs: MemoryDeltaRuns
    alarms: FakeAlarms
    metrics: RecordingMetrics
    api: FakeSubscriptionApi
    handled: list[tuple[str, str]]


def _steps(handle: Callable[[str, Item], None]) -> Callable[[str, Item], Step]:
    """A one-step pipeline as capture's `prepare`: nothing to read first."""
    return lambda code, item: lambda: handle(code, item)


def _world(*pages: Page | Exception, registry: dict[str, str] | None = None) -> World:
    handled: list[tuple[str, str]] = []
    alarms, metrics, api, runs = FakeAlarms(), RecordingMetrics(), FakeSubscriptionApi(), MemoryDeltaRuns()
    capture = Capture(
        ScriptedReader(list(pages)),
        MemoryJournal(),
        MemoryCursors(),
        {MAILBOX: MAILBOX_ID, OTHER: OTHER_ID} if registry is None else registry,
        prepare=handlers.guarded(_steps(lambda code, item: handled.append((code, item.immutable_id))), alarms),
    )
    settings = KeeperSettings({MAILBOX: MAILBOX_ID, OTHER: OTHER_ID}, NOTIFY_URL, LIFECYCLE_URL, lambda _c: "ab" * 32)
    return World(capture, Keeper(api, settings, alarms, metrics), runs, alarms, metrics, api, handled)


MAILBOXES = Mailboxes({MAILBOX: MAILBOX_ID, OTHER: OTHER_ID})


def _work(
    world: World, reason: WakeReason = WakeReason.NOTIFIED, mailboxes: Mailboxes = MAILBOXES, mailbox: str = MAILBOX
) -> handlers.WorkerReport:
    w = (
        wake.timer(mailbox, AT)
        if reason is WakeReason.TIMER
        else (
            wake.notified(mailbox, "created", "r", AT)
            if reason is WakeReason.NOTIFIED
            else wake.lifecycle(mailbox, reason, SUBSCRIPTION, "e", AT)
        )
    )
    return handlers.delta_page_worker(
        wake=w,
        capture=world.capture,
        keeper=world.keeper,
        runs=world.runs,
        mailboxes=mailboxes,
        alarms=world.alarms,
        metrics=world.metrics,
        clock=lambda: AT,
    )


def test_a_wake_up_runs_a_delta_round_and_records_it() -> None:
    world = _world(Page((ITEM,), None, "https://graph.microsoft.com/v1.0/delta?$deltatoken=1"))
    report = _work(world)
    assert [r.status for r in report.results["inbox"]] == [RunStatus.COMPLETE]
    assert world.handled == [(MAILBOX, "AAMkAD-MODEL-1=")]
    assert world.runs.last(MAILBOX, ("inbox",)) == AT
    assert world.metrics.recorded == [("emh.capture.lag_s", 60.0, {"mailbox": MAILBOX})]
    assert world.alarms.raised == []


@pytest.mark.parametrize(
    ("step", "code"),
    [
        (DeniedError("403"), "capture.denied"),
        (UnknownSourceError("418"), "capture.unknown_source_error"),
        (SyncStateNotFoundError("410"), "capture.resync"),
    ],
)
def test_a_run_that_needs_a_person_alarms(step: Exception, code: str) -> None:
    world = _world(step)
    report = _work(world)
    assert world.alarms.raised == [(code, MAILBOX)]
    assert world.runs.last(MAILBOX, ("inbox",)) is None
    assert report.results["inbox"][0].status in (RunStatus.ALARM, RunStatus.RESYNC)


def test_a_mailbox_capture_does_not_know_alarms() -> None:
    world = _world(registry={})
    _work(world)
    assert world.alarms.raised == [("capture.mailbox_not_registered", MAILBOX)]


def test_an_item_that_crashes_twice_is_a_dead_letter_and_a_key_collision_alarms() -> None:
    world = _world(Page((ITEM,), None, "d"), Page((ITEM,), None, "d"))
    capture = world.capture

    def collide(_code: str, _item: Item) -> None:
        raise KeyCollisionError("MODEL")

    capture.prepare = handlers.guarded(_steps(collide), world.alarms)
    first = _work(world).results["inbox"][0]
    assert (first.status, first.reason) == (RunStatus.STAYED, "item_crashed")
    second = _work(world).results["inbox"][0]
    assert (second.status, second.dead) == (RunStatus.COMPLETE, 1)  # the page goes on past the dead item (EM20-17)
    codes = world.alarms.codes()
    assert codes == ["effect.key_collision", "effect.key_collision", "capture.dead_letter"]
    assert ("emh.capture.dead_letters", 1, {"mailbox": MAILBOX}) in world.metrics.recorded
    journal = capture.journal
    assert isinstance(journal, MemoryJournal)
    assert journal.dead_letters == [(MAILBOX, "inbox", ITEM.immutable_id, ITEM.received_at, "item_crashed_twice")]


@pytest.mark.parametrize(
    ("result", "codes"),
    [
        (RunResult(RunStatus.STAYED, reason="store_unavailable"), ["store.unavailable"]),
        (RunResult(RunStatus.COMPLETE, gone=2), ["capture.gone"]),
        (RunResult(RunStatus.STAYED, reason="transient"), []),
        (RunResult(RunStatus.STAYED, reason="item_crashed"), []),
    ],
)
def test_what_a_run_tells_on_call(result: RunResult, codes: list[str]) -> None:
    alarms, metrics = FakeAlarms(), RecordingMetrics()
    handlers._observe([result], MAILBOX, "inbox", runs=MemoryDeltaRuns(), alarms=alarms, metrics=metrics, at=AT)
    assert alarms.codes() == codes


def test_unknown_frozen_and_lifecycle_wake_ups() -> None:
    world = _world(Page((), None, "d"))
    assert _work(world, mailbox="UNKNOWN-HOU01").skipped == "not_registered"
    assert world.alarms.raised == [("capture.mailbox_not_registered", "UNKNOWN-HOU01")]
    frozen = Mailboxes({MAILBOX: MAILBOX_ID}, frozen=frozenset({MAILBOX}))
    assert _work(world, mailboxes=frozen).skipped == "frozen"
    world.api.live.append(FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(days=2)))
    report = _work(world, WakeReason.REAUTHORIZE)
    assert report.subscriptions is not None and report.subscriptions.reauthorized == [MAILBOX]
    assert world.api.calls == ["list", f"renew:{SUBSCRIPTION}"]  # one PATCH, never POST /reauthorize (G-F66)


def test_the_timer_keeps_subscriptions_alarms_stale_mailboxes_and_wakes_the_rest() -> None:
    world = _world()
    runs = world.runs
    runs.completed(MAILBOX, "inbox", AT - dt.timedelta(minutes=10))
    queue = FakeQueue()
    mailboxes = Mailboxes({MAILBOX: MAILBOX_ID, OTHER: OTHER_ID, "FROZEN-HOU01": OTHER_ID}, frozen=frozenset({"FROZEN-HOU01"}))
    report = handlers.delta_timer(
        keeper=world.keeper,
        queue=queue,
        runs=runs,
        mailboxes=mailboxes,
        readmodel=ReadModelAge(AT - dt.timedelta(minutes=90), dt.timedelta(minutes=60)),
        alarms=world.alarms,
        metrics=world.metrics,
        at=AT,
    )
    assert sorted(report.subscriptions.created) == sorted([MAILBOX, OTHER])
    assert report.stale == sorted([OTHER, "FROZEN-HOU01"])
    assert [c for c, _ in world.alarms.raised] == ["readmodel.stale", "capture.no_delta"]
    assert world.alarms.raised[1] == ("capture.no_delta", OTHER)
    assert ("emh.readmodel.age_s", 5400.0, {}) in world.metrics.recorded
    assert [(w.mailbox, w.reason) for w in queue.sent] == [(OTHER, WakeReason.TIMER), (MAILBOX, WakeReason.TIMER)]
    assert ("emh.capture.delta_age_s", 600.0, {"mailbox": MAILBOX}) in world.metrics.recorded
    queue.fail = True
    failed = handlers.delta_timer(
        keeper=world.keeper,
        queue=queue,
        runs=runs,
        mailboxes=mailboxes,
        readmodel=ReadModelAge(None, dt.timedelta(minutes=60)),
        alarms=world.alarms,
        metrics=world.metrics,
        at=AT,
    )
    assert not failed.queued
    assert world.alarms.raised[-1][0] == "webhook.queue"


class DownRuns:
    def completed(self, _mailbox: str, _folder: str, _at: dt.datetime) -> None:
        raise StoreUnavailableError("delta.update: OperationalError")

    def last(self, _mailbox: str, _folders: object) -> dt.datetime | None:
        raise StoreUnavailableError("delta.of: OperationalError")


def test_the_timer_without_its_database_alarms_and_still_wakes_every_mailbox() -> None:
    world, queue = _world(), FakeQueue()
    report = handlers.delta_timer(
        keeper=world.keeper,
        queue=queue,
        runs=DownRuns(),
        mailboxes=MAILBOXES,
        readmodel=ReadModelAge(None, dt.timedelta(minutes=60)),
        alarms=world.alarms,
        metrics=world.metrics,
        at=AT,
    )
    assert world.alarms.codes() == ["store.unavailable"]  # freshness unknown is an alarm, never "all fresh"
    assert report.stale == [] and sorted(w.mailbox for w in queue.sent) == sorted([MAILBOX, OTHER])
    assert sorted(report.subscriptions.created) == sorted([MAILBOX, OTHER])


@dataclass
class FakeDispatcher:
    outcomes: list[Outcome]
    held_rows: tuple[int, dt.datetime | None]

    def sweep(self, limit: int = 100) -> list[Outcome]:
        return self.outcomes[:limit]

    def held(self) -> tuple[int, dt.datetime | None]:
        return self.held_rows


@dataclass
class FakeDatabase:
    offset: dt.timedelta

    def database_time(self) -> dt.datetime:
        return AT + self.offset


def test_the_sweeper_measures_the_clock_then_sweeps() -> None:
    alarms, metrics = FakeAlarms(), RecordingMetrics()
    dispatcher = FakeDispatcher(
        [Outcome("a" * 64, "confirmed", 1), Outcome("b" * 64, "confirmed", 1), Outcome("c" * 64, "deferred", 0)],
        (3, AT - dt.timedelta(minutes=10)),
    )
    report = handlers.outbox_sweeper(
        dispatcher=dispatcher,
        database=FakeDatabase(dt.timedelta(seconds=-3)),
        alarms=alarms,
        metrics=metrics,
        at=AT,
    )
    assert report.outcomes == {"confirmed": 2, "deferred": 1}
    assert report.skew_s == 3.0
    assert alarms.codes() == ["clock.skew"]
    assert metrics.recorded == [
        ("emh.clock.skew_s", 3.0, {}),
        ("emh.effects.outcomes", 2, {"status": "confirmed"}),
        ("emh.effects.outcomes", 1, {"status": "deferred"}),
        ("emh.outbox.held", 3, {}),
        ("emh.outbox.held_age_s", 600.0, {}),
    ]
    quiet = handlers.outbox_sweeper(
        dispatcher=FakeDispatcher([], (0, None)),
        database=FakeDatabase(dt.timedelta(seconds=1)),
        alarms=alarms,
        metrics=metrics,
        at=AT,
    )
    assert quiet.outcomes == {} and alarms.codes() == ["clock.skew"]
    assert metrics.recorded[-1] == ("emh.outbox.held_age_s", 0.0, {})


def test_a_fresh_read_model_only_reports_its_age() -> None:
    world = _world()
    handlers.delta_timer(
        keeper=world.keeper,
        queue=FakeQueue(),
        runs=None,
        mailboxes=MAILBOXES,
        readmodel=ReadModelAge(AT - dt.timedelta(minutes=30), dt.timedelta(minutes=60)),
        alarms=world.alarms,
        metrics=world.metrics,
        at=AT,
    )
    assert world.alarms.codes() == []  # no store yet (O16): no freshness is judged, no mailbox is called stale
    assert ("emh.readmodel.age_s", 1800.0, {}) in world.metrics.recorded
