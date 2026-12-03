"""EM15, Reviewer B's re-check of C3 v2: one test or more per finding that C3 v3 adopts.

G-F36 to G-F44 name the findings; README decisions 90 to 98 say how each is fixed. G-F42 is tested in
`tests/static/test_never_delete.py`, G-F43 in `tests/effects/test_em14.py` (the adapter bug).
"""

import datetime as dt
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from dispatch_support import LEASE, OTHER_BOX, Env, Scripted, Wrapped
from effects_support import MAILBOX, T0, admitting, intended

from emh.adapters.sql.sqlite import utc_text
from emh.domain.enums import Effect, Mode
from emh.effects.dispatch import THROTTLE_GENERATIONS, Dispatcher, backoff, native_hash
from emh.effects.outbox import Admission
from emh.ports.effects import ReadResult
from emh.ports.store import content_keys


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    e = Env(tmp_path)
    yield e
    e.store.close()
    e.world.db.close()


class Planned:
    """The real fake of an effect, with another fault planned before each call."""

    safe_to_repeat = False
    visibility_seconds = 0.0
    absence_is_decisive = True
    call_timeout_seconds = 0.0

    def __init__(self, env: Env, effect: Effect, *faults: tuple[str, float]) -> None:
        self.env, self.effect, self.faults = env, effect, list(faults)
        self.inner = env.targets[effect]

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        if self.faults:
            kind, retry = self.faults.pop(0)
            self.env.world.plan(self.effect, kind, retry_after=retry)
        return self.inner.call(action, payload)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        return self.inner.read(action, payload)


def _items(env: Env) -> int:
    return int(env.world.db.execute("SELECT count(*) FROM item").fetchone()[0])


# --- G-F36: after a decisive absence nothing has happened -------------------------------------------------------------


def test_g_f36_a_decisive_absence_then_a_429_goes_back_and_creates_one_item(env: Env) -> None:
    k = env.add(Effect.LIST_CREATE)
    target = Planned(env, Effect.LIST_CREATE, ("fail", 0.0), ("throttle", 60.0))
    d = env.dispatcher({Effect.LIST_CREATE: target})
    assert d.run(k).status == "deferred" and env.alarms.raised == []
    assert (env.row(k)["status"], env.row(k)["calls"]) == ("intended", 0)  # the row says what happened: nothing
    env.clock.advance(60)
    assert [o.status for o in d.sweep()] == ["published"]
    assert _items(env) == 1 and env.world.calls(Effect.LIST_CREATE) == 3


def test_g_f36_a_successor_without_room_gives_a_safe_repeat_back(env: Env) -> None:
    k = env.add(Effect.CATEGORY_SET)
    assert env.store.claim(k, fence=1, lease_until=LEASE.until(T0), at=T0)  # the predecessor died before applying
    env.clock.advance(31)

    def take_over(key_hash: str, *, old_fence: int, fence: int, lease_until: dt.datetime, at: dt.datetime) -> bool:
        ok = env.store.take_over(key_hash, old_fence=old_fence, fence=fence, lease_until=lease_until, at=at)
        env.clock.advance(29)  # frozen right after the take-over
        return ok

    out = env.dispatcher(store=Wrapped(env.store, take_over=take_over)).run(k)  # type: ignore[arg-type]
    assert out.status == "deferred" and (env.row(k)["status"], env.row(k)["calls"]) == ("intended", 0)


# --- G-F37: a target that keeps throttling ------------------------------------------------------------------------


def test_g_f37_a_target_that_always_throttles_ends_with_a_person_after_eight_generations(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    d = env.dispatcher({Effect.DRAFT_CREATE: Scripted(*["throttle:0"] * 100)})
    pauses: list[float] = []
    out = d.run(k)
    while out.status == "deferred":
        stored = env.store.get(k)
        assert stored is not None and stored.not_before is not None
        pauses.append((stored.not_before - env.clock()).total_seconds())
        env.clock.at = stored.not_before  # the time it may be claimed again
        out = d.run(k)
    assert out.status == "outcome_unknown" and env.row(k)["fence"] == THROTTLE_GENERATIONS
    assert env.alarms.codes() == ["effect.throttled"] and len(pauses) == THROTTLE_GENERATIONS - 1
    assert pauses == sorted(pauses) and pauses[0] >= 2.0  # each give-back waits longer
    assert env.store.due(env.clock() + dt.timedelta(days=1), 10, effects={Effect.DRAFT_CREATE.value}) == []


def test_g_f37_a_throttled_second_call_in_the_eighth_generation_ends_with_a_person(env: Env) -> None:
    k = env.add(Effect.LIST_CREATE)
    env.store._db.execute("UPDATE action SET fence = 7 WHERE key_hash = ?", (k,))
    out = env.dispatcher({Effect.LIST_CREATE: Scripted("lost", "throttle:60")}).run(k)
    assert (out.status, out.calls) == ("outcome_unknown", 1) and env.alarms.codes() == ["effect.throttled"]
    assert env.row(k)["reconcile"]["last_result"] == "absent"


def test_g_f37_the_backoff_grows_with_the_generation_and_spreads_by_key() -> None:
    low, high = "0" * 64, "f" * 64
    assert (backoff(low, 1, 0.0), backoff(low, 3, 0.0), backoff(low, 9, 0.0)) == (2.0, 8.0, 64.0)
    assert 127.0 < backoff(high, 9, 0.0) < 128.0 and backoff(low, 1, 30.0) == 30.0


# --- G-F38: a safe effect keeps its repeat ------------------------------------------------------------------------


def test_g_f38_a_safe_effect_is_repeated_even_when_its_absence_is_not_decisive(env: Env) -> None:
    class Honest(Scripted):
        safe_to_repeat = True
        absence_is_decisive = False  # a read that may lag, honestly said (O18)

    k = env.add(Effect.CATEGORY_SET)
    assert env.store.claim(k, fence=1, lease_until=LEASE.until(T0), at=T0)  # the predecessor died before applying
    env.clock.advance(31)
    successor = Honest()
    out = env.dispatcher({Effect.CATEGORY_SET: successor}).run(k)
    assert (out.status, out.calls, successor.applied) == ("published", 1, 1)
    k2 = env.add(Effect.CATEGORY_REMOVE)
    same = Honest("lost")
    out2 = env.dispatcher({Effect.CATEGORY_REMOVE: same}).run(k2)
    assert (out2.status, out2.calls, same.applied) == ("published", 2, 1)


# --- G-F39, G-F40: waiting ----------------------------------------------------------------------------------------


def test_g_f39_a_revision_waits_for_its_item_and_a_move_for_its_folder(env: Env) -> None:
    create = env.add(Effect.LIST_CREATE)
    revise = env.add(Effect.LIST_REVISE, item_label=intended(Effect.LIST_CREATE)["key_label"])
    assert env.store.claim(create, fence=1, lease_until=LEASE.until(T0), at=T0)  # another process creates the item
    d = env.dispatcher()
    assert d.run(revise).status == "deferred" and env.world.calls(Effect.LIST_REVISE) == 0
    stored = env.store.get(create)
    assert stored is not None
    native = env.targets[Effect.LIST_CREATE].call(stored.row, stored.payload)
    assert env.store.finish(
        create, fence=1, status="published", native_id_hash=native_hash(native), last_result=None, attempts=0, at=T0
    )
    assert d.run(revise).status == "published"
    env.add(Effect.FOLDER_ENSURE)
    move = env.add(Effect.FOLDER_MOVE, folder_label=intended(Effect.FOLDER_ENSURE)["key_label"])
    assert d.run(move).status == "deferred"  # the template folder is still `intended`


def test_g_f39_a_revision_whose_item_ended_unknown_lets_the_target_answer(env: Env) -> None:
    create = env.add(Effect.LIST_CREATE)
    revise = env.add(Effect.LIST_REVISE, item_label=intended(Effect.LIST_CREATE)["key_label"])
    assert env.store.claim(create, fence=1, lease_until=LEASE.until(T0), at=T0)
    assert env.store.finish(
        create, fence=1, status="outcome_unknown", native_id_hash=None, last_result="unreadable", attempts=1, at=T0
    )
    out = env.dispatcher().run(revise)
    assert out.status == "outcome_unknown" and env.alarms.codes() == ["effect.rejected"]  # no item: a 404


def test_g_f40_a_waiting_row_takes_no_place_in_a_sweep(env: Env) -> None:
    parent = env.add(Effect.FOLDER_ENSURE)
    child = env.add(Effect.FOLDER_RENAME, folder_label=intended(Effect.FOLDER_ENSURE)["key_label"])
    draft = env.add(Effect.DRAFT_CREATE)
    env.store._db.execute("UPDATE action SET created_at = ? WHERE key_hash = ?", (utc_text(T0 + dt.timedelta(seconds=1)), draft))
    assert env.store.claim(parent, fence=1, lease_until=LEASE.until(T0), at=T0)  # the parent is in flight elsewhere
    outs = env.dispatcher().sweep(limit=1)
    assert [(o.key_hash, o.status) for o in outs] == [(child, "deferred"), (draft, "published")]


def test_g_f40_a_row_never_waits_for_a_row_this_dispatcher_may_not_claim(env: Env) -> None:
    env.add(Effect.FOLDER_ENSURE)  # `intended`, but this dispatcher does not run folder.ensure
    rename = env.add(Effect.FOLDER_RENAME, folder_label=intended(Effect.FOLDER_ENSURE)["key_label"])
    out = env.dispatcher({Effect.FOLDER_RENAME: env.targets[Effect.FOLDER_RENAME]}).run(rename)
    assert out.status == "outcome_unknown" and env.alarms.codes() == ["effect.rejected"]  # no folder: a 404, once


# --- G-F41: more names for an address -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "doc",
    [
        {"history": [{"from": "desk.model@example.net", "to": "new", "at": "2026-11-29T12:00:00Z", "fact": "state"}]},
        {"recipient": "desk.model@example.net"},
        {"from": {"smtp": "desk.model@example.net"}},
        {"note": {"to_address": "desk.model@example.net"}},
        {"SenderEmail": "desk.model@example.net"},
    ],
)
def test_g_f41_an_address_under_another_name_or_under_from_and_to_is_refused(env: Env, doc: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="body"):
        env.store.put_workitem("00000000-0000-4000-8000-0000000000a1", doc)


def test_g_f41_states_under_from_and_to_still_pass(env: Env) -> None:
    env.store.put_workitem("w", {"history": [{"from": "new", "to": "assigned"}]})
    assert content_keys({"toRecipients": []}) == {"toRecipients"} and content_keys({"to": "done"}) == set()


# --- G-F44 and G-F21: held rows -------------------------------------------------------------------------------------


def test_g_f44_held_rows_are_counted_for_the_backlog(env: Env) -> None:
    env.add(Effect.FOLDER_MOVE)
    env.add(Effect.CATEGORY_SET, target=OTHER_BOX)
    env.add(Effect.SCORECARD_PUBLISH)
    report = env.dispatcher(admission=Admission(Mode.REPORT, frozenset(), frozenset(env.targets)), frozen={OTHER_BOX})
    assert report.held() == (2, T0)  # the move is not admitted in `report`, the category's mailbox is frozen
    assert env.dispatcher().held() == (0, None)
    nothing = Dispatcher(env.store, {}, env.alarms, admission=admitting({}), lease=LEASE, clock=env.clock, wait=env.wait)
    assert nothing.held() == (3, T0)


def test_g_f21_a_calling_row_in_a_frozen_mailbox_is_not_taken_over(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    assert env.store.claim(k, fence=1, lease_until=LEASE.until(T0), at=T0)
    env.clock.advance(31)
    d = env.dispatcher(frozen={MAILBOX})
    assert d.run(k).status == "skipped" and d.sweep() == [] and env.row(k)["fence"] == 1


# --- the edges of the new paths -------------------------------------------------------------------------------------


def test_a_sweep_stops_at_its_limit(env: Env) -> None:
    keys = [env.add(Effect.DRAFT_CREATE), env.add(Effect.LIST_CREATE), env.add(Effect.EDOCS_ATTACH)]
    outs = env.dispatcher().sweep(limit=2)
    assert len(outs) == 2 and sum(env.row(k)["status"] == "intended" for k in keys) == 1


def test_a_reconcile_that_loses_its_row_before_counting_writes_nothing(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)

    def lost(key_hash: str, *, fence: int, until: dt.datetime, at: dt.datetime) -> bool:
        far = at + dt.timedelta(hours=1)
        assert env.store.take_over(key_hash, old_fence=fence, fence=fence + 1, lease_until=far, at=far)
        return env.store.count_call(key_hash, fence=fence, until=until, at=at)

    target = Scripted("lost")
    out = env.dispatcher({Effect.DRAFT_CREATE: target}, store=Wrapped(env.store, count_call=lost)).run(k)  # type: ignore[arg-type]
    assert (out.status, target.calls) == ("skipped", 1) and env.alarms.raised == []


def test_a_successor_never_makes_a_third_call(env: Env) -> None:
    class Safe(Scripted):
        safe_to_repeat = True

    k = env.add(Effect.CATEGORY_SET)
    assert env.store.claim(k, fence=1, lease_until=LEASE.until(T0), at=T0)
    assert env.store.count_call(k, fence=1, until=T0, at=T0)  # the predecessor made its second call, then died
    env.clock.advance(31)
    target = Safe()
    out = env.dispatcher({Effect.CATEGORY_SET: target}).run(k)
    assert (out.status, out.calls, target.calls) == ("outcome_unknown", 0, 0)
    assert env.alarms.codes() == ["effect.outcome_unknown"]
