"""One dispatcher in its own operating-system process, for the two-process tests (Design 3.4, 5.7).

Usage: python effects_runner.py STORE WORLD TIME [--die-after-call]
With --die-after-call the process ends the moment a call's response is lost, before any reconcile: a predecessor that
holds the lease and dies. The clock is the given time; the visibility wait is not slept.
"""

import argparse
import datetime as dt
import os
import sys
from collections.abc import Mapping
from typing import Any

from emh.adapters.fakes.targets import FakeWorld, targets
from emh.adapters.sql.sqlite import SqliteStore
from emh.domain.enums import Effect, Mode, Stage
from emh.effects.dispatch import Dispatcher
from emh.effects.fence import LeasePolicy
from emh.effects.outbox import Admission
from emh.ports.effects import CallUncertainError, EffectTarget, ReadResult

DIED = 3


class _Dying:
    def __init__(self, inner: EffectTarget) -> None:
        self.inner = inner
        self.safe_to_repeat = inner.safe_to_repeat
        self.visibility_seconds = inner.visibility_seconds
        self.absence_is_decisive = inner.absence_is_decisive
        self.call_timeout_seconds = inner.call_timeout_seconds

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        try:
            return self.inner.call(action, payload)
        except CallUncertainError:
            sys.stdout.flush()
            os._exit(DIED)

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any]) -> ReadResult:
        return self.inner.read(action, payload)


class _Alarms:
    def alarm(self, code: str, key_hash: str) -> None:
        print("ALARM", code, key_hash)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("store")
    ap.add_argument("world")
    ap.add_argument("time")
    ap.add_argument("--die-after-call", action="store_true")
    args = ap.parse_args()
    at = dt.datetime.fromisoformat(args.time)
    store, world = SqliteStore(args.store), FakeWorld(args.world)
    wired: dict[Effect, EffectTarget] = targets(world)
    if args.die_after_call:
        wired = {e: _Dying(t) for e, t in wired.items()}
    admission = Admission(Mode.WRITE, frozenset(Stage), frozenset(wired))
    d = Dispatcher(store, wired, _Alarms(), admission=admission, lease=LeasePolicy(30.0), clock=lambda: at, wait=lambda _s: None)
    for outcome in d.sweep():
        print("OUT", outcome.key_hash, outcome.status, outcome.calls)
    store.close()
    world.db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
