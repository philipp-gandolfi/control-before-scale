"""C6 v1: the Monday Scorecard as data (Design 6.4 and 6.5): what it counts, what it hides, what it compares with."""

import datetime as dt
from typing import Any

import pytest
from measure_support import (
    BOX,
    BOX2,
    CATALOG,
    DUE49,
    OTHER,
    W49,
    ZONE,
    cells,
    charter,
    client_wait,
    in_review,
    new,
    our_request,
    readmodel,
    shipments,
    step,
    teams,
)

from emh.domain.facts import FactKind
from emh.domain.model import WorkItem
from emh.measure import scorecard
from emh.measure.charter import Charter
from emh.measure.scorecard import Quality, ScorecardError

FRESH = Quality(1.0, 20, 3, False)
DAY = dt.timedelta(days=1)


def build(items: list[WorkItem], *, audience: str = "operations", c: Charter | None = None, **kw: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "week": "2026-W49",
        "audience": audience,
        "zone_name": ZONE,
        "items": items,
        "team_of": teams,
        "readmodel": readmodel(shipments(ocean=30, air=4)),
        "catalog": CATALOG,
        "charter": c or charter(min_shipments=20),
        "q": FRESH,
        "at": DUE49,
    } | kw
    return scorecard.build(**args)


def inquiries(n: int, *, job: str | None = "S900000001", at: dt.datetime = W49 + DAY, box: str = BOX) -> list[WorkItem]:
    return [new(f"q{n}-{i}-{box}-{at:%j}", received=at, job=job, boxes=(box,)) for i in range(n)]


def test_status_inquiries_count_per_open_shipment_of_the_branch_by_mode() -> None:
    items = inquiries(7) + inquiries(3, job=None) + inquiries(2, at=W49 - DAY)  # two arrived the week before
    doc = build(items, readmodel=readmodel([*shipments(ocean=30, air=4, closed=9), ("X900000001", "ocean", "open")]))
    got = cells(doc)
    assert got[("status_inquiries_per_shipment", "OCEAN-IMPORT", "ocean")] == (7, 30, False)  # linked to ocean jobs
    assert got[("status_inquiries_per_shipment", "OCEAN-IMPORT", "all")] == (10, 34, False)  # linked or not, every mode
    assert ("status_inquiries_per_shipment", "OCEAN-IMPORT", "air") not in got  # the team has no air job: no row
    assert doc["claims"] == {"causal_claim_allowed": False, "charter_version": "model-1"}


def test_a_ratio_above_one_is_a_valid_scorecard() -> None:
    """Decision 210: a week of disruption can bring more inquiries than open shipments; the contract allows it."""
    doc = build(inquiries(45), c=charter(min_shipments=20))
    assert cells(doc)[("status_inquiries_per_shipment", "OCEAN-IMPORT", "ocean")] == (45, 30, False)


def test_small_cells_small_teams_and_unlisted_teams_are_suppressed_with_null_counts() -> None:
    items = inquiries(6) + inquiries(6, box=OTHER, job=None)
    doc = build(items, readmodel=readmodel(shipments(ocean=12, air=4)))
    got = cells(doc)
    assert got[("status_inquiries_per_shipment", "OCEAN-IMPORT", "ocean")] == (None, None, True)  # 12 < 20 shipments
    assert got[("status_inquiries_per_shipment", "AIR-EXPORT", "all")] == (None, None, True)  # not in the charter
    small = build(inquiries(6), c=charter(min_shipments=20, teams={"OCEAN-IMPORT": 4, "AIR-EXPORT": 12}))
    assert all(r["suppressed"] for r in small["rows"])  # four people: never shown (Design 6.4)
    assert all(v is None for r in small["rows"] for v in (r["numerator"], r["denominator"], *r["comparison"].values()))


def test_stale_data_suppresses_every_rate_and_allows_no_claim() -> None:
    doc = build(inquiries(9), q=Quality(0.5, 400, 90, True))
    assert doc["quality"]["stale"] is True and doc["rows"] and all(r["suppressed"] for r in doc["rows"])
    assert doc["claims"]["causal_claim_allowed"] is False


def test_the_link_share_and_the_phone_closures_count_business_mail_and_client_waits() -> None:
    linked = inquiries(4)
    unlinked = inquiries(2, job=None)
    noise = [new(f"n{i}", received=W49 + DAY, cls="noise_newsletter") for i in range(5)]
    waits = [client_wait(f"w{i}", received=W49 + DAY, due=W49 + 2 * DAY) for i in range(6)]
    phoned = [step(w, FactKind.ANSWERED_BY_PHONE, W49 + 3 * DAY) for w in waits[:2]]
    replied = [
        step(step(w, FactKind.FIRST_SENT_REPLY, W49 + 3 * DAY), FactKind.PERSON_MARKED_ANSWERED, W49 + 4 * DAY)
        for w in waits[2:5]
    ]
    late = step(waits[5], FactKind.ANSWERED_BY_PHONE, DUE49 + DAY)  # closed after the week: not this week's
    got = cells(build(linked + unlinked + noise + phoned + replied + [late]))
    assert got[("share_linked_to_job", "OCEAN-IMPORT", "all")] == (4, 12, False)  # 4 + 2 + 6 waits are business mail
    assert got[("client_waits_closed_by_phone", "OCEAN-IMPORT", "all")] == (2, 5, False)


def test_the_state_metrics_count_overdue_waits_escalations_and_the_review_list_when_the_report_is_made() -> None:
    open_waits = [client_wait(f"o{i}", received=W49 + DAY, due=(DUE49 - DAY) if i < 2 else (DUE49 + DAY)) for i in range(5)]
    ours = [our_request(f"r{i}", received=W49 + DAY, due=W49 + 2 * DAY) for i in range(5)]
    ours[:3] = [step(r, FactKind.DEADLINE_PASSED, W49 + 3 * DAY) for r in ours[:3]]
    review = [in_review(f"v{i}", received=W49 + DAY, due=(DUE49 - DAY) if i < 4 else (DUE49 + DAY)) for i in range(6)]
    got = cells(build(open_waits + ours + review))
    assert got[("client_waits_overdue", "OCEAN-IMPORT", "all")] == (2, 5, False)
    assert got[("requests_escalated", "OCEAN-IMPORT", "all")] == (3, 5, False)
    assert got[("review_items_overdue", "OCEAN-IMPORT", "all")] == (4, 6, False)


def test_a_report_made_a_day_late_leaves_out_the_state_of_today_and_says_so() -> None:
    items = [client_wait(f"o{i}", received=W49 + DAY, due=W49 + 2 * DAY) for i in range(5)]
    on_time = build(items, at=DUE49 + DAY - dt.timedelta(seconds=1))
    late = build(items, at=DUE49 + DAY)
    assert "client_waits_overdue" in {r["metric"] for r in on_time["rows"]}
    assert "client_waits_overdue" not in {r["metric"] for r in late["rows"]}
    assert scorecard.LATE in late["not_measured"] and scorecard.LATE not in on_time["not_measured"]


def test_each_audience_gets_its_own_metrics() -> None:
    items = inquiries(9) + [in_review(f"v{i}", received=W49 + DAY, due=DUE49 + DAY) for i in range(5)]
    seen = {a: {r["metric"] for r in build(items, audience=a)["rows"]} for a in ("branch_manager", "operations", "it")}
    assert seen["it"] == {"share_linked_to_job", "review_items_overdue"}
    assert "status_inquiries_per_shipment" in seen["branch_manager"] and "review_items_overdue" not in seen["branch_manager"]
    assert seen["operations"] == set(scorecard.COMPUTED)


def test_a_message_counts_once_per_team_and_the_comparison_mailbox_only_as_a_comparison() -> None:
    both = [new(f"b{i}", received=W49 + DAY, job="S900000001", boxes=(BOX, BOX2)) for i in range(6)]
    there = inquiries(8, box=BOX2)
    plain = cells(build(both + there))
    assert plain[("status_inquiries_per_shipment", "OCEAN-IMPORT", "ocean")] == (14, 30, False)
    compared = build(both + there, c=charter(min_shipments=20, comparison_mailbox=BOX2))
    row = next(r for r in compared["rows"] if (r["metric"], r["mode"]) == ("status_inquiries_per_shipment", "ocean"))
    assert (row["numerator"], row["denominator"]) == (6, 30)  # the pilot's own copies only
    assert row["comparison"]["comparison_mailbox"] == round(14 / 30, 6)  # the comparison mailbox received all 14


def test_comparisons_come_from_the_scorecards_published_before() -> None:
    c = charter(min_shipments=20, first_week="2026-W48", baseline_weeks=["2026-W48", "2026-W49"])
    w48 = build(inquiries(6, at=W49 - DAY), week="2026-W48", c=c, at=DUE49 - 7 * DAY)
    w49 = build(inquiries(9) + inquiries(6, at=W49 - DAY), c=c)
    w50 = build(
        inquiries(3, at=W49 + 8 * DAY), week="2026-W50", c=c, at=DUE49 + 7 * DAY, earlier={"2026-W48": w48, "2026-W49": w49}
    )
    row = next(r for r in w50["rows"] if (r["metric"], r["mode"]) == ("status_inquiries_per_shipment", "ocean"))
    assert row["comparison"]["previous_week"] == round(9 / 30, 6)
    assert row["comparison"]["shadow_weeks"] == round((6 + 9) / 60, 6)  # the sum of the numerators over the denominators
    assert row["comparison"]["comparison_mailbox"] is None
    alone = build(inquiries(9), c=c)  # nothing published before: no comparison, never a zero
    first = next(r for r in alone["rows"] if (r["metric"], r["mode"]) == ("status_inquiries_per_shipment", "ocean"))
    assert set(first["comparison"].values()) == {None}


def test_quality_is_stale_without_a_round_a_snapshot_or_enough_coverage() -> None:
    c = charter()
    fresh = {BOX: DUE49 - dt.timedelta(minutes=4), BOX2: DUE49 - dt.timedelta(minutes=8)}
    q = scorecard.quality(at=DUE49, last_rounds=fresh, exported_at=DUE49 - dt.timedelta(minutes=30),
                          max_readmodel_minutes=60, delta_window=dt.timedelta(minutes=30), charter=c)  # fmt: skip
    assert q == Quality(1.0, 30, 8, False)

    def stale(**kw: Any) -> bool:
        args: dict[str, Any] = {
            "at": DUE49,
            "last_rounds": fresh,
            "exported_at": DUE49 - dt.timedelta(minutes=30),
            "max_readmodel_minutes": 60,
            "delta_window": dt.timedelta(minutes=30),
            "charter": c,
        }
        return scorecard.quality(**(args | kw)).stale

    assert stale(last_rounds={}) and stale(last_rounds={BOX: None, BOX2: DUE49}) and stale(exported_at=None)
    assert stale(exported_at=DUE49 - dt.timedelta(minutes=61))
    assert stale(last_rounds={BOX: DUE49, BOX2: DUE49 - dt.timedelta(minutes=45)})  # coverage 0.5 under 0.95
    assert stale(charter=charter(max_backlog_minutes=5), last_rounds={BOX: DUE49 - dt.timedelta(minutes=6)})
    assert scorecard.quality(at=DUE49, last_rounds={}, exported_at=None, max_readmodel_minutes=60,
                             delta_window=dt.timedelta(minutes=30), charter=c) == Quality(0.0, 0, 0, True)  # fmt: skip


def test_a_catalog_without_a_metric_an_unknown_audience_and_a_broken_document_are_refused() -> None:
    short = {"schema_version": "metrics.v1", "metrics": CATALOG["metrics"][:5]}
    with pytest.raises(ScorecardError, match="the metric catalog lacks share_linked_to_job"):
        build([], catalog=short)
    with pytest.raises(ScorecardError, match="no audience it"):
        build([], audience="it", c=charter(audiences=["branch_manager"]))
    with pytest.raises(ScorecardError, match="team_code"):
        build(inquiries(9), team_of=lambda _code: "ocean import")  # not a team code: the contract refuses it
    with pytest.raises(ScorecardError, match="does not compute"):
        scorecard.Counter([], readmodel(), DUE49).count("mood_of_the_desk", "all", (W49, DUE49))


def test_one_mailbox_without_a_round_counts_against_coverage_and_nothing_more() -> None:
    """EM22 G-F85: nineteen of twenty fresh is the MODEL charter's 0.95; the twentieth is named for the alarm."""
    boxes = {f"OPS-MODEL-{n:02d}": DUE49 - dt.timedelta(minutes=5) for n in range(1, 20)}
    q = scorecard.quality(at=DUE49, last_rounds=boxes | {"OPS-MODEL-20": None}, exported_at=DUE49 - dt.timedelta(minutes=20),
                          max_readmodel_minutes=60, delta_window=dt.timedelta(minutes=30), charter=charter())  # fmt: skip
    assert (q.stale, q.capture_coverage, q.not_fresh) == (False, 0.95, ("OPS-MODEL-20",))
    late = boxes | {"OPS-MODEL-19": DUE49 - dt.timedelta(minutes=31), "OPS-MODEL-20": None}
    q = scorecard.quality(at=DUE49, last_rounds=late, exported_at=DUE49 - dt.timedelta(minutes=20),
                          max_readmodel_minutes=60, delta_window=dt.timedelta(minutes=30), charter=charter())  # fmt: skip
    assert q.stale and q.not_fresh == ("OPS-MODEL-19", "OPS-MODEL-20")  # 31 minutes is past the window of 30


def test_a_suppressed_mode_takes_the_team_s_all_modes_row_with_it() -> None:
    """EM22 G-F90 (O38): otherwise the hidden cell is the difference of all modes and the modes shown."""
    items = inquiries(6) + inquiries(4, job="A900000001") + inquiries(6, job=None)
    doc = build(items, readmodel=readmodel(shipments(ocean=30, air=12)))  # air below the 20 shipments of the charter
    got = cells(doc)
    assert got[("status_inquiries_per_shipment", "OCEAN-IMPORT", "air")] == (None, None, True)
    assert got[("status_inquiries_per_shipment", "OCEAN-IMPORT", "all")] == (None, None, True)
    assert got[("status_inquiries_per_shipment", "OCEAN-IMPORT", "ocean")] == (6, 30, False)  # the main mode stays
    shown = cells(build(items, readmodel=readmodel(shipments(ocean=30, air=25))))
    assert shown[("status_inquiries_per_shipment", "OCEAN-IMPORT", "all")] == (16, 55, False)


def test_g_f110_a_round_past_the_charter_backlog_names_its_mailbox_inside_the_delta_window() -> None:
    """EM24 G-F110: a charter below the delta window (5 minutes, legal) still names the mailbox that broke it."""
    c = charter(max_backlog_minutes=5)
    rounds = {"OPS-MODEL-1": DUE49 - dt.timedelta(minutes=10), "OPS-MODEL-2": None}
    q = scorecard.quality(at=DUE49, last_rounds=rounds, exported_at=DUE49 - dt.timedelta(minutes=1),
                          max_readmodel_minutes=60, delta_window=dt.timedelta(minutes=30), charter=c)  # fmt: skip
    assert q.stale and q.not_fresh == ("OPS-MODEL-2",) and q.late_backlog == ("OPS-MODEL-1",)
    model = scorecard.quality(at=DUE49, last_rounds={"OPS-MODEL-1": DUE49 - dt.timedelta(minutes=90)},
                              exported_at=DUE49 - dt.timedelta(minutes=1), max_readmodel_minutes=60,
                              delta_window=dt.timedelta(minutes=30), charter=charter())  # fmt: skip
    assert model.not_fresh == model.late_backlog == ("OPS-MODEL-1",)  # the MODEL charter: 60 > 30, named either way
