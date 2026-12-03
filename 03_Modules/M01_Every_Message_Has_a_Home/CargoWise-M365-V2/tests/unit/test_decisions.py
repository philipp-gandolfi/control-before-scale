"""Gandolfi Insight's decisions of November 28, 2026 (Logbuch v11): ENT25 phone closure, ENT26 Pareto tiers, ENT27 quote dates."""

import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from emh import contracts
from emh.domain import client_tier, facts, quotes
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.client_tier import Override, apply_overrides, assign_tiers, folder_prefixes
from emh.domain.enums import ClientTier, ClosureMethod, ReviewReason, State
from emh.domain.errors import DomainError
from emh.domain.facts import Fact, FactKind
from emh.domain.model import WorkItem

T0 = dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)
HOU = BranchCalendar.from_contract(
    {"time_zone": "America/Chicago", "business_days": ["Mon", "Tue", "Wed", "Thu", "Fri"], "opens": "08:00", "closes": "17:00"}
)
A, B, C, D, E = ClientTier


def client_wait(make_item: Callable[..., WorkItem]) -> WorkItem:
    item, _ = facts.apply(make_item(), Fact(FactKind.OWNER_ASSIGNED), T0)
    item, _ = facts.apply(item, Fact(FactKind.INBOUND_REQUEST, due_at=T0 + dt.timedelta(hours=2)), T0)
    assert item.state is State.WAITING_ON_US
    return item


# ---------------------------------------------------------------- ENT25


def test_ent25_a_client_wait_closes_by_phone(make_item: Callable[..., WorkItem]) -> None:
    item = client_wait(make_item)
    done, outcome = facts.apply(item, Fact(FactKind.ANSWERED_BY_PHONE), T0 + dt.timedelta(minutes=30))
    assert outcome.applied and done.state is State.DONE
    assert done.closure is not None and done.closure.method is ClosureMethod.PERSON_ANSWERED_BY_PHONE
    assert done.history is not None and done.history[-1].fact == "answered_by_phone"
    assert contracts.check("workitem.v1", done.to_obj()) == []


@pytest.mark.parametrize("state_fact", [None, FactKind.FIRST_SENT_REPLY])
def test_ent25_only_from_a_client_wait(make_item: Callable[..., WorkItem], state_fact: FactKind | None) -> None:
    item = client_wait(make_item) if state_fact else facts.apply(make_item(), Fact(FactKind.OWNER_ASSIGNED), T0)[0]
    if state_fact:
        item, _ = facts.apply(item, Fact(state_fact), T0)  # answered: the person marks it answered instead
    same, outcome = facts.apply(item, Fact(FactKind.ANSWERED_BY_PHONE), T0)
    assert (same.state, outcome.reason) == (item.state, "no_effect_in_state")


def test_ent25_no_other_fact_takes_the_phone_transition(make_item: Callable[..., WorkItem]) -> None:
    done, _ = facts.apply(client_wait(make_item), Fact(FactKind.ANSWERED_BY_PHONE), T0)
    obj = done.to_obj()
    obj["history"][-1]["fact"] = "first_sent_reply"
    assert any("only by answered_by_phone" in e for e in contracts.check("workitem.v1", obj))


# ---------------------------------------------------------------- ENT26


def test_ent26_the_blueprint_example() -> None:
    volumes = {"CUS-KEL": 420, "CUS-ALD": 240, "CUS-MER": 100, "CUS-VEB": 40}
    tiers = assign_tiers(volumes)
    assert tiers == {"CUS-KEL": A, "CUS-ALD": B, "CUS-MER": C, "CUS-VEB": D}
    assert folder_prefixes(volumes, tiers) == {"CUS-KEL": "A1", "CUS-ALD": "B1", "CUS-MER": "C1", "CUS-VEB": "D1"}


def _share(volumes: dict[str, int], tiers: dict[str, ClientTier], upto: ClientTier) -> float:
    order = list(ClientTier)
    total = sum(volumes.values())
    return sum(v for c, v in volumes.items() if order.index(tiers[c]) <= order.index(upto)) / total


VOLUMES = st.dictionaries(
    st.integers(min_value=0, max_value=999).map(lambda i: f"CUS-{i:03d}"),
    st.one_of(st.just(0), st.integers(min_value=1, max_value=10_000)),
    min_size=1,
    max_size=60,
)


@given(volumes=VOLUMES, data=st.data())
@example(volumes={"CUS-000": 0, "CUS-001": 0}, data=None)
@example(volumes={"CUS-000": 5, "CUS-001": 5, "CUS-002": 1}, data=None)
def test_ent26_pareto_properties(volumes: dict[str, int], data: st.DataObject | None) -> None:
    """ENT26 with hypothesis since C2 (Logbuch v17, section 3): the properties of Logbuch v11 for any desk."""
    tiers = assign_tiers(volumes)
    if sum(volumes.values()) == 0:
        assert set(tiers.values()) == {E}
        return
    order = list(ClientTier)
    top = max(volumes, key=lambda c: volumes[c])
    assert tiers[top] is A  # the largest client is always A
    for c1, v1 in volumes.items():
        for c2, v2 in volumes.items():
            if v1 == v2:
                assert tiers[c1] is tiers[c2]  # equal volume, equal tier
            if v1 > v2:
                assert order.index(tiers[c1]) <= order.index(tiers[c2])  # more volume is never a worse tier
    assert _share(volumes, tiers, A) >= 0.50 and _share(volumes, tiers, B) >= 0.80
    assert _share(volumes, tiers, C) >= 0.95 and _share(volumes, tiers, D) >= 0.99
    assert all(tiers[c] is E for c in volumes if volumes[c] == 0)
    items = list(volumes.items())
    shuffled = dict(data.draw(st.permutations(items)) if data is not None else reversed(items))
    assert assign_tiers(shuffled) == tiers  # the order of the input changes nothing


@pytest.mark.parametrize("bad", [[0.5, 0.8, 0.95], [0.5, 0.95, 0.8, 0.99], [0.0, 0.8, 0.95, 0.99], [0.5, 0.8, 0.95, 1.0]])
def test_ent26_thresholds_are_checked(bad: list[float]) -> None:
    with pytest.raises(DomainError) as exc:
        assign_tiers({"CUS-KEL": 1}, bad)
    assert exc.value.code == "tier.thresholds"


def test_ent26_overrides_need_a_reason_and_a_known_client() -> None:
    tiers = assign_tiers({"CUS-KEL": 420, "CUS-VEB": 1})
    with pytest.raises(DomainError):
        Override(A, " ")
    assert apply_overrides(tiers, {"CUS-VEB": Override(B, "new contract, MODEL")})["CUS-VEB"] is B
    with pytest.raises(DomainError):
        apply_overrides(tiers, {"CUS-ZZZ": Override(A, "unknown")})
    with pytest.raises(DomainError):
        assign_tiers({"CUS-KEL": -1})
    assert client_tier.DEFAULT_THRESHOLDS == (0.50, 0.80, 0.95, 0.99)
    with pytest.raises(DomainError):
        folder_prefixes({"CUS-KEL": 420}, tiers)  # volumes and tiers must name the same clients


def test_ent26_the_template_carries_five_tiers(template: dict[str, Any]) -> None:
    assert template["client_tier"]["tiers"] == [t.value for t in ClientTier]
    assert template["client_tier"]["thresholds"] == list(client_tier.DEFAULT_THRESHOLDS)
    assert set(template["waiting"]["they_wait"]) == {t.value for t in ClientTier}


# ---------------------------------------------------------------- ENT27


def _on(reminders: list[quotes.Reminder]) -> list[tuple[dt.date, int | None]]:
    return [(r.on, r.day) for r in reminders]


def test_ent27_reminders_fall_before_the_quotes_own_date() -> None:
    """ENT27, with ENT28 since C2: the desk days before the end, plus one reminder two business days before it."""
    sent = dt.date(2026, 12, 1)  # a Tuesday
    # Valid to Thursday, December 31: two business days before is Tuesday the 29th, which is day 28, so only one goes.
    assert _on(quotes.reminder_dates(sent, dt.date(2026, 12, 31), [7, 21, 28], calendar=HOU, before_end_business_days=2)) == [
        (dt.date(2026, 12, 8), 7),
        (dt.date(2026, 12, 22), 21),
        (dt.date(2026, 12, 29), 28),
    ]
    # Valid to Tuesday, December 15: day 7, then Friday the 11th before the end.
    assert _on(quotes.reminder_dates(sent, dt.date(2026, 12, 15), [7, 21, 28], calendar=HOU, before_end_business_days=2)) == [
        (dt.date(2026, 12, 8), 7),
        (dt.date(2026, 12, 11), None),
    ]
    # O9, closed by ENT28: a quote valid seven days gets the reminder before the end (Friday, December 4).
    assert _on(quotes.reminder_dates(sent, dt.date(2026, 12, 8), [7, 21, 28], calendar=HOU, before_end_business_days=2)) == [
        (dt.date(2026, 12, 4), None)
    ]


def test_ent27_no_date_means_review_never_a_default() -> None:
    assert quotes.validity_review(None) is ReviewReason.QUOTE_VALIDITY_MISSING
    assert quotes.validity_review(dt.date(2026, 12, 31)) is None
    with pytest.raises(DomainError):
        quotes.reminder_dates(dt.date(2026, 12, 1), dt.date(2026, 11, 30), [7], calendar=HOU, before_end_business_days=2)
    with pytest.raises(DomainError):
        quotes.reminder_dates(dt.date(2026, 12, 1), dt.date(2026, 12, 31), [7, 7], calendar=HOU, before_end_business_days=2)


def test_ent27_the_template_has_no_default(template: dict[str, Any]) -> None:
    assert "validity_days_default" not in template["quotes"]
    assert template["quotes"]["validity_source"] == "quote_date"
    bad = dict(template, quotes=dict(template["quotes"], validity_days_default=30))
    assert contracts.check("template.v1", bad) != []
