"""O17: the twenty notification scenarios of EM03 (N01 to N20) as tests (C6 v2).

In the pilot CargoWise is the only emitter and V2 counts its notices afterwards, once per fact (Design 1.3, 1.4). Each
scenario's notice events become the read model's notice rows as CargoWise reports them, replays included; the counting
rule must count every fact once, every replay as a repeat and a failed dispatch apart, as the scenario's pass
conditions say. The expected outputs (profiles P to C) are the emitter's, for the notification matrix: a critical event
goes out at once and no digest may swallow it. The scenarios are MODEL data transcribed from EM03 Track 1."""

import datetime as dt
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from emh.notify import count

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = json.loads((ROOT / "corpus/realism/EM03_notifications_v1.json").read_text(encoding="utf-8"))
CASES = {c["case"]: c for c in SCENARIOS["cases"]}
TIMING = {"D": "digest", "E": "bundle", "R": "scheduled"}  # every other profile goes out when it is eligible
JOBS = {j["job_number"] for j in json.loads((ROOT / "corpus/realism/EM03_readmodel_v1.json").read_text(encoding="utf-8"))["jobs"]}


def _rows(case: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"job": e.get("job", case["job"]), "trigger_milestone": e["trigger"], "reported_eta": e["reported"], "topic": e["topic"],
         "channel": e["channel"], "dispatch_result": e["dispatch"], "sent_at": e["arrived"]}
        for e in case["events"] if e["kind"] == "notice"
    ]  # fmt: skip


def _model(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {"branch": {"code": "HOU-01", "time_zone": SCENARIOS["zone"]}, "jobs": [{"recent_proactive_notifications": rows}]}


def test_the_twenty_scenarios_are_complete_and_ordered() -> None:
    assert sorted(CASES) == [f"N{i:02d}" for i in range(1, 21)]
    sections = {"status_eta": 5, "missing_pod": 5, "exception": 5, "duplicate_invoice": 5}
    assert Counter(c["section"] for c in CASES.values()) == sections
    for c in CASES.values():
        times = [dt.datetime.fromisoformat(e["arrived"]) for e in c["events"]]
        assert times == sorted(times), c["case"]
        assert all(dt.date(2026, 11, 16) <= t.date() <= dt.date(2026, 11, 20) for t in times), c["case"]
        assert {c["job"], *(e.get("job", c["job"]) for e in c["events"])} <= JOBS, c["case"]
        assert {o["profile"] for o in c["outputs"]} <= set(SCENARIOS["profiles"]), c["case"]
        assert {o["about"] for o in c["outputs"]} <= {e["event"] for e in c["events"]}, c["case"]
        for i, e in enumerate(c["events"]):  # a replay repeats an event that came before it
            assert not e["replay"] or any(x["event"] == e["event"] for x in c["events"][:i]), c["case"]


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_counting_rule_counts_each_fact_once(case: str) -> None:
    c = CASES[case]
    got = count.count(_model(_rows(c)))
    assert {"sent": got.sent, "repeats": got.repeats, "failed": got.failed, "unknown": got.unknown} == c["count"], c["pass"]
    replays = sum(1 for e in c["events"] if e["kind"] == "notice" and e["replay"])
    assert got.repeats >= replays  # a replay never adds a fact (N01, N02, N11, N13, N16, N19, N20)


def test_a_replay_adds_nothing_and_a_revision_is_a_new_fact() -> None:
    n02 = count.count(_model(_rows(CASES["N02"])))
    assert (n02.sent, n02.repeats, n02.by_topic) == (5, 1, {"estimated_arrival": 5})  # five ETAs: CargoWise sent five
    assert count.count(_model(_rows(CASES["N19"]))).sent == 2  # a changed amount is a revision
    assert count.count(_model(_rows(CASES["N20"]))).sent == 2  # the supplier scope keeps two invoices apart
    assert count.count(_model(_rows(CASES["N17"]))).by_channel == {"portal": 1}  # the first accepted submission owns it


def test_the_failed_attempt_is_counted_apart_from_its_fallback() -> None:
    n12 = count.count(_model(_rows(CASES["N12"])))
    assert (n12.sent, n12.failed, n12.by_channel) == (1, 1, {"email": 1})


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_expected_outputs_fit_the_notification_matrix(case: str) -> None:
    """Design 1.3: one emitter per event, CargoWise in the pilot, and a critical event never in a digest."""
    c = CASES[case]
    trigger = {e["event"]: e["trigger"] for e in c["events"] if e["kind"] == "notice"}
    rows = [
        {"event": trigger[o["about"]], "emitter": "cargowise", "timing": TIMING.get(o["profile"], "immediate")}
        for o in c["outputs"]
    ]
    assert count.check_matrix(rows) == [], case


def test_a_digest_for_a_critical_event_is_refused() -> None:
    rows = [{"event": "customs_hold", "emitter": "cargowise", "timing": "digest"}]
    assert count.check_matrix(rows) == ["customs_hold: a critical event is sent at once; no digest may swallow it"]
    assert [o["profile"] for o in CASES["N12"]["outputs"]] == ["T", "U"] and CASES["N14"]["outputs"] == []
