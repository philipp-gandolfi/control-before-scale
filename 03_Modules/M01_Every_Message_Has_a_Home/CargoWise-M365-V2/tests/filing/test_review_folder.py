"""What stays for a person, and fail-open per mailbox (Design 2A.14, M25)."""

import datetime as dt

from effects_support import AlarmLog
from filing_support import AT, BOX, BOX2, item, token

from emh.adapters.memory import MemoryEpisodes
from emh.adapters.sql.sqlite import SqliteEpisodes, SqliteStore
from emh.domain.enums import Effect, Mode, Stage
from emh.effects.outbox import Admission
from emh.filing.review_folder import STOPPED, FailOpen, candidates, held

LIMITED = Admission(Mode.LIMITED, frozenset(Stage), frozenset(Effect) - {Effect.TEAMS_POST})
LATE = AT + dt.timedelta(hours=9)  # past the eight hours a review item of the support module gets


def test_held_items_and_their_candidates() -> None:
    assert held(item("r1", review="no_match")) and held(item("r2", high_risk=["bank_change"], review="high_risk_bank_change"))
    assert not held(item("r3", job="S900000007"))
    several = dict(token("S900000011"), readmodel_matches=2, matched_jobs=["S900000011", "S900000012"], resolved_job=None)
    several["evidence"] = "none"
    w = item(
        "r4", refs=[several, dict(token("S900000039"), evidence="none")], review="several_matches", job_suggested="S900000041"
    )
    assert candidates(w) == ("S900000011", "S900000012", "S900000039", "S900000041")
    assert candidates(item("r5", review="no_match")) == ()


def test_fail_open_is_per_mailbox_and_alarms_once_per_episode() -> None:
    alarms = AlarmLog()
    gate = FailOpen(alarms, MemoryEpisodes())
    overdue = item("r6", review="no_match")  # its copy is in BOX
    assert gate.admission(LIMITED, BOX2, [overdue], LATE) is LIMITED  # another mailbox is not held back
    stopped = gate.admission(LIMITED, BOX, [overdue], LATE)
    assert stopped.dispatchable == LIMITED.dispatchable - STOPPED and stopped.stages == LIMITED.stages
    assert Effect.FOLDER_MOVE_REVERSE in stopped.dispatchable  # undoing is not new mail
    gate.admission(LIMITED, BOX, [overdue], LATE)
    assert alarms.codes() == ["review.fail_open"]
    assert gate.admission(LIMITED, BOX, [overdue], AT) is LIMITED  # back within the deadline
    gate.admission(LIMITED, BOX, [overdue], LATE)
    assert alarms.codes() == ["review.fail_open", "review.fail_open"]  # a new episode alarms again


def test_fail_open_applies_to_limited_and_write_only_and_can_be_switched_off() -> None:
    overdue = [item("r7", review="no_match")]
    shadow = Admission(Mode.SHADOW, frozenset(), frozenset())
    assert FailOpen(AlarmLog(), MemoryEpisodes()).admission(shadow, BOX, overdue, LATE) is shadow
    write = Admission(Mode.WRITE, frozenset(), frozenset({Effect.FOLDER_MOVE, Effect.EDOCS_ATTACH}))
    assert FailOpen(AlarmLog(), MemoryEpisodes()).admission(write, BOX, overdue, LATE).dispatchable == {Effect.EDOCS_ATTACH}
    off = FailOpen(AlarmLog(), MemoryEpisodes(), enabled=False)
    assert off.admission(LIMITED, BOX, overdue, LATE) is LIMITED
    assert not FailOpen.overdue([item("r8", job="S900000007")], BOX, LATE)  # no open review item at all


def test_g_f51_two_processes_and_a_restart_raise_one_alarm_per_episode(store: SqliteStore) -> None:
    alarms = AlarmLog()
    overdue = [item("r9", review="no_match")]
    first, second = FailOpen(alarms, SqliteEpisodes(store)), FailOpen(alarms, SqliteEpisodes(store))
    first.admission(LIMITED, BOX, overdue, LATE)
    second.admission(LIMITED, BOX, overdue, LATE)
    FailOpen(alarms, SqliteEpisodes(store)).admission(LIMITED, BOX, overdue, LATE)  # a restart
    assert alarms.codes() == ["review.fail_open"]
    later = LATE + dt.timedelta(hours=1)
    assert second.admission(LIMITED, BOX, [], later) is LIMITED  # the item was decided: the episode closes
    first.admission(LIMITED, BOX, overdue, later + dt.timedelta(hours=1))
    assert alarms.codes() == ["review.fail_open", "review.fail_open"]
    assert [closed is None for _opened, closed in store.episodes(BOX)] == [False, True]  # closed, never removed
    FailOpen(alarms, SqliteEpisodes(store)).admission(LIMITED, BOX, [], AT)  # a host whose clock runs behind
    assert store.episodes(BOX)[-1][1] == store.episodes(BOX)[-1][0]  # it never closes an episode before it opened


def test_memory_episodes_open_and_close_once() -> None:
    episodes = MemoryEpisodes()
    assert episodes.open_episode(BOX, AT) and not episodes.open_episode(BOX, AT)
    assert episodes.close_episode(BOX, LATE) and not episodes.close_episode(BOX, LATE)
    assert episodes.open_episode(BOX2, AT) and episodes.log == [(BOX, AT, LATE), (BOX2, AT, None)]
