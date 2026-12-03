"""EM14, Reviewer B's review of C3 v1: one test or more per finding that C3 v2 adopts, with the review's counterexamples.

G-F18 to G-F35 name the findings. The two not adopted, G-F29 and G-F33, keep a test of the behavior that stays; the
reasons are README decisions 82 and 83.
"""

import copy
import datetime as dt
import hashlib
import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from dispatch_support import LEASE, OTHER_BOX, TID, Env, Scripted, Wrapped
from effects_support import CASES, EVERYTHING, MAILBOX, T0, AlarmLog, intended, payload, proposal
from receiving import readmodel

from emh.adapters.cargowise.export_reader import ReadModelLoader
from emh.adapters.sql.sqlite import SCHEMA, SqliteStore, hash_key
from emh.domain.enums import Effect, Mode
from emh.domain.errors import DomainError
from emh.domain.keys import ActionKey, template_folder_id
from emh.effects.dispatch import native_hash
from emh.effects.fence import LeasePolicy
from emh.effects.outbox import Admission, record
from emh.notify.count import check_matrix, count
from emh.ports.effects import (
    CallThrottledError,
    CallUncertainError,
    ReadKind,
    ReadResult,
)
from emh.ports.store import Hold, content_keys
from emh.templates.plan import plan, sanitize

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    e = Env(tmp_path)
    yield e
    e.store.close()
    e.world.db.close()


# --- G-F18: a late predecessor starts no call ---------------------------------------------------------------------


def test_g_f18_a_paused_predecessor_starts_no_call_after_a_take_over(env: Env) -> None:
    """The review's counterexample: the take-over lands between the claim and the call."""
    k = env.add(Effect.FOLDER_ENSURE)

    def claim(key_hash: str, *, fence: int, lease_until: dt.datetime, at: dt.datetime) -> bool:
        assert env.store.claim(key_hash, fence=fence, lease_until=lease_until, at=at)
        later = at + dt.timedelta(seconds=31)
        assert env.store.take_over(key_hash, old_fence=fence, fence=fence + 1, lease_until=LEASE.until(later), at=later)
        assert env.store.finish(
            key_hash, fence=fence + 1, status="outcome_unknown", native_id_hash=None, last_result="absent", attempts=1, at=later
        )
        return True

    out = env.dispatcher(store=Wrapped(env.store, claim=claim)).run(k)  # type: ignore[arg-type]
    assert (out.status, out.calls) == ("skipped", 0) and env.world.calls() == 0
    assert env.row(k)["status"] == "outcome_unknown"


def test_g_f18_a_predecessor_without_room_gives_the_row_back(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)

    def claim(key_hash: str, *, fence: int, lease_until: dt.datetime, at: dt.datetime) -> bool:
        ok = env.store.claim(key_hash, fence=fence, lease_until=lease_until, at=at)
        env.clock.advance(29)  # frozen right after the claim: one second of lease left, less than the skew
        return ok

    out = env.dispatcher(store=Wrapped(env.store, claim=claim)).run(k)  # type: ignore[arg-type]
    assert out.status == "deferred" and env.world.calls() == 0
    row = env.row(k)
    assert (row["status"], row["calls"], row["fence"]) == ("intended", 0, 1)
    again = env.dispatcher().run(k)  # the next sweep claims it with a fresh lease
    assert again.status == "published" and env.row(k)["fence"] == 2


def test_g_f18_the_second_call_is_checked_too(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)

    def taken(key_hash: str, *, fence: int, until: dt.datetime, at: dt.datetime) -> bool:
        ok = env.store.count_call(key_hash, fence=fence, until=until, at=at)
        far = at + dt.timedelta(hours=1)
        assert env.store.take_over(key_hash, old_fence=fence, fence=fence + 1, lease_until=far, at=far)
        return ok

    target = Scripted("lost")
    out = env.dispatcher({Effect.DRAFT_CREATE: target}, store=Wrapped(env.store, count_call=taken)).run(k)  # type: ignore[arg-type]
    assert (out.status, out.calls, target.calls) == ("skipped", 1, 1)

    k2 = env.add(Effect.LIST_CREATE)

    def late(key_hash: str, *, fence: int, until: dt.datetime, at: dt.datetime) -> bool:
        ok = env.store.count_call(key_hash, fence=fence, until=until, at=at)
        env.clock.advance(29)  # the process froze after counting: no room for the call any more
        return ok

    target2 = Scripted("lost")
    out2 = env.dispatcher({Effect.LIST_CREATE: target2}, store=Wrapped(env.store, count_call=late)).run(k2)  # type: ignore[arg-type]
    assert (out2.status, out2.calls, target2.calls) == ("deferred", 1, 1)  # nothing happened: back to the queue (EM15)
    assert (env.row(k2)["status"], env.row(k2)["calls"]) == ("intended", 0) and env.alarms.raised == []


def test_g_f18_a_late_predecessor_that_learned_nothing_raises_no_alarm(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)

    def take_over() -> None:
        far = T0 + dt.timedelta(hours=1)
        assert env.store.take_over(k, old_fence=1, fence=2, lease_until=far, at=far)

    out = env.dispatcher({Effect.DRAFT_CREATE: Scripted("reject", on_call=take_over)}).run(k)
    assert out.status == "skipped" and env.alarms.raised == []  # the successor's read decides, and alarms


def test_g_f18_the_lease_holds_three_call_timeouts_and_the_skew(env: Env) -> None:
    class Bounded(Scripted):
        call_timeout_seconds = 10.0

    with pytest.raises(ValueError, match=r"\(32 s\) are not below the lease"):
        env.dispatcher({Effect.DRAFT_CREATE: Bounded()})
    LeasePolicy(40.0).check({Effect.DRAFT_CREATE: Bounded()})
    with pytest.raises(ValueError, match="never negative"):
        LeasePolicy(30.0, skew_seconds=-1)


def test_g_f18_the_store_tells_room_no_room_and_lost(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    assert env.store.holds(k, fence=1, until=T0) is Hold.LOST  # still intended
    assert env.store.holds("0" * 64, fence=1, until=T0) is Hold.LOST
    assert env.store.claim(k, fence=1, lease_until=LEASE.until(T0), at=T0)
    assert env.store.holds(k, fence=1, until=T0) is Hold.ROOM
    assert env.store.holds(k, fence=1, until=LEASE.until(T0)) is Hold.NO_ROOM
    assert env.store.holds(k, fence=2, until=T0) is Hold.LOST
    assert not env.store.release(k, fence=2, not_before=T0, at=T0)
    assert env.store.release(k, fence=1, not_before=T0, at=T0)


# --- G-F19: only a decisive absence justifies a second call -------------------------------------------------------


def test_g_f19_an_absent_send_is_never_sent_twice(env: Env) -> None:
    class AbsentSend(Scripted):
        def read(self, _action: Mapping[str, Any], _payload: Mapping[str, Any]) -> ReadResult:
            return ReadResult(ReadKind.ABSENT)  # a port that wrongly reads "no sent copy" as absent

    k = env.add(Effect.SCORECARD_MAIL_SEND, draft_label="00000000-0000-5000-8000-000000000001")
    target = AbsentSend("lost")
    out = env.dispatcher({Effect.SCORECARD_MAIL_SEND: target}).run(k)
    assert (out.status, target.calls, out.last_result) == ("outcome_unknown", 1, ReadKind.UNREADABLE)


def test_g_f19_an_absence_the_target_cannot_vouch_for_is_no_read(env: Env) -> None:
    class Lagging(Scripted):
        absence_is_decisive = False

        def read(self, _action: Mapping[str, Any], _payload: Mapping[str, Any]) -> ReadResult:
            return ReadResult(ReadKind.ABSENT)  # the search index has not caught up with the draft

    k = env.add(Effect.DRAFT_CREATE)
    target = Lagging("applied-lost")
    out = env.dispatcher({Effect.DRAFT_CREATE: target}).run(k)
    assert (out.status, target.calls, target.applied) == ("outcome_unknown", 1, 1)
    assert env.row(k)["reconcile"]["last_result"] == "unreadable"

    class Trusting(Lagging):
        absence_is_decisive = True  # a target that vouches for a read it cannot vouch for

    k2 = env.add(Effect.LIST_CREATE)
    twice = Trusting("applied-lost")
    env.dispatcher({Effect.LIST_CREATE: twice}).run(k2)
    assert twice.applied == 2  # two items: why a real adapter says True only after a tenant test (PORTING.md)


# --- G-F20: a 429 is no mutation ----------------------------------------------------------------------------------


def test_g_f20_a_429_waits_inside_the_lease_and_calls_once_more(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "throttle", retry_after=5.0)
    k = env.add(Effect.DRAFT_CREATE)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls) == ("published", 1) and env.waits == [5.0]
    assert env.row(k)["calls"] == 1 and env.world.calls(Effect.DRAFT_CREATE) == 2  # the 429 reached it, applied nothing
    assert env.alarms.raised == []


def test_g_f20_a_long_429_gives_the_row_back_until_its_time(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "throttle", retry_after=60.0)
    k = env.add(Effect.DRAFT_CREATE)
    d = env.dispatcher()
    assert d.run(k).status == "deferred" and env.waits == []
    row = env.row(k)
    assert (row["status"], row["calls"], row["fence"]) == ("intended", 0, 1)
    assert d.run(k).status == "deferred" and d.sweep() == []  # nobody claims it before its time
    env.clock.advance(60)
    assert [o.status for o in d.sweep()] == ["published"] and env.row(k)["fence"] == 2


def test_g_f20_throttled_at_every_try_goes_back_to_the_queue(env: Env) -> None:
    env.world.plan(Effect.DRAFT_CREATE, "throttle", times=4, retry_after=1.0)
    k = env.add(Effect.DRAFT_CREATE)
    assert env.dispatcher().run(k).status == "deferred"
    assert env.waits == [1.0, 2.0, 4.0] and env.row(k)["status"] == "intended"  # each wait doubles (EM15 G-F37)


def test_g_f20_a_throttled_second_call(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    target = Scripted("lost", "throttle:5")
    out = env.dispatcher({Effect.DRAFT_CREATE: target}).run(k)
    assert (out.status, out.calls, target.calls) == ("published", 2, 3) and env.waits == [0.0, 5.0]
    k2 = env.add(Effect.LIST_CREATE)
    out2 = env.dispatcher({Effect.LIST_CREATE: Scripted("lost", "throttle:60")}).run(k2)
    assert (out2.status, out2.calls) == ("deferred", 1)  # a decisive absence, then a 429: nothing happened (EM15 G-F36)
    assert (env.row(k2)["status"], env.row(k2)["calls"]) == ("intended", 0)
    k3 = env.add(Effect.EDOCS_ATTACH)
    always = Scripted("lost", "throttle:1", "throttle:1", "throttle:1", "throttle:1")
    out3 = env.dispatcher({Effect.EDOCS_ATTACH: always}).run(k3)
    assert out3.status == "deferred" and env.alarms.raised == []


def test_g_f20_a_row_taken_over_during_a_429_is_left_alone(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)

    def take_over() -> None:
        far = T0 + dt.timedelta(hours=1)
        assert env.store.take_over(k, old_fence=1, fence=2, lease_until=far, at=far)

    out = env.dispatcher({Effect.DRAFT_CREATE: Scripted("throttle:60", on_call=take_over)}).run(k)
    assert out.status == "skipped" and (env.row(k)["status"], env.row(k)["fence"]) == ("calling", 2)
    with pytest.raises(ValueError, match="never negative"):
        CallThrottledError(-1)


# --- G-F21, G-F22: admission at the claim -------------------------------------------------------------------------


def test_g_f21_report_mode_does_not_claim_a_move_that_was_already_intended(env: Env) -> None:
    move = env.add(Effect.FOLDER_MOVE)
    card = env.add(Effect.SCORECARD_PUBLISH)
    d = env.dispatcher(admission=Admission(Mode.REPORT, frozenset(), frozenset(env.targets)))
    assert d.run(move).status == "skipped" and env.row(move)["status"] == "intended"
    assert [o.key_hash for o in d.sweep()] == [card]  # the scorecard still runs in `report` (Design 0.5)
    assert env.world.calls(Effect.FOLDER_MOVE) == 0


def test_g_f21_a_frozen_mailbox_is_left_alone(env: Env) -> None:
    held = env.add(Effect.CATEGORY_SET)
    other = env.add(Effect.CATEGORY_SET, target=OTHER_BOX)
    d = env.dispatcher(frozen={MAILBOX})
    assert d.run(held).status == "skipped"
    assert [o.key_hash for o in d.sweep()] == [other] and env.row(held)["status"] == "intended"
    assert env.store.due(T0, 10, effects=()) == []


# --- G-F23: a row waits for the row it builds on -------------------------------------------------------------------


def _folder(env: Env, business_id: str, parent: str, name: str, *, later: int = 0) -> tuple[str, str]:
    key = ActionKey(Effect.FOLDER_ENSURE, business_id, MAILBOX, "none")
    row = intended(Effect.FOLDER_ENSURE) | {
        "key": key.as_dict(),
        "key_hash": key.key_hash(),
        "canonical_tuple_b64": key.tuple_b64(),
        "key_label": key.label(),
        "created_at": (T0 + dt.timedelta(microseconds=later)).isoformat(),
    }
    env.store.insert(row, {"parent": parent, "name": name})
    return str(row["key_hash"]), str(row["key_label"])


def _parent_and_child(env: Env) -> tuple[str, str, str]:
    parent, label = _folder(env, template_folder_id(TID, area="10"), "inbox", "10 Clients")
    child, _ = _folder(env, template_folder_id(TID, area="10", purpose="open"), label, "21 Open", later=1)
    return parent, label, child


def test_g_f23_a_child_waits_while_its_parent_is_on_its_way(env: Env) -> None:
    parent, label, child = _parent_and_child(env)
    d = env.dispatcher()
    assert d.run(child).status == "deferred"  # the parent is still `intended`
    assert env.store.claim(parent, fence=1, lease_until=LEASE.until(T0), at=T0)
    assert d.run(child).status == "deferred" and env.world.calls() == 0  # the parent is `calling` in another process
    stored = env.store.get(parent)
    assert stored is not None
    native = env.targets[Effect.FOLDER_ENSURE].call(stored.row, stored.payload)
    assert env.store.finish(
        parent, fence=1, status="published", native_id_hash=native_hash(native), last_result=None, attempts=0, at=T0
    )
    assert d.run(child).status == "published"
    assert [(p, n) for _id, p, n, _prop in env.world.folders(MAILBOX)] == [("inbox", "10 Clients"), (label, "21 Open")]


@pytest.mark.parametrize("exists", [True, False])
def test_g_f23_after_an_unknown_parent_the_target_decides(env: Env, exists: bool) -> None:
    parent, _label, child = _parent_and_child(env)
    assert env.store.claim(parent, fence=1, lease_until=LEASE.until(T0), at=T0)
    if exists:  # the parent's response was lost, but the folder is there
        stored = env.store.get(parent)
        assert stored is not None
        env.targets[Effect.FOLDER_ENSURE].call(stored.row, stored.payload)
    assert env.store.finish(
        parent, fence=1, status="outcome_unknown", native_id_hash=None, last_result="unreadable", attempts=1, at=T0
    )
    out = env.dispatcher().run(child)
    if exists:
        assert out.status == "published"
    else:  # Graph refuses a child without its parent: a refusal, never a guess
        assert out.status == "outcome_unknown" and env.alarms.codes() == ["effect.rejected"]


def test_g_f23_a_send_waits_for_its_draft_and_a_rename_for_its_folder(env: Env) -> None:
    env.add(Effect.SCORECARD_MAIL_DRAFT)
    send = env.add(Effect.SCORECARD_MAIL_SEND, draft_label=intended(Effect.SCORECARD_MAIL_DRAFT)["key_label"])
    env.add(Effect.FOLDER_ENSURE)
    rename = env.add(Effect.FOLDER_RENAME, folder_label=intended(Effect.FOLDER_ENSURE)["key_label"])
    d = env.dispatcher()
    assert d.run(send).status == "deferred" and d.run(rename).status == "deferred"
    d.sweep()
    d.sweep()
    assert {env.row(k)["status"] for k in (send, rename)} == {"published"}


# --- G-F24: no content at any depth ------------------------------------------------------------------------------


def test_g_f24_content_is_refused_at_any_depth(env: Env) -> None:
    with pytest.raises(ValueError, match="body"):
        env.store.put_workitem("00000000-0000-4000-8000-000000000001", {"draft": {"body": "MODEL hello"}})
    with pytest.raises(ValueError, match="toRecipients"):
        env.store.insert(intended(Effect.DRAFT_CREATE), {"text_id": "status.v1", "mail": [{"toRecipients": ["x"]}]})
    shadow = proposal(Effect.DRAFT_CREATE)
    env.store.insert(shadow, payload(Effect.DRAFT_CREATE))
    with pytest.raises(ValueError, match="subject"):
        env.store.promote(shadow["key_hash"], mode="write", stage=None, payload={"subject": "MODEL"}, at=T0)
    env.store.put_workitem("w", {"history": [{"from": "new", "to": "assigned"}]})  # states, not addresses
    assert content_keys({"a": ({"Display_Name": 1},), "b": [{"ok": 1}]}) == {"Display_Name"}


# --- G-F25, G-F26: the read model ---------------------------------------------------------------------------------


def _export(doc: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    body = {k: doc[k] for k in ("branch", "organizations", "jobs")}
    raw = json.dumps(body, sort_keys=True).encode()
    counts = {"jobs": len(body["jobs"]), "organizations": len(body["organizations"])}
    return raw, {"exported_at": doc["snapshot"]["exported_at"], "row_counts": counts, "sha256": hashlib.sha256(raw).hexdigest()}


@pytest.mark.parametrize(
    ("field", "value"),
    [("customer_org_code", "CUS-NOPE"), ("carrier_org_code", "CAR-NOPE"), ("party_org_codes", ["PTY-NOPE"])],
)
def test_g_f25_a_job_that_names_a_missing_organization_is_rejected(field: str, value: object) -> None:
    doc = readmodel()
    doc["jobs"][0][field] = value
    loader = ReadModelLoader(AlarmLog())
    assert loader.load(*_export(doc)) == "readmodel.unknown_org" and loader.current is None


def test_g_f26_a_restart_finds_the_snapshot_in_force(tmp_path: Path) -> None:
    store = SqliteStore(tmp_path / "emh.sqlite")
    try:
        alarms = AlarmLog()
        first = ReadModelLoader(alarms, snapshots=store)
        assert first.restore() == "readmodel.absent" and alarms.codes() == ["readmodel.absent"]
        raw, control = _export(readmodel())
        assert first.load(raw, control) is None
        assert first.load(raw + b" ", control) == "readmodel.hash"  # a rejected export is not stored
        again = ReadModelLoader(AlarmLog(), snapshots=store)  # the process restarts
        assert again.restore() is None and again.current is not None and first.current is not None
        assert again.current.readmodel == first.current.readmodel
        store._db.execute("UPDATE snapshot SET export = ?", (raw + b" ",))
        broken = ReadModelLoader(alarms, snapshots=store)
        assert broken.restore() == "readmodel.hash" and broken.current is None  # checked again, like a new export
        assert ReadModelLoader(AlarmLog()).restore() == "readmodel.absent"  # no store at all
    finally:
        store.close()


# --- G-F27 to G-F29: notices --------------------------------------------------------------------------------------


def test_g_f27_a_critical_event_in_another_spelling_cannot_be_a_digest() -> None:
    assert check_matrix([{"event": "Customs_Hold", "emitter": "cargowise", "timing": "digest"}])
    assert check_matrix([{"event": " CUSTOMS_HOLD ", "emitter": "CargoWise", "timing": "Immediate"}]) == []
    assert check_matrix([{"event": "cutoff_missed", "emitter": "cargowise"}])  # no timing at all
    two = check_matrix([{"event": "eta_updated", "emitter": "cargowise"}, {"event": "ETA_Updated", "emitter": "v2"}])
    assert "eta_updated: two emitters" in two


def test_g_f28_one_job_and_one_instant_are_one_fact() -> None:
    base = {
        "job": "S900000010",
        "trigger_milestone": "eta_updated",
        "dispatch_result": "sent",
        "reported_eta": "2026-11-20T14:00:00Z",
    }
    notices = [base, base | {"job": "S900000010 "}, base | {"reported_eta": "2026-11-20T08:00:00-00:00"}]  # 14:00 UTC in Houston
    branch = {"code": "HOU-01", "time_zone": "America/Chicago"}
    c = count({"branch": branch, "jobs": [{"recent_proactive_notifications": notices}]})
    assert (c.sent, c.repeats) == (1, 2)
    nowhere = count({"branch": {"time_zone": "Mars/Olympus_Mons"}, "jobs": [{"recent_proactive_notifications": notices[2:]}]})
    assert nowhere.sent == 1  # without a valid branch zone the time stays text, never a guess
    assert count({"jobs": []}).sent == 0


def test_g_f29_not_adopted_two_notices_without_a_time_are_one_fact_and_one_repeat() -> None:
    n = {"job": "S900000010", "trigger_milestone": "customs_hold", "dispatch_result": "sent"}
    c = count(
        {"jobs": [{"recent_proactive_notifications": [n | {"notification_id": "NOTICE-1"}, n | {"notification_id": "NOTICE-2"}]}]}
    )
    assert (c.sent, c.repeats) == (1, 1)  # CargoWise sent the same news twice: that is what the count is for


# --- G-F30, G-F31, C-05: templates and promotion ------------------------------------------------------------------


@pytest.mark.parametrize(("area", "client"), [("21 Open", "21 open"), ("21 Open ", "21 Open"), ("21  OPEN", "21 Open")])
def test_g_f30_a_client_name_collides_with_an_area_without_case_or_spaces(area: str, client: str) -> None:
    template = {
        "template": TID,
        "categories": [],
        "areas": [{"code": "20", "name": area, "children": []}],
        "client_folder": {"name": "{org_name}", "name_max_length": 64, "children": []},
    }
    with pytest.raises(DomainError, match="collides"):
        plan(template, {"CUS-KEL": client}, {"CUS-KEL": "A1"})


def test_g_f31_a_promoted_row_takes_the_new_payload(env: Env) -> None:
    shadow = Admission(Mode.SHADOW, frozenset(), frozenset(CASES))
    row = proposal(Effect.FOLDER_ENSURE)
    assert record(env.store, row, {"parent": "inbox", "name": "A1 CUS-KEL Kelmora"}, shadow, at=T0) == "shadow"
    assert record(env.store, row, {"parent": "inbox", "name": "B1 CUS-KEL Kelmora"}, EVERYTHING, at=T0) == "intended"
    got = env.store.get(row["key_hash"])
    assert got is not None and got.payload["name"] == "B1 CUS-KEL Kelmora"
    assert record(env.store, row, {"parent": "inbox", "name": "C1 CUS-KEL Kelmora"}, EVERYTHING, at=T0) == "intended"
    got = env.store.get(row["key_hash"])
    assert got is not None and got.payload["name"] == "B1 CUS-KEL Kelmora"  # a row on its way keeps its payload


def test_c_05_a_dotted_capital_i_keeps_its_letter() -> None:
    assert sanitize("F1 CUS-IST \u0130stanbul MODEL", 64) == "F1 CUS-IST Istanbul MODEL"  # EM14 on C-05


# --- G-F32: an adapter fault ---------------------------------------------------------------------------------------


def test_g_f32_an_adapter_fault_is_read_like_a_lost_response(env: Env) -> None:
    k = env.add(Effect.DRAFT_CREATE)
    target = Scripted("applied-boom")
    out = env.dispatcher({Effect.DRAFT_CREATE: target}).run(k)
    assert (out.status, target.applied) == ("published", 1) and env.alarms.codes() == ["effect.adapter_bug"]  # EM15 G-F43
    k2 = env.add(Effect.LIST_CREATE)
    out2 = env.dispatcher({Effect.LIST_CREATE: Scripted("lost", "boom")}).run(k2)
    assert (out2.status, out2.calls) == ("outcome_unknown", 2)
    assert env.alarms.codes()[-2:] == ["effect.adapter_bug", "effect.outcome_unknown"]
    k3 = env.add(Effect.EDOCS_ATTACH)
    buggy = Scripted("boom")
    out3 = env.dispatcher({Effect.EDOCS_ATTACH: buggy}).run(k3)
    assert (out3.status, buggy.calls) == ("outcome_unknown", 1)  # a bug gets no second call (EM15 G-F43)


def test_g_f32_one_broken_row_never_stops_a_sweep(env: Env) -> None:
    bad, good = env.add(Effect.CATEGORY_SET), env.add(Effect.DRAFT_CREATE)

    def get(key_hash: str) -> Any:
        if key_hash == bad:
            raise RuntimeError("the database went away")
        return env.store.get(key_hash)

    outs = {o.key_hash: o.status for o in env.dispatcher(store=Wrapped(env.store, get=get)).sweep()}  # type: ignore[arg-type]
    assert outs == {bad: "error", good: "published"} and env.alarms.codes() == ["effect.dispatch_error"]


# --- G-F34: a successor never repeats a revision --------------------------------------------------------------------


def test_g_f34_a_successor_never_repeats_a_revision(env: Env) -> None:
    env.dispatcher().run(env.add(Effect.LIST_CREATE))
    k = env.add(Effect.LIST_REVISE, item_label=intended(Effect.LIST_CREATE)["key_label"])
    env.world.plan(Effect.LIST_REVISE, "fail")
    assert env.store.claim(k, fence=1, lease_until=LEASE.until(T0), at=T0)
    stored = env.store.get(k)
    assert stored is not None
    with pytest.raises(CallUncertainError):
        env.targets[Effect.LIST_REVISE].call(stored.row, stored.payload)
    env.clock.advance(31)
    out = env.dispatcher().run(k)
    assert (out.status, out.calls) == ("outcome_unknown", 0) and env.world.calls(Effect.LIST_REVISE) == 1


# --- G-F35: both schemas -------------------------------------------------------------------------------------------


def _tables(ddl: str) -> dict[str, set[str]]:
    """Table name to column names, from CREATE TABLE statements: comments off, constraints skipped."""
    text = "\n".join(line.split("--", 1)[0] for line in ddl.splitlines())
    out: dict[str, set[str]] = {}
    for chunk in text.split("CREATE TABLE ")[1:]:
        head, _, body = chunk.partition("(")
        name = head.replace("IF NOT EXISTS", "").replace("dbo.", "").strip()
        depth, part, parts = 0, "", []
        for ch in body:
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            if ch == "," and depth == 0:
                parts.append(part)
                part = ""
            else:
                part += ch
        parts.append(part)
        words = [p.split()[0] for p in parts if p.split()]
        out[name] = {w for w in words if w.upper() not in {"CONSTRAINT", "PRIMARY", "CHECK", "FOREIGN", "UNIQUE"}}
    return out


def test_g_f35_both_schemas_have_the_same_tables_and_columns(env: Env) -> None:
    azure = (ROOT / "docs" / "sql" / "azure-sql.v1.sql").read_text(encoding="utf-8")
    assert _tables(SCHEMA) == _tables(azure)
    assert _tables(SCHEMA)["crash"] == {"mailbox", "folder", "key_hash", "count"}  # an item's crashes (C5 v4)
    env.store.crash(MAILBOX, "inbox", "item:AAMk-MODEL-" + "x" * 900 + ":ck-1")  # past any key limit, as a hash
    stored = env.store._db.execute("SELECT key_hash FROM crash").fetchone()[0]
    assert stored == hash_key("item:AAMk-MODEL-" + "x" * 900 + ":ck-1") and len(stored) == 64


def test_g_f23_a_label_names_one_row_or_none(env: Env) -> None:
    a, b = env.add(Effect.DRAFT_CREATE), env.add(Effect.LIST_CREATE)
    label = env.row(a)["key_label"]
    found = env.store.find_label(label)
    assert found is not None and found.row["key_hash"] == a
    assert env.store.find_label("00000000-0000-5000-8000-000000000000") is None
    env.store._db.execute("UPDATE action SET key_label = ? WHERE key_hash = ?", (label, b))
    assert env.store.find_label(label) is None  # two rows with one label: no answer, never a guess


def test_copy_of_a_template_is_not_changed_by_plan() -> None:
    template = {
        "template": TID,
        "categories": [],
        "areas": [{"code": "20", "name": "21 Open", "children": []}],
        "client_folder": {"name": "{org_name}", "name_max_length": 64, "children": []},
    }
    before = copy.deepcopy(template)
    plan(template, {"CUS-KEL": "Kelmora Vessels (MODEL)"}, {"CUS-KEL": "A1"})
    assert template == before
