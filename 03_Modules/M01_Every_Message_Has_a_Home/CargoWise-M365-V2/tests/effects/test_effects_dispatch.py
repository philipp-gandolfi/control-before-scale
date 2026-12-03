"""The dispatcher's rules (Design 3.4, rules 3 to 8) in one process, against the lost-response fakes."""

import datetime as dt
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from effects_support import CASES, MAILBOX, WORKITEM, AlarmLog, Clock, admitting, intended, payload, ready, with_folder

from emh.adapters.fakes.targets import FakeWorld, targets
from emh.adapters.sql.sqlite import SqliteStore
from emh.domain.enums import Effect
from emh.effects.dispatch import Dispatcher, describe, native_hash
from emh.effects.fence import LeasePolicy, next_generation
from emh.ports.effects import CallUncertainError, EffectTarget, ReadKind, ReadResult

LEASE = LeasePolicy(30.0)


class Env:
    def __init__(self, tmp: Path) -> None:
        self.store = SqliteStore(tmp / "emh.sqlite")
        self.world = FakeWorld(tmp / "world.sqlite")
        self.clock = Clock()
        self.alarms = AlarmLog()
        self.waits: list[float] = []
        self.targets: dict[Effect, EffectTarget] = targets(self.world)
        ready(self.world)

    def dispatcher(self, targets: Mapping[Effect, EffectTarget] | None = None) -> Dispatcher:
        wired = targets or self.targets
        return Dispatcher(
            self.store, wired, self.alarms, admission=admitting(wired), lease=LEASE, clock=self.clock, wait=self.waits.append
        )

    def add(self, effect: Effect, **extra: Any) -> str:
        with_folder(self.world, effect)
        row = intended(effect)
        self.store.insert(row, payload(effect, **extra))
        return str(row["key_hash"])

    def row(self, key_hash: str) -> dict[str, Any]:
        got = self.store.get(key_hash)
        assert got is not None
        return dict(got.row)


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    e = Env(tmp_path)
    yield e
    e.store.close()
    e.world.db.close()


@pytest.mark.parametrize("effect", [e for e in CASES if e is not Effect.SCORECARD_MAIL_SEND])
def test_a_clean_call_publishes_with_one_call(env: Env, effect: Effect) -> None:
    if effect is Effect.FOLDER_RENAME:
        env.add(Effect.FOLDER_ENSURE)
        env.dispatcher().sweep()
    if effect is Effect.LIST_REVISE:
        env.add(Effect.LIST_CREATE)
        env.dispatcher().sweep()
    extra = _extra(env, effect)
    k = env.add(effect, **extra)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls, out.last_result) == ("published", 1, None)
    row = env.row(k)
    assert (row["status"], row["calls"], row["fence"]) == ("published", 1, 1)
    assert len(row["target_native_id_hash"]) == 64 and env.alarms.raised == []


def _extra(_env: Env, effect: Effect) -> dict[str, Any]:
    if effect is Effect.FOLDER_RENAME:
        return {"folder_label": intended(Effect.FOLDER_ENSURE)["key_label"]}
    if effect is Effect.LIST_REVISE:
        return {"item_label": intended(Effect.LIST_CREATE)["key_label"]}
    if effect is Effect.SCORECARD_MAIL_SEND:
        return {"draft_label": intended(Effect.SCORECARD_MAIL_DRAFT)["key_label"]}
    return {}


def test_a_rejected_call_ends_unknown_with_an_alarm_and_no_second_call(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "reject")
    k = env.add(Effect.DRAFT_CREATE)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls) == ("outcome_unknown", 1)
    assert env.row(k)["reconcile"] == {"attempts": 0, "last_result": "absent"}
    assert env.alarms.codes() == ["effect.rejected"] and env.world.calls() == 1


def test_a_lost_response_is_reconciled_by_the_same_generation(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "drop")
    k = env.add(Effect.DRAFT_CREATE)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls, out.last_result) == ("published", 1, ReadKind.PRESENT)
    assert env.waits == [0.0] and env.world.calls() == 1
    assert env.row(k)["reconcile"] == {"attempts": 1, "last_result": "present"}


def test_a_decisive_absence_allows_one_more_call_while_the_lease_holds(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "fail")
    k = env.add(Effect.DRAFT_CREATE)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls) == ("published", 2)
    assert env.row(k)["calls"] == 2 and env.world.calls() == 2


def test_without_room_for_a_second_call_the_row_goes_back(env: Env) -> None:
    """EM15 G-F36: after a decisive absence nothing has happened, so a lease too short for the second call gives the row
    back to the queue instead of to a person."""
    env.world.plan(Effect.DRAFT_CREATE, "fail")
    k = env.add(Effect.DRAFT_CREATE)

    def slow_wait(_seconds: float) -> None:
        env.clock.advance(31)

    d = Dispatcher(
        env.store, env.targets, env.alarms, admission=admitting(env.targets), lease=LEASE, clock=env.clock, wait=slow_wait
    )
    out = d.run(k)
    assert (out.status, out.calls) == ("deferred", 1) and env.alarms.raised == [] and env.world.calls() == 1
    assert (env.row(k)["status"], env.row(k)["calls"]) == ("intended", 0)
    assert env.dispatcher().run(k).status == "published" and env.world.calls() == 2


def test_a_second_uncertain_call_is_read_once_more(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "fail")
    k = env.add(Effect.DRAFT_CREATE)

    class Flaky:
        safe_to_repeat = False
        visibility_seconds = 0.0
        absence_is_decisive = True
        call_timeout_seconds = 0.0

        def __init__(self, inner: EffectTarget, kind: str) -> None:
            self.inner, self.kind, self.n = inner, kind, 0

        def call(self, action: Mapping[str, Any], p: Mapping[str, Any]) -> str:
            self.n += 1
            if self.n == 1:
                return self.inner.call(action, p)  # the planned failure: nothing applied
            if self.kind == "applied":
                self.inner.call(action, p)  # applied, response lost
            raise CallUncertainError("lost again")

        def read(self, action: Mapping[str, Any], p: Mapping[str, Any]) -> ReadResult:
            return self.inner.read(action, p)

    out = env.dispatcher({Effect.DRAFT_CREATE: Flaky(env.targets[Effect.DRAFT_CREATE], "applied")}).run(k)
    assert (out.status, out.calls) == ("published", 2) and env.row(k)["reconcile"]["attempts"] == 2
    env.world.plan(Effect.CATEGORY_SET, "fail")
    k2 = env.add(Effect.CATEGORY_SET)
    out2 = env.dispatcher({Effect.CATEGORY_SET: Flaky(env.targets[Effect.CATEGORY_SET], "lost")}).run(k2)
    assert (out2.status, out2.calls, out2.last_result) == ("outcome_unknown", 2, ReadKind.ABSENT)


def test_a_second_call_that_is_refused_ends_unknown(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "fail")
    k = env.add(Effect.DRAFT_CREATE)

    class RefuseSecond:
        safe_to_repeat = False
        visibility_seconds = 0.0
        absence_is_decisive = True
        call_timeout_seconds = 0.0

        def __init__(self) -> None:
            self.n = 0

        def call(self, action: Mapping[str, Any], p: Mapping[str, Any]) -> str:
            self.n += 1
            if self.n == 1:
                raise CallUncertainError("timeout")
            env.world.plan(Effect.DRAFT_CREATE, "reject")
            return env.targets[Effect.DRAFT_CREATE].call(action, p)

        def read(self, _action: Mapping[str, Any], _p: Mapping[str, Any]) -> ReadResult:
            return ReadResult(ReadKind.ABSENT)

    out = env.dispatcher({Effect.DRAFT_CREATE: RefuseSecond()}).run(k)
    assert (out.status, out.calls) == ("outcome_unknown", 2) and env.alarms.codes() == ["effect.rejected"]


@pytest.mark.parametrize(
    ("kind", "alarm"), [(ReadKind.UNREADABLE, "effect.outcome_unknown"), (ReadKind.SEVERAL, "reconcile.several")]
)
def test_an_unclear_read_ends_unknown_and_never_calls_again(env: Env, kind: ReadKind, alarm: str) -> None:
    class Unclear:
        safe_to_repeat = True
        visibility_seconds = 0.0
        absence_is_decisive = True
        call_timeout_seconds = 0.0

        def call(self, _action: Mapping[str, Any], _p: Mapping[str, Any]) -> str:
            raise CallUncertainError("timeout")

        def read(self, _action: Mapping[str, Any], _p: Mapping[str, Any]) -> ReadResult:
            return ReadResult(kind)

    k = env.add(Effect.CATEGORY_SET)
    out = env.dispatcher({Effect.CATEGORY_SET: Unclear()}).run(k)
    assert (out.status, out.calls, out.last_result) == ("outcome_unknown", 1, kind)
    assert env.alarms.codes() == [alarm]


def test_a_failing_read_counts_as_unreadable(env: Env) -> None:
    class Broken:
        safe_to_repeat = True
        visibility_seconds = 0.0
        absence_is_decisive = True
        call_timeout_seconds = 0.0

        def call(self, _action: Mapping[str, Any], _p: Mapping[str, Any]) -> str:
            raise CallUncertainError("timeout")

        def read(self, _action: Mapping[str, Any], _p: Mapping[str, Any]) -> ReadResult:
            raise OSError("the list request failed")

    k = env.add(Effect.EDOCS_ATTACH)
    out = env.dispatcher({Effect.EDOCS_ATTACH: Broken()}).run(k)
    assert (out.status, out.last_result) == ("outcome_unknown", ReadKind.UNREADABLE)  # a failed list is not a miss


def _stall(env: Env, effect: Effect, **extra: Any) -> str:
    """A predecessor claimed the row and made its call, whose response was lost; then it died."""
    k = env.add(effect, **extra)
    env.world.plan(effect, "drop")
    assert env.store.claim(k, fence=1, lease_until=LEASE.until(env.clock()), at=env.clock())
    stored = env.store.get(k)
    assert stored is not None
    with pytest.raises(CallUncertainError):
        env.targets[effect].call(stored.row, stored.payload)
    env.clock.advance(31)
    return k


def test_a_successor_publishes_on_a_positive_read_without_calling(env: Env) -> None:
    k = _stall(env, Effect.DRAFT_CREATE)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls) == ("published", 0)
    row = env.row(k)
    assert (row["calls"], row["fence"]) == (1, 2) and env.world.calls() == 1


def test_a_successor_never_repeats_a_call_that_is_not_safe(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    env.world.plan(Effect.DRAFT_CREATE, "fail")
    env.store.claim(k, fence=1, lease_until=LEASE.until(env.clock()), at=env.clock())
    stored = env.store.get(k)
    assert stored is not None
    with pytest.raises(CallUncertainError):
        env.targets[Effect.DRAFT_CREATE].call(stored.row, stored.payload)
    env.clock.advance(31)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls, out.last_result) == ("outcome_unknown", 0, ReadKind.ABSENT)
    assert env.world.calls() == 1 and env.alarms.codes() == ["effect.outcome_unknown"]


def test_a_successor_repeats_a_safe_call_once(env: Env) -> None:
    k = env.add(Effect.CATEGORY_SET)
    env.world.plan(Effect.CATEGORY_SET, "fail")
    env.store.claim(k, fence=1, lease_until=LEASE.until(env.clock()), at=env.clock())
    stored = env.store.get(k)
    assert stored is not None
    with pytest.raises(CallUncertainError):
        env.targets[Effect.CATEGORY_SET].call(stored.row, stored.payload)
    env.clock.advance(31)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls) == ("published", 1)
    assert env.row(k)["calls"] == 2 and env.world.labels(MAILBOX, WORKITEM) == ["W1"]


def test_a_successor_waits_for_the_lease(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    env.store.claim(k, fence=1, lease_until=LEASE.until(env.clock()), at=env.clock())
    assert env.dispatcher().run(k).status == "skipped"
    assert env.dispatcher().sweep() == []


def test_a_successor_that_loses_the_take_over_does_nothing(env: Env) -> None:
    k = _stall(env, Effect.DRAFT_CREATE)
    stale = env.store.get(k)
    assert stale is not None
    assert env.store.take_over(k, old_fence=1, fence=2, lease_until=LEASE.until(env.clock()), at=env.clock())

    class Store:
        def __getattr__(self, name: str) -> Any:
            return getattr(env.store, name)

        def get(self, _key_hash: str) -> Any:
            return stale

    d = Dispatcher(
        Store(), env.targets, env.alarms, admission=admitting(env.targets), lease=LEASE, clock=env.clock, wait=env.waits.append
    )  # type: ignore[arg-type]
    assert d.run(k).status == "skipped" and env.world.calls() == 1


def test_a_late_predecessor_writes_nothing(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)

    class Slow:
        safe_to_repeat = False
        visibility_seconds = 0.0
        absence_is_decisive = True
        call_timeout_seconds = 0.0

        def call(self, action: Mapping[str, Any], p: Mapping[str, Any]) -> str:
            env.clock.advance(31)  # the call outlives the lease; a successor takes over meanwhile
            assert env.store.take_over(k, old_fence=1, fence=2, lease_until=LEASE.until(env.clock()), at=env.clock())
            return env.targets[Effect.DRAFT_CREATE].call(action, p)

        def read(self, action: Mapping[str, Any], p: Mapping[str, Any]) -> ReadResult:
            return env.targets[Effect.DRAFT_CREATE].read(action, p)

    out = env.dispatcher({Effect.DRAFT_CREATE: Slow()}).run(k)
    assert out.status == "skipped" and env.row(k)["status"] == "calling" and env.row(k)["fence"] == 2
    assert env.alarms.codes() == ["effect.late_result"]  # it knows the draft exists: a person finds it by its label (G-F18)


def test_two_dispatchers_race_and_one_wins(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    stale = env.store.get(k)

    class Store:
        def __getattr__(self, name: str) -> Any:
            return getattr(env.store, name)

        def get(self, _key_hash: str) -> Any:
            return stale  # both read `intended` before either claimed

    a = Dispatcher(
        Store(), env.targets, env.alarms, admission=admitting(env.targets), lease=LEASE, clock=env.clock, wait=env.waits.append
    )  # type: ignore[arg-type]
    b = Dispatcher(
        Store(), env.targets, env.alarms, admission=admitting(env.targets), lease=LEASE, clock=env.clock, wait=env.waits.append
    )  # type: ignore[arg-type]
    assert [a.run(k).status, b.run(k).status] == ["published", "skipped"] and env.world.calls() == 1


def test_rows_that_are_done_or_unknown_are_left_alone(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    d = env.dispatcher()
    d.run(k)
    assert d.run(k).status == "skipped" and d.run("0" * 64).status == "skipped"


def test_an_effect_without_a_target_is_never_claimed(env: Env) -> None:
    """EM14 G-F22: such a row is not due, raises no alarm at every sweep, and waits for a target as it is."""
    k = env.add(Effect.DRAFT_CREATE)
    d = env.dispatcher({Effect.CATEGORY_SET: env.targets[Effect.CATEGORY_SET]})
    assert d.run(k).status == "skipped" and d.sweep() == [] and env.alarms.raised == []
    assert env.row(k)["status"] == "intended" and env.world.calls() == 0
    with pytest.raises(ValueError, match=r"without a target: draft\.create"):
        Dispatcher(
            env.store,
            {},
            env.alarms,
            admission=admitting({Effect.DRAFT_CREATE}),
            lease=LEASE,
            clock=env.clock,
            wait=env.waits.append,
        )


def test_the_wiring_refuses_teams_and_a_visibility_wait_beyond_the_lease(env: Env) -> None:
    with pytest.raises(ValueError, match="Teams"):
        env.dispatcher({Effect.TEAMS_POST: env.targets[Effect.DRAFT_CREATE]})

    class Slow:
        safe_to_repeat = False
        visibility_seconds = 30.0
        absence_is_decisive = True
        call_timeout_seconds = 0.0

        def call(self, _action: Mapping[str, Any], _p: Mapping[str, Any]) -> str:
            return "x"

        def read(self, _action: Mapping[str, Any], _p: Mapping[str, Any]) -> ReadResult:
            return ReadResult(ReadKind.ABSENT)

    with pytest.raises(ValueError, match="not below the lease"):
        env.dispatcher({Effect.DRAFT_CREATE: Slow()})
    with pytest.raises(ValueError, match="positive"):
        LeasePolicy(0)
    with pytest.raises(ValueError, match="negative"):
        next_generation(-1)


def test_the_target_id_is_stored_only_as_its_hash(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    env.dispatcher().run(k)
    native = f"{MAILBOX}/draft/1"
    assert env.row(k)["target_native_id_hash"] == native_hash(native)
    dump = env.store._db.execute("SELECT * FROM action").fetchall()
    assert native not in repr(dump)


def test_an_outcome_is_logged_without_ids(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    out = env.dispatcher().run(k)
    assert describe(out) == {"key_hash": k, "status": "published", "calls": 1, "last_result": None}


def test_read_results_name_the_target_only_when_present() -> None:
    with pytest.raises(ValueError, match="present read"):
        ReadResult(ReadKind.PRESENT)
    with pytest.raises(ValueError, match="present read"):
        ReadResult(ReadKind.ABSENT, "x")


def test_the_sweep_takes_due_rows_in_order(env: Env) -> None:
    keys = [env.add(Effect.CATEGORY_SET), env.add(Effect.DRAFT_CREATE)]
    outs = env.dispatcher().sweep(limit=10)
    assert sorted(o.key_hash for o in outs) == sorted(keys) and {o.status for o in outs} == {"published"}
    assert env.clock() == env.clock.at and isinstance(env.clock(), dt.datetime)
