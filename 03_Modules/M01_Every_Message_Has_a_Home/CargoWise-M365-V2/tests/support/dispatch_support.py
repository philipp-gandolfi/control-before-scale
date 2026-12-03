"""Shared helpers for the dispatcher tests of reviews EM14 and EM15: an environment with a pinned clock whose waits
take their time, a scripted target, and a store with one method replaced."""

from collections.abc import Callable, Collection, Mapping
from pathlib import Path
from typing import Any

from effects_support import MAILBOX, AlarmLog, Clock, admitting, intended, payload, ready, with_folder

from emh.adapters.fakes.targets import FakeWorld, targets
from emh.adapters.sql.sqlite import SqliteStore
from emh.domain.enums import Effect
from emh.effects.dispatch import Dispatcher
from emh.effects.fence import LeasePolicy
from emh.effects.outbox import Admission
from emh.ports.effects import CallRejectedError, CallThrottledError, CallUncertainError, EffectTarget, ReadKind, ReadResult
from emh.ports.store import ActionStore

LEASE = LeasePolicy(30.0)
TID = "ocean-import-clerk"
OTHER_BOX = "HOU01-OCEAN-EXPORT"


class Env:
    def __init__(self, tmp: Path) -> None:
        self.store = SqliteStore(tmp / "emh.sqlite")
        self.world = FakeWorld(tmp / "world.sqlite")
        self.clock = Clock()
        self.alarms = AlarmLog()
        self.waits: list[float] = []
        self.targets: dict[Effect, EffectTarget] = targets(self.world)
        ready(self.world)

    def wait(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.clock.advance(seconds)  # a wait takes its time

    def dispatcher(
        self,
        wired: Mapping[Effect, EffectTarget] | None = None,
        *,
        admission: Admission | None = None,
        store: ActionStore | None = None,
        frozen: Collection[str] = (),
    ) -> Dispatcher:
        wired = wired or self.targets
        return Dispatcher(
            store or self.store,
            wired,
            self.alarms,
            admission=admission or admitting(wired),
            lease=LEASE,
            clock=self.clock,
            wait=self.wait,
            frozen=frozen,
        )

    def add(self, effect: Effect, *, target: str = MAILBOX, **extra: Any) -> str:
        with_folder(self.world, effect)
        row = intended(effect, target=target)
        self.store.insert(row, payload(effect, **extra))
        return str(row["key_hash"])

    def row(self, key_hash: str) -> dict[str, Any]:
        got = self.store.get(key_hash)
        assert got is not None
        return dict(got.row)


class Scripted:
    """A target that follows a script, one step per call: `lost` (nothing applied), `applied-lost`, `throttle:N`,
    `reject`, `boom` (an adapter fault before anything applied), `applied-boom`; `ok` once the script is used up."""

    safe_to_repeat = False
    visibility_seconds = 0.0
    absence_is_decisive = True
    call_timeout_seconds = 0.0

    def __init__(self, *script: str, on_call: Callable[[], None] | None = None) -> None:
        self.script, self.on_call = list(script), on_call
        self.calls = self.applied = 0

    def call(self, _action: Mapping[str, Any], _payload: Mapping[str, Any]) -> str:
        self.calls += 1
        if self.on_call is not None:
            self.on_call()
        step = self.script.pop(0) if self.script else "ok"
        if step.startswith("throttle:"):
            raise CallThrottledError(float(step.split(":")[1]))
        if step == "lost":
            raise CallUncertainError("timeout before anything applied")
        if step == "reject":
            raise CallRejectedError("409")
        if step == "boom":
            raise RuntimeError("a bug in the adapter")
        self.applied += 1
        if step == "applied-lost":
            raise CallUncertainError("applied, the response lost")
        if step == "applied-boom":
            raise RuntimeError("a bug after the effect")
        return "native-1"

    def read(self, _action: Mapping[str, Any], _payload: Mapping[str, Any]) -> ReadResult:
        if self.applied > 1:
            return ReadResult(ReadKind.SEVERAL)
        return ReadResult(ReadKind.PRESENT, "native-1") if self.applied else ReadResult(ReadKind.ABSENT)


class Wrapped:
    """The real store, with one method replaced by a test."""

    def __init__(self, real: SqliteStore, **replace: Callable[..., Any]) -> None:
        self._real, self._replace = real, replace

    def __getattr__(self, name: str) -> Any:
        return self._replace.get(name) or getattr(self._real, name)
