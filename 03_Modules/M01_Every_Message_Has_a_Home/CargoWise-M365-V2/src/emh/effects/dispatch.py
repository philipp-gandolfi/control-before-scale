"""The dispatcher (Design 3.4, rules 3 to 8): one winner per row, at most one mutating call, reconcile before retry.

- Only effects that the current admission allows, in mailboxes that are not frozen, are claimed. A rollback to
  `report` (Design 5.8) therefore also stops rows that were already `intended` (EM14 G-F21, G-F22). How many rows are
  held that way, and since when, is `held()`, for the backlog metric of Design 5.9 (EM15 G-F44).
- A row waits while the row it builds on is still on its way and this dispatcher could finish it: a folder for its
  parent, a rename for its folder, a send for its draft, a List revision for its item, a move for a template folder
  (G-F23, EM15 G-F39, G-F40). In every other state the target decides. A waiting row does not take a place in a sweep.
- A dispatcher claims an `intended` row with the next generation and makes one call. Success publishes the row.
- Right before every mutating call it checks that the row is still its own and that the lease outlasts the call
  (G-F18). A paused process that lost the row starts no call; one that still holds it without room gives it back.
- A 429 is no mutation: the dispatcher waits for `Retry-After` inside the lease, or gives the row back with a time
  before which no dispatcher claims it. Each give-back waits longer, by the row's generation, and a row throttled
  through eight generations ends with a person (G-F20, EM15 G-F37).
- After a timeout, a 5xx error or an abort, the same generation waits for the target's visibility window and reads:
  present publishes; an absence allows one more call while the lease holds; anything else is `outcome_unknown` with
  an alarm, and a person decides. An absence counts only where the target vouches for it or a second call is safe by
  nature, and an unclear send is never repeated (G-F19, EM15 G-F38). When the second call cannot be made, or is
  throttled, after such an absence nothing has happened yet, so the row goes back to the queue (EM15 G-F36).
- Any other fault of the adapter is a bug: `effect.adapter_bug`, one read, and no second call (G-F32, EM15 G-F43).
- A refusal ends the row for a person: `effect.rejected`, or `effect.superseded` where a person acted first and the
  target wrote nothing, such as a move of a message that a person filed elsewhere (C4).
- A successor takes over a `calling` row only after its lease ended. It reads and publishes only on a decisive
  positive read. It calls again only where a second identical call is safe by nature.
- A late predecessor writes nothing: every write names its generation, and the successor's read decides. If it knows
  that its call took effect, it raises `effect.late_result`, so a person finds the effect by its key label.
- More than one match in any read is an incident, never a repair. One broken row never stops a sweep.

The dispatcher reads no clock and no random source: `clock` and `wait` are passed in (O13); the spread of the
backoff comes from the key hash.
"""

import datetime as dt
import hashlib
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain.enums import Effect
from emh.effects.fence import LeasePolicy, next_generation
from emh.effects.outbox import Admission
from emh.ports.effects import (
    Alarms,
    CallRejectedError,
    CallSupersededError,
    CallThrottledError,
    CallUncertainError,
    EffectTarget,
    ReadKind,
    ReadResult,
)
from emh.ports.store import ActionStore, Hold, StoredAction

NEVER_REPEATED = frozenset({Effect.SCORECARD_MAIL_SEND})  # an unclear send is never repeated (Design 3.4, F47)
PREREQUISITE = {  # the payload field that names the row an effect builds on (G-F23, EM15 G-F39)
    Effect.FOLDER_ENSURE: "parent",
    Effect.FOLDER_RENAME: "folder_label",
    Effect.SCORECARD_MAIL_SEND: "draft_label",
    Effect.LIST_REVISE: "item_label",
    Effect.FOLDER_MOVE: "folder_label",  # a move into a template folder names it (C4); `destination` alone is no row
    Effect.FOLDER_MOVE_REVERSE: "folder_label",
}
ON_ITS_WAY = frozenset({"intended", "calling"})
INBOX = "inbox"  # a parent that is no row
THROTTLE_WAITS = 3  # waits for `Retry-After` inside one lease before the row goes back to the queue
THROTTLE_GENERATIONS = 8  # a row throttled through this many generations ends with a person (EM15 G-F37)
SCAN = 10  # a sweep looks at most this many times `limit` due rows, so waiting rows cannot fill it (EM15 G-F40)


@dataclass(frozen=True, slots=True)
class Outcome:
    key_hash: str
    status: str  # published, outcome_unknown, deferred (waits, or was given back), skipped (not this runner's), error
    calls: int  # mutating calls this runner made
    last_result: ReadKind | None = None


def _refusal(exc: CallRejectedError) -> str:
    """The alarm of a refusal: a person who acted first is no fault of the target (C4)."""
    return "effect.superseded" if isinstance(exc, CallSupersededError) else "effect.rejected"


def native_hash(native_id: str) -> str:
    """The stored form of a target ID: its SHA-256, never the ID in clear (action.v1)."""
    return hashlib.sha256(native_id.encode("utf-8")).hexdigest()


def backoff(key_hash: str, fence: int, retry_after: float) -> float:
    """The wait before a throttled row is claimed again (EM15 G-F37): at least `Retry-After`, at least 2 ** generation
    seconds (up to 64), spread over up to twice that by the key hash, so throttled rows do not return together."""
    base = float(2 ** min(fence, 6))
    spread = int(key_hash[:8], 16) / 2**32
    return max(retry_after, base * (1 + spread))


class _LostError(Exception):
    """The row is no longer this generation's."""


class _NoRoomError(Exception):
    """The lease ends before a call could."""


class Dispatcher:
    def __init__(
        self,
        store: ActionStore,
        targets: Mapping[Effect, EffectTarget],
        alarms: Alarms,
        *,
        admission: Admission,
        lease: LeasePolicy,
        clock: Callable[[], dt.datetime],
        wait: Callable[[float], None],
        frozen: Collection[str] = (),
    ) -> None:
        lease.check(targets)
        if Effect.TEAMS_POST in targets:
            raise ValueError("Teams posts stay in shadow: no target may be registered (F17)")
        missing = sorted(e.value for e in admission.dispatchable - set(targets))
        if missing:
            raise ValueError(f"dispatchable without a target: {', '.join(missing)} (G-F22)")
        self._store = store
        self._targets = dict(targets)
        self._alarms = alarms
        self._lease = lease
        self._clock = clock
        self._wait = wait
        self._frozen = frozenset(frozen)
        self._allowed = frozenset(e for e in targets if admission.decide(e)[0] == "intended")

    def sweep(self, limit: int = 100) -> list[Outcome]:
        """Run up to `limit` due rows; rows that only wait for another row do not count (EM15 G-F40)."""
        due = self._store.due(self._clock(), limit * SCAN, effects=self._effects(), frozen=self._frozen)
        outcomes: list[Outcome] = []
        ran = 0
        for key_hash in due:
            if ran == limit:
                break
            try:
                outcome = self.run(key_hash)
            except Exception:  # one broken row never stops the others; it stays where it was (G-F32)
                self._alarms.alarm("effect.dispatch_error", key_hash)
                outcome = Outcome(key_hash, "error", 0)
            outcomes.append(outcome)
            ran += outcome.status != "deferred"
        return outcomes

    def held(self) -> tuple[int, dt.datetime | None]:
        """`intended` rows this dispatcher may not claim (not admitted, or frozen), and the oldest one's creation time:
        the part of the backlog that `due` never shows (Design 5.9, EM15 G-F44). A metric, never an alarm: after a
        rollback to `report`, held rows are expected."""
        return self._store.held(effects=self._effects(), frozen=self._frozen)

    def run(self, key_hash: str) -> Outcome:
        stored = self._store.get(key_hash)
        if stored is None:
            return Outcome(key_hash, "skipped", 0)
        effect = Effect(stored.row["key"]["effect"])
        target = self._targets.get(effect)
        if target is None or not self._claimable(stored):
            return Outcome(key_hash, "skipped", 0)  # not admitted now, or frozen: the row waits as it is (G-F21)
        status = stored.row["status"]
        at = self._clock()
        if status == "intended":
            if (stored.not_before is not None and at < stored.not_before) or self._waits(effect, stored):
                return Outcome(key_hash, "deferred", 0)
            return self._first(stored, target, at)
        if status == "calling" and stored.lease_until is not None and stored.lease_until < at:
            return self._successor(stored, target, at)
        return Outcome(key_hash, "skipped", 0)

    def _effects(self) -> set[str]:
        return {e.value for e in self._allowed}

    def _claimable(self, stored: StoredAction) -> bool:
        key = stored.row["key"]
        return Effect(key["effect"]) in self._allowed and key["target_instance"] not in self._frozen

    def _waits(self, effect: Effect, stored: StoredAction) -> bool:
        """G-F23: a row waits while the row its payload builds on is `intended` or `calling` and this dispatcher could
        finish it. A row it may not claim would hold the child for ever, so then the target decides (EM15 G-F40)."""
        name = PREREQUISITE.get(effect)
        label = None if name is None else stored.payload.get(name)
        if not isinstance(label, str) or label == INBOX:
            return False
        before = self._store.find_label(label)
        return before is not None and before.row["status"] in ON_ITS_WAY and self._claimable(before)

    # --- the first generation ------------------------------------------------------------------------------------

    def _first(self, stored: StoredAction, target: EffectTarget, at: dt.datetime) -> Outcome:
        key_hash = stored.row["key_hash"]
        fence = next_generation(int(stored.row["fence"]))
        lease_until = self._lease.until(at)
        if not self._store.claim(key_hash, fence=fence, lease_until=lease_until, at=at):
            return Outcome(key_hash, "skipped", 0)  # another dispatcher won the conditional update
        throttled = 0
        while True:
            try:
                native = self._call(stored, target, fence)
            except _LostError:
                return Outcome(key_hash, "skipped", 0)
            except _NoRoomError:
                return self._give_back(stored, fence)
            except CallThrottledError as exc:
                throttled += 1
                pause = max(exc.retry_after_seconds, float(2 ** (throttled - 1)))
                if throttled > THROTTLE_WAITS or not self._room(target, lease_until, pause):
                    return self._throttled(stored, fence, exc.retry_after_seconds, last=None)  # no mutation
                self._wait(pause)
                continue
            except CallRejectedError as exc:
                return self._end(
                    stored,
                    fence,
                    "outcome_unknown",
                    native=None,
                    last=ReadKind.ABSENT,
                    attempts=0,
                    calls=1,
                    alarm=_refusal(exc),
                )
            except CallUncertainError:
                return self._reconcile(stored, target, fence, lease_until)
            except Exception:  # a bug in the adapter: the call may have happened, but a second one would repeat it
                self._alarms.alarm("effect.adapter_bug", key_hash)
                return self._reconcile(stored, target, fence, lease_until, again=False)
            return self._end(stored, fence, "published", native=native, last=None, attempts=0, calls=1)

    def _reconcile(
        self, stored: StoredAction, target: EffectTarget, fence: int, lease_until: dt.datetime, *, again: bool = True
    ) -> Outcome:
        """Rule 6: the same generation waits, reads, and calls once more only after an absence it may act on."""
        self._wait(target.visibility_seconds)
        found = self._judge(target, stored, self._read(target, stored))
        if found.kind is ReadKind.PRESENT:
            return self._end(stored, fence, "published", native=found.native_id, last=found.kind, attempts=1, calls=1)
        if found.kind is ReadKind.ABSENT and again:
            if not self._room(target, lease_until, 0.0):  # nothing has happened, and no second call fits (G-F36)
                return self._give_back(stored, fence, made=1)
            if self._store.count_call(stored.row["key_hash"], fence=fence, until=self._after_call(target), at=self._clock()):
                return self._call_again(stored, target, fence, lease_until, attempts=1, made=1)
        return self._end(stored, fence, "outcome_unknown", native=None, last=found.kind, attempts=1, calls=1, alarm=_alarm(found))

    def _call_again(
        self, stored: StoredAction, target: EffectTarget, fence: int, lease_until: dt.datetime, *, attempts: int, made: int
    ) -> Outcome:
        """The one more call of rule 6, or a successor's repeat of a safe call; it was counted before it is made.

        It follows an absence the dispatcher may act on: nothing has taken effect, or a second call is safe. So when it
        cannot be made, or is throttled, the row goes back to the queue instead of to a person (EM15 G-F36)."""
        key_hash = stored.row["key_hash"]
        throttled = 0
        while True:
            try:
                native = self._call(stored, target, fence)
            except _LostError:
                return Outcome(key_hash, "skipped", made)
            except _NoRoomError:
                return self._give_back(stored, fence, made=made)
            except CallThrottledError as exc:
                throttled += 1
                pause = max(exc.retry_after_seconds, float(2 ** (throttled - 1)))
                if throttled > THROTTLE_WAITS or not self._room(target, lease_until, pause):
                    return self._throttled(stored, fence, exc.retry_after_seconds, last=ReadKind.ABSENT, made=made)
                self._wait(pause)
                continue
            except CallRejectedError as exc:
                return self._end(
                    stored,
                    fence,
                    "outcome_unknown",
                    native=None,
                    last=ReadKind.ABSENT,
                    attempts=attempts,
                    calls=made + 1,
                    alarm=_refusal(exc),
                )
            except CallUncertainError:
                return self._read_again(stored, target, fence, attempts=attempts, calls=made + 1)
            except Exception:  # a bug in the adapter (EM15 G-F43)
                self._alarms.alarm("effect.adapter_bug", key_hash)
                return self._read_again(stored, target, fence, attempts=attempts, calls=made + 1)
            return self._end(stored, fence, "published", native=native, last=None, attempts=attempts, calls=made + 1)

    def _read_again(self, stored: StoredAction, target: EffectTarget, fence: int, *, attempts: int, calls: int) -> Outcome:
        self._wait(target.visibility_seconds)
        found = self._judge(target, stored, self._read(target, stored))
        if found.kind is ReadKind.PRESENT:
            return self._end(
                stored, fence, "published", native=found.native_id, last=found.kind, attempts=attempts + 1, calls=calls
            )
        return self._end(
            stored,
            fence,
            "outcome_unknown",
            native=None,
            last=found.kind,
            attempts=attempts + 1,
            calls=calls,
            alarm=_alarm(found),
        )

    # --- a successor ---------------------------------------------------------------------------------------------

    def _successor(self, stored: StoredAction, target: EffectTarget, at: dt.datetime) -> Outcome:
        """Rule 7: read first; publish only on a decisive positive read; call again only where it is safe."""
        key_hash = stored.row["key_hash"]
        old = int(stored.row["fence"])
        fence = next_generation(old)
        lease_until = self._lease.until(at)
        if not self._store.take_over(key_hash, old_fence=old, fence=fence, lease_until=lease_until, at=at):
            return Outcome(key_hash, "skipped", 0)
        found = self._judge(target, stored, self._read(target, stored))
        if found.kind is ReadKind.PRESENT:
            return self._end(stored, fence, "published", native=found.native_id, last=found.kind, attempts=1, calls=0)
        if found.kind is ReadKind.ABSENT and target.safe_to_repeat:
            if not self._room(target, lease_until, 0.0):
                return self._give_back(stored, fence)
            if self._store.count_call(key_hash, fence=fence, until=self._after_call(target), at=self._clock()):
                return self._call_again(stored, target, fence, lease_until, attempts=1, made=0)
        return self._end(stored, fence, "outcome_unknown", native=None, last=found.kind, attempts=1, calls=0, alarm=_alarm(found))

    # --- shared ----------------------------------------------------------------------------------------------------

    def _call(self, stored: StoredAction, target: EffectTarget, fence: int) -> str:
        """G-F18: the last check before a mutating call. The row is still this generation's, and its lease lasts beyond
        the end of the call, clock skew included."""
        hold = self._store.holds(stored.row["key_hash"], fence=fence, until=self._after_call(target))
        if hold is Hold.LOST:
            raise _LostError
        if hold is Hold.NO_ROOM:
            raise _NoRoomError
        return target.call(stored.row, stored.payload)

    def _after_call(self, target: EffectTarget, wait: float = 0.0) -> dt.datetime:
        """The latest end of a call started after `wait`, as another dispatcher's clock may read it."""
        return self._clock() + dt.timedelta(seconds=wait + target.call_timeout_seconds + self._lease.skew_seconds)

    def _room(self, target: EffectTarget, lease_until: dt.datetime, wait: float) -> bool:
        return self._after_call(target, wait) < lease_until

    def _give_back(self, stored: StoredAction, fence: int, wait: float = 0.0, *, made: int = 0) -> Outcome:
        """Nothing has taken effect yet: the row returns to `intended`, with no counted call, and waits `wait` seconds
        (G-F18, G-F20, EM15 G-F36)."""
        key_hash = stored.row["key_hash"]
        now = self._clock()
        if self._store.release(key_hash, fence=fence, not_before=now + dt.timedelta(seconds=wait), at=now):
            return Outcome(key_hash, "deferred", made)
        return Outcome(key_hash, "skipped", made)

    def _throttled(
        self, stored: StoredAction, fence: int, retry_after: float, *, last: ReadKind | None, made: int = 0
    ) -> Outcome:
        """A 429 that does not fit the lease: back to the queue, longer each generation; a person after eight (G-F37)."""
        if fence >= THROTTLE_GENERATIONS:
            return self._end(
                stored, fence, "outcome_unknown", native=None, last=last, attempts=0, calls=made, alarm="effect.throttled"
            )
        return self._give_back(stored, fence, backoff(stored.row["key_hash"], fence, retry_after), made=made)

    def _judge(self, target: EffectTarget, stored: StoredAction, found: ReadResult) -> ReadResult:
        """An absence justifies another call only where the target vouches for it, or where a second call is safe by
        nature; never for a send (G-F19, EM15 G-F38). Any other absence is recorded as unreadable."""
        if found.kind is not ReadKind.ABSENT:
            return found
        if Effect(stored.row["key"]["effect"]) in NEVER_REPEATED:
            return ReadResult(ReadKind.UNREADABLE)
        if target.absence_is_decisive or target.safe_to_repeat:
            return found
        return ReadResult(ReadKind.UNREADABLE)

    def _read(self, target: EffectTarget, stored: StoredAction) -> ReadResult:
        try:
            return target.read(stored.row, stored.payload)
        except Exception:  # a failed read is no read: it never justifies a call (Design 3.4, eDocs row)
            return ReadResult(ReadKind.UNREADABLE)

    def _end(
        self,
        stored: StoredAction,
        fence: int,
        status: str,
        *,
        native: str | None,
        last: ReadKind | None,
        attempts: int,
        calls: int,
        alarm: str | None = None,
    ) -> Outcome:
        key_hash = stored.row["key_hash"]
        prior = stored.row.get("reconcile", {}).get("attempts", 0)
        ok = self._store.finish(
            key_hash,
            fence=fence,
            status=status,
            native_id_hash=None if native is None else native_hash(native),
            last_result=None if last is None else last.value,
            attempts=int(prior) + attempts,
            at=self._clock(),
        )
        if not ok:  # the lease went to a successor meanwhile: a late predecessor writes nothing (decision 62)
            if status == "published":  # but it knows that the effect is there (G-F18)
                self._alarms.alarm("effect.late_result", key_hash)
            return Outcome(key_hash, "skipped", calls, last)
        if alarm is not None:
            self._alarms.alarm(alarm, key_hash)
        return Outcome(key_hash, status, calls, last)


def _alarm(found: ReadResult) -> str:
    return "reconcile.several" if found.kind is ReadKind.SEVERAL else "effect.outcome_unknown"


def describe(outcome: Outcome) -> dict[str, Any]:
    """A log-safe view of an outcome: no target ID, no address, no body."""
    return {
        "key_hash": outcome.key_hash,
        "status": outcome.status,
        "calls": outcome.calls,
        "last_result": None if outcome.last_result is None else outcome.last_result.value,
    }
