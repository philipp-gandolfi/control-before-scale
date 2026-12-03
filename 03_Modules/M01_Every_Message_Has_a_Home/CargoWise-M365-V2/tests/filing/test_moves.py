"""Moves and their reversal on the fake (Design 2A.12, EM07 G-M07), through the dispatcher: read first, never overrule
a person, refuse without a write."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from dispatch_support import Env
from filing_support import AT, BOX, context, copies, item

from emh.adapters.fakes.targets import targets
from emh.domain.enums import Effect, Mode, Stage
from emh.effects.outbox import Admission, admit
from emh.filing import propose as filing
from emh.ports.effects import CallRejectedError, CallSupersededError, CallUncertainError, ReadKind, ReadResult

L3 = Admission(Mode.LIMITED, frozenset({Stage.L3}), frozenset({Effect.FOLDER_MOVE, Effect.FOLDER_MOVE_REVERSE}))


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    e = Env(tmp_path)
    yield e
    e.store.close()
    e.world.db.close()


def proposed(env: Env) -> tuple[str, filing.Proposal, str]:
    """A filed move in the store, the message in the inbox and its folder provisioned; returns (key hash, move, folder)."""
    w = item("m1", job="S900000007", cls="carrier_notice")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT)
    (move,) = plan.moves
    folder = move.payload["folder_label"]
    env.world.put_message(BOX, "AAMk-1", "inbox")
    env.world.put_folder(BOX, folder, "2 Shipments")
    filing.record(plan, env.store, L3, at=AT)
    return str(move.row["key_hash"]), move, folder


def test_a_move_reads_first_and_files_the_message(env: Env) -> None:
    key, _move, folder = proposed(env)
    out = env.dispatcher(admission=L3).run(key)
    assert (out.status, out.calls) == ("published", 1) and env.world.folder_of(BOX, "AAMk-1") == folder


def test_a_move_never_overrules_a_person_who_filed_it_elsewhere(env: Env) -> None:
    key, _move, _folder = proposed(env)
    env.world.put_message(BOX, "AAMk-1", "folder-of-a-person")
    out = env.dispatcher(admission=L3).run(key)
    assert out.status == "outcome_unknown" and env.alarms.codes() == ["effect.superseded"]  # a person first: no fault
    assert env.world.folder_of(BOX, "AAMk-1") == "folder-of-a-person"  # refused without a write


def test_a_message_already_at_its_destination_is_left_alone(env: Env) -> None:
    key, _move, folder = proposed(env)
    env.world.put_message(BOX, "AAMk-1", folder)
    assert env.dispatcher(admission=L3).run(key).status == "published"


def test_a_lost_response_is_found_by_reading_where_the_message_is(env: Env) -> None:
    key, _move, folder = proposed(env)
    env.world.plan(Effect.FOLDER_MOVE, "drop")
    out = env.dispatcher(admission=L3).run(key)
    assert (out.status, out.calls, out.last_result) == ("published", 1, ReadKind.PRESENT)
    assert env.world.folder_of(BOX, "AAMk-1") == folder and env.world.calls(Effect.FOLDER_MOVE) == 1


def test_the_reversal_moves_back_only_from_where_the_move_put_it(env: Env) -> None:
    key, move, _folder = proposed(env)
    assert env.dispatcher(admission=L3).run(key).status == "published"
    back = filing.reverse(move, at=AT)
    env.store.insert(admitted(back.row), back.payload)
    assert env.dispatcher(admission=L3).run(back.row["key_hash"]).status == "published"
    assert env.world.folder_of(BOX, "AAMk-1") == "inbox"


def test_the_reversal_refuses_without_a_write_when_a_person_moved_the_message(env: Env) -> None:
    key, move, _folder = proposed(env)
    env.dispatcher(admission=L3).run(key)
    env.world.put_message(BOX, "AAMk-1", "folder-of-a-person")
    back = filing.reverse(move, at=AT)
    env.store.insert(admitted(back.row), back.payload)
    out = env.dispatcher(admission=L3).run(back.row["key_hash"])
    assert out.status == "outcome_unknown" and env.alarms.codes() == ["effect.superseded"]
    assert env.world.folder_of(BOX, "AAMk-1") == "folder-of-a-person"


def test_the_fake_reads_unreadable_when_the_message_is_neither_here_nor_there(env: Env) -> None:
    _key, move, folder = proposed(env)
    t = targets(env.world)[Effect.FOLDER_MOVE]
    env.world.put_message(BOX, "AAMk-1", "folder-of-a-person")
    assert t.read(move.row, move.payload).kind is ReadKind.UNREADABLE
    env.world.put_message(BOX, "AAMk-1", "inbox")
    assert t.read(move.row, move.payload).kind is ReadKind.ABSENT
    missing = dict(move.payload, folder_label="no-such-folder")
    with pytest.raises(CallRejectedError, match="404"):
        t.call(move.row, missing)
    assert env.world.folder_of(BOX, "AAMk-1") == "inbox" and folder != "no-such-folder"


def admitted(row: dict[str, object]) -> dict[str, object]:
    out = admit(row, L3)
    assert out["status"] == "intended"
    return out


class PersonBetween:
    """A move target where the first call times out before it applies, the read finds the message still at its source,
    and a person files it elsewhere before the one more call (Design 3.4, rule 6)."""

    safe_to_repeat, visibility_seconds, absence_is_decisive, call_timeout_seconds = False, 0.0, True, 0.0

    def __init__(self) -> None:
        self.calls = 0

    def call(self, _action: object, _payload: object) -> str:
        self.calls += 1
        if self.calls == 1:
            raise CallUncertainError("timeout before anything was applied")
        raise CallSupersededError("409: the message is no longer where this effect expects it")

    def read(self, _action: object, _payload: object) -> ReadResult:
        return ReadResult(ReadKind.ABSENT)


def test_a_person_who_files_between_the_two_calls_ends_the_row_without_a_fault(env: Env) -> None:
    key, _move, _folder = proposed(env)
    target = PersonBetween()
    wired = {**env.targets, Effect.FOLDER_MOVE: target}
    out = env.dispatcher(wired, admission=L3).run(key)
    assert (out.status, target.calls) == ("outcome_unknown", 2) and env.alarms.codes() == ["effect.superseded"]


class PutBack:
    """The fake move, wrapped: its response is lost, and a person puts the message back before the read (EM16 G-F45)."""

    def __init__(self, env: Env) -> None:
        self.inner, self.env = targets(env.world)[Effect.FOLDER_MOVE], env
        self.safe_to_repeat, self.visibility_seconds = self.inner.safe_to_repeat, self.inner.visibility_seconds
        self.absence_is_decisive, self.call_timeout_seconds = self.inner.absence_is_decisive, self.inner.call_timeout_seconds

    def call(self, action: dict[str, object], payload: dict[str, object]) -> str:
        return self.inner.call(action, payload)

    def read(self, action: dict[str, object], payload: dict[str, object]) -> ReadResult:
        self.env.world.put_message(BOX, "AAMk-1", "inbox")  # MODEL Clerk drags it back before V2 reads
        return self.inner.read(action, payload)


def test_g_f45_a_lost_response_never_moves_a_message_a_person_put_back(env: Env) -> None:
    key, _move, _folder = proposed(env)
    env.world.plan(Effect.FOLDER_MOVE, "drop")
    wired = {**env.targets, Effect.FOLDER_MOVE: PutBack(env)}
    out = env.dispatcher(wired, admission=L3).run(key)
    assert (out.status, out.calls) == ("outcome_unknown", 1) and env.world.calls(Effect.FOLDER_MOVE) == 1
    assert env.world.folder_of(BOX, "AAMk-1") == "inbox"  # where the person put it
    assert env.alarms.codes() == ["effect.outcome_unknown"]
    assert targets(env.world)[Effect.FOLDER_MOVE].absence_is_decisive is False
