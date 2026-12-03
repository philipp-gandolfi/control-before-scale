"""At most once across processes (Design 3.4, 5.1, 5.7): two operating-system processes against one database, a fake
that applies the effect and then drops the response, and a stalled lease. Rows and calls are checked, not only the
end state: the successor issues zero mutating calls where a second call is not safe, and the target holds one effect.
"""

import datetime as dt
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from effects_support import CASES, MAILBOX, T0, WORKITEM, admitting, intended, payload, ready, with_folder

from emh.adapters.fakes.targets import FakeWorld, targets
from emh.adapters.sql.sqlite import SqliteStore
from emh.domain.enums import Effect
from emh.effects.dispatch import Dispatcher
from emh.effects.fence import LeasePolicy

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tests" / "support" / "effects_runner.py"
ENV = os.environ | {"PYTHONPATH": os.pathsep.join([str(ROOT / "src"), str(ROOT / "tests" / "support")])}
AFTER_LEASE = T0 + dt.timedelta(seconds=31)
PREREQUISITE = {
    Effect.FOLDER_RENAME: Effect.FOLDER_ENSURE,
    Effect.LIST_REVISE: Effect.LIST_CREATE,
    Effect.SCORECARD_MAIL_SEND: Effect.SCORECARD_MAIL_DRAFT,
}
SAFE = {Effect.CATEGORY_SET, Effect.CATEGORY_REMOVE, Effect.SCORECARD_PUBLISH}  # rule 7; not list.revise (EM14 G-F34)


class World:
    def __init__(self, tmp: Path) -> None:
        self.db, self.world_path = tmp / "emh.sqlite", tmp / "world.sqlite"
        self.store, self.world = SqliteStore(self.db), FakeWorld(self.world_path)
        ready(self.world)

    def close(self) -> None:
        self.store.close()
        self.world.db.close()

    def add(self, effect: Effect) -> str:
        extra: dict[str, Any] = {}
        if effect is Effect.FOLDER_RENAME:
            extra = {"folder_label": intended(Effect.FOLDER_ENSURE)["key_label"]}
        if effect is Effect.LIST_REVISE:
            extra = {"item_label": intended(Effect.LIST_CREATE)["key_label"]}
        if effect is Effect.SCORECARD_MAIL_SEND:
            extra = {"draft_label": intended(Effect.SCORECARD_MAIL_DRAFT)["key_label"]}
        with_folder(self.world, effect)
        row = intended(effect)
        self.store.insert(row, payload(effect, **extra))
        return str(row["key_hash"])

    def prepare(self, effect: Effect) -> None:
        """Publish what the effect builds on, in this process, before the two processes start."""
        if effect is Effect.CATEGORY_REMOVE:
            self.world.set_labels(MAILBOX, WORKITEM, ["W2"])  # something to remove
        if effect is Effect.FOLDER_MOVE_REVERSE:
            self.world.put_message(MAILBOX, WORKITEM, "folder-21")  # moved before; the reversal takes it back
        if effect in PREREQUISITE:
            self.add(PREREQUISITE[effect])
            wired = targets(self.world)
            d = Dispatcher(
                self.store,
                wired,
                _NoAlarms(),
                admission=admitting(wired),
                lease=LeasePolicy(30.0),
                clock=lambda: T0,
                wait=lambda _s: None,
            )
            assert [o.status for o in d.sweep()] == ["published"]

    def run(self, at: dt.datetime, *, die: bool) -> subprocess.CompletedProcess[str]:
        cmd = [sys.executable, str(RUNNER), str(self.db), str(self.world_path), at.isoformat()]
        return subprocess.run(  # noqa: S603 - a fixed argv: this interpreter and the runner in tests/support
            cmd + (["--die-after-call"] if die else []), env=ENV, capture_output=True, text=True, timeout=120, check=False
        )

    def row(self, key_hash: str) -> dict[str, Any]:
        got = self.store.get(key_hash)
        assert got is not None
        return dict(got.row)


class _NoAlarms:
    def alarm(self, code: str, _key_hash: str) -> None:
        raise AssertionError(code)


@pytest.fixture
def w(tmp_path: Path) -> Any:
    env = World(tmp_path)
    yield env
    env.close()


@pytest.mark.parametrize("effect", list(CASES))
def test_a_lost_response_and_a_dead_predecessor_give_one_effect_and_one_row(w: World, effect: Effect) -> None:
    w.prepare(effect)
    before = w.world.calls(effect)
    k = w.add(effect)
    w.world.plan(effect, "drop")
    first = w.run(T0, die=True)
    assert first.returncode == 3, first.stderr
    stalled = w.row(k)
    assert (stalled["status"], stalled["calls"], stalled["fence"]) == ("calling", 1, 1)
    second = w.run(AFTER_LEASE, die=False)
    assert second.returncode == 0, second.stderr
    assert f"OUT {k} published 0" in second.stdout  # the successor read the effect and made no call
    row = w.row(k)
    assert (row["status"], row["calls"], row["fence"]) == ("published", 1, 2)
    assert w.world.calls(effect) - before == 1


@pytest.mark.parametrize("effect", [e for e in CASES if e is not Effect.SCORECARD_MAIL_SEND])
def test_nothing_applied_and_a_dead_predecessor(w: World, effect: Effect) -> None:
    w.prepare(effect)
    before = w.world.calls(effect)
    k = w.add(effect)
    w.world.plan(effect, "fail")
    assert w.run(T0, die=True).returncode == 3
    second = w.run(AFTER_LEASE, die=False)
    row = w.row(k)
    if effect in SAFE:  # a second identical call is safe by nature: exactly one more, then published
        assert f"OUT {k} published 1" in second.stdout
        assert (row["status"], row["calls"]) == ("published", 2) and w.world.calls(effect) - before == 2
    else:  # never repeated: a person decides
        assert f"OUT {k} outcome_unknown 0" in second.stdout and "ALARM effect.outcome_unknown" in second.stdout
        assert (row["status"], row["calls"]) == ("outcome_unknown", 1) and w.world.calls(effect) - before == 1


def test_an_unclear_send_is_never_repeated(w: World) -> None:
    w.prepare(Effect.SCORECARD_MAIL_SEND)
    k = w.add(Effect.SCORECARD_MAIL_SEND)
    w.world.plan(Effect.SCORECARD_MAIL_SEND, "fail")
    assert w.run(T0, die=True).returncode == 3
    second = w.run(AFTER_LEASE, die=False)
    assert f"OUT {k} outcome_unknown 0" in second.stdout
    assert w.row(k)["reconcile"] == {"attempts": 1, "last_result": "unreadable"}
    assert w.world.calls(Effect.SCORECARD_MAIL_SEND) == 1


def test_publishing_week_50_then_reconciling_week_49_leaves_week_50_unchanged(w: World) -> None:
    week49 = dict(intended(Effect.SCORECARD_PUBLISH))
    from emh.domain.keys import ActionKey

    key49 = ActionKey(Effect.SCORECARD_PUBLISH, "scorecard:branch_manager", MAILBOX, "2026-W49@America/Chicago")
    week49 |= {
        "key": key49.as_dict(),
        "key_hash": key49.key_hash(),
        "canonical_tuple_b64": key49.tuple_b64(),
        "key_label": key49.label(),
    }
    w.store.insert(week49, {"path": "scorecards/branch_manager/2026-W49.html", "digest": "d49"})
    w.world.plan(Effect.SCORECARD_PUBLISH, "drop")
    assert w.run(T0, die=True).returncode == 3  # week 49 was written, its response lost, its runner died
    k50 = w.add(Effect.SCORECARD_PUBLISH)  # week 50 is published meanwhile
    assert w.run(T0 + dt.timedelta(seconds=1), die=False).returncode == 0
    assert w.row(k50)["status"] == "published" and w.world.file_digest("scorecards/branch_manager/2026-W50.html") == "d50"
    second = w.run(AFTER_LEASE, die=False)  # now week 49 is reconciled
    assert f"OUT {key49.key_hash()} published 0" in second.stdout
    assert w.world.file_digest("scorecards/branch_manager/2026-W50.html") == "d50"
    assert w.world.file_digest("scorecards/branch_manager/2026-W49.html") == "d49"


def test_renaming_a_folder_between_create_and_reconcile_creates_no_second_folder(w: World) -> None:
    k = w.add(Effect.FOLDER_ENSURE)
    w.world.plan(Effect.FOLDER_ENSURE, "drop")
    assert w.run(T0, die=True).returncode == 3
    [(folder_id, _parent, _name, _prop)] = w.world.folders(MAILBOX)
    w.world.rename_folder(folder_id, "PO (renamed by a clerk)")
    second = w.run(AFTER_LEASE, die=False)
    assert f"OUT {k} published 0" in second.stdout
    assert [f[2] for f in w.world.folders(MAILBOX)] == ["PO (renamed by a clerk)"]


def test_a_category_keeps_every_label_it_does_not_own(w: World) -> None:
    w.world.set_labels(MAILBOX, WORKITEM, ["Customer VIP", "W2"])
    w.add(Effect.CATEGORY_SET)
    w.add(Effect.CATEGORY_REMOVE)
    out = w.run(T0, die=False)
    assert out.stdout.count("published 1") == 2
    assert w.world.labels(MAILBOX, WORKITEM) == ["Customer VIP", "W1"]
