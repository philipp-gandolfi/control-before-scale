"""Clock tests for the deadline sweep and the branch calendar (Design 5.7 «clock», Engineering Standard 1.8): across
the end of daylight saving time (November 1, 2026) and its start (March 14, 2027), a delayed run, a catch-up, and a
repeated run that proposes nothing twice."""

import datetime as dt
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
import yaml

from emh import contracts
from emh.domain import facts
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import ClientTier, Effect, State, Tier
from emh.domain.errors import DomainError
from emh.domain.facts import Fact, FactKind
from emh.domain.model import WorkItem
from emh.inbound import deadlines

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE: dict[str, Any] = yaml.safe_load((ROOT / "config/examples/templates/ocean-import-clerk.v3.yaml").read_text())
HOU = BranchCalendar.from_contract(TEMPLATE["calendar"])
CHI = HOU.zone_name
BOX = "OCEAN-IMPORT-HOU01"


def local(y: int, m: int, d: int, h: int = 0, mi: int = 0) -> dt.datetime:
    return dt.datetime(y, m, d, h, mi, tzinfo=ZoneInfo(CHI))


def test_one_business_day_across_the_end_of_daylight_saving_keeps_the_local_hour() -> None:
    friday = local(2026, 10, 30, 10)  # CDT, UTC-5
    due = HOU.add_business_days(friday, 1)
    assert due == local(2026, 11, 2, 10) and due.utcoffset() == dt.timedelta(hours=-6)  # CST, UTC-6
    assert due.astimezone(dt.UTC) - friday.astimezone(dt.UTC) == dt.timedelta(days=3, hours=1)  # November 1 has 25 hours
    spring = HOU.add_business_days(local(2027, 3, 12, 10), 1)
    assert spring == local(2027, 3, 15, 10) and spring.utcoffset() == dt.timedelta(hours=-5)


def test_business_seconds_skip_nights_weekends_and_the_dst_night() -> None:
    assert HOU.business_seconds(local(2026, 10, 30, 16), local(2026, 11, 2, 9)) == 2 * 3600
    assert HOU.business_seconds(local(2026, 11, 2, 9), local(2026, 10, 30, 16)) == 0
    assert HOU.add_business_seconds(local(2026, 10, 30, 16), 2 * 3600) == local(2026, 11, 2, 9)
    assert HOU.add_business_seconds(local(2026, 11, 1, 3), 0) == local(2026, 11, 2, 8)  # Sunday: the next opening
    assert HOU.add_business_seconds(local(2026, 11, 30, 16), 3600) == local(2026, 11, 30, 17)  # exactly at closing


def test_business_start_and_closing() -> None:
    assert HOU.business_start(local(2026, 11, 30, 7)) == local(2026, 11, 30, 8)
    assert HOU.business_start(local(2026, 11, 30, 12)) == local(2026, 11, 30, 12)
    assert HOU.business_start(local(2026, 11, 30, 17)) == local(2026, 12, 1, 8)
    assert HOU.business_start(local(2026, 12, 5, 12)) == local(2026, 12, 7, 8)  # Saturday
    assert HOU.close_of_business_day(local(2026, 12, 4, 18), 0) == local(2026, 12, 7, 17)  # Friday evening: Monday
    assert HOU.close_of_business_day(local(2026, 12, 4, 9), 1) == local(2026, 12, 7, 17)
    assert HOU.next_business_day(dt.date(2026, 12, 4)) == dt.date(2026, 12, 7)


def test_calendar_guards() -> None:
    cases = [
        (lambda: BranchCalendar("US/Central", frozenset({0}), dt.time(8), dt.time(17)), "window.zone"),
        (lambda: BranchCalendar(CHI, frozenset(), dt.time(8), dt.time(17)), "calendar.days"),
        (lambda: BranchCalendar(CHI, frozenset({7}), dt.time(8), dt.time(17)), "calendar.days"),
        (lambda: BranchCalendar(CHI, frozenset({0}), dt.time(17), dt.time(8)), "calendar.hours"),
        (lambda: BranchCalendar.from_contract({**TEMPLATE["calendar"], "business_days": ["Mon", "Fun"]}), "calendar.days"),
        (lambda: BranchCalendar.from_contract({**TEMPLATE["calendar"], "opens": "8h"}), "calendar.time"),
        (lambda: HOU.business_days_before(dt.date(2026, 12, 1), 0), "calendar.count"),
        (lambda: HOU.add_business_days(local(2026, 12, 1), 0), "calendar.count"),
        (lambda: HOU.close_of_business_day(local(2026, 12, 1), -1), "calendar.count"),
        (lambda: HOU.add_business_seconds(local(2026, 12, 1), -1), "calendar.count"),
        (lambda: HOU.business_start(dt.datetime(2026, 12, 1, 9)), "calendar.naive"),  # noqa: DTZ001
    ]
    for make, code in cases:
        with pytest.raises(DomainError) as exc:
            make()
        assert exc.value.code == code
    mondays = frozenset(dt.date(2026, 1, 5) + dt.timedelta(weeks=w) for w in range(600))
    never = BranchCalendar(CHI, frozenset({0}), dt.time(8), dt.time(17), mondays)
    for walk in (
        lambda: never.business_days_before(dt.date(2037, 1, 1), 1),
        lambda: never.business_day_on_or_after(dt.date(2026, 1, 1)),
        lambda: HOU.business_seconds(local(2026, 1, 1), local(2040, 1, 1)),
        lambda: HOU.add_business_seconds(local(2026, 1, 1), 10**9),
    ):
        with pytest.raises(DomainError) as exc:
            walk()
        assert exc.value.code == "calendar.walk"


@pytest.mark.parametrize(
    ("client", "expected"),
    [(ClientTier.A, local(2026, 11, 30, 17)), (ClientTier.B, local(2026, 11, 30, 17)), (ClientTier.C, local(2026, 12, 1, 17)),
     (ClientTier.D, local(2026, 12, 2, 17)), (ClientTier.E, local(2026, 12, 2, 17)), (None, local(2026, 12, 2, 17))],
)  # fmt: skip
def test_reply_targets_by_client_tier(client: ClientTier | None, expected: dt.datetime) -> None:
    assert deadlines.they_wait_due(local(2026, 11, 30, 9), client, TEMPLATE, HOU) == expected


def test_we_wait_tiers_shift_for_a_and_b_clients() -> None:
    assert deadlines.we_wait_tier(Tier.W2, ClientTier.A, TEMPLATE) is Tier.W1
    assert deadlines.we_wait_tier(Tier.W1, ClientTier.B, TEMPLATE) is Tier.W1  # already the fastest
    assert deadlines.we_wait_tier(Tier.W4, ClientTier.C, TEMPLATE) is Tier.W4
    assert deadlines.we_wait_tier(Tier.W4, None, TEMPLATE) is Tier.W4
    assert deadlines.we_wait_due(local(2026, 11, 30, 9), Tier.W4, TEMPLATE, HOU) == local(2026, 12, 4, 9)
    assert deadlines.review_due(local(2026, 11, 30, 16), 8, HOU) == local(2026, 12, 1, 15)


def _client_wait(item: WorkItem, opened: dt.datetime, due: dt.datetime) -> WorkItem:
    item, _ = facts.apply(item, Fact(FactKind.OWNER_ASSIGNED), opened)
    item, _ = facts.apply(item, Fact(FactKind.INBOUND_REQUEST, due_at=due), opened)
    return item


def _our_wait(item: WorkItem, opened: dt.datetime, due: dt.datetime) -> WorkItem:
    item, _ = facts.apply(item, Fact(FactKind.OWNER_ASSIGNED), opened)
    item, _ = facts.apply(item, Fact(FactKind.OUR_REQUEST_SEEN, tier=Tier.W1, due_at=due), opened)
    return item


def test_the_sweep_escalates_our_waits_and_proposes_od_for_client_waits(make_item: Any) -> None:
    opened = local(2026, 11, 30, 9)
    client = _client_wait(make_item(), opened, local(2026, 11, 30, 17))
    ours = _our_wait(make_item(workitem_id="7a52c8e9-1d3b-4a1c-8d9e-8f6f1c2d0e7a"), opened, local(2026, 12, 1, 9))
    before = deadlines.sweep(
        [client, ours], local(2026, 11, 30, 16, 59), HOU, mailbox_code=BOX, rule_version="ocean-import-clerk@3"
    )
    assert before.items == {} and before.proposals == {}
    r = deadlines.sweep([client, ours], local(2026, 12, 1, 9), HOU, mailbox_code=BOX, rule_version="ocean-import-clerk@3")
    assert r.items[ours.workitem_id].state is State.ESCALATED and client.workitem_id not in r.items  # U1: stays waiting
    (od,) = r.proposals.values()
    assert od["key"]["effect"] == Effect.CATEGORY_SET.value and od["key"]["business_id"].endswith("|wait:1|cat:OD")
    assert contracts.check("action.v1", od) == []


def test_twice_the_deadline_in_business_time_tells_the_desk_lead(make_item: Any) -> None:
    client = _client_wait(make_item(), local(2026, 11, 30, 9), local(2026, 11, 30, 17))  # eight business hours
    # twice the deadline: eight more business hours from Monday's close, Tuesday 08:00 to 16:00
    early = deadlines.sweep([client], local(2026, 12, 1, 15, 59), HOU, mailbox_code=BOX, rule_version="v")
    assert [p["key"]["effect"] for p in early.proposals.values()] == ["category.set"]
    late = deadlines.sweep([client], local(2026, 12, 1, 16), HOU, mailbox_code=BOX, rule_version="v")
    assert sorted(p["key"]["effect"] for p in late.proposals.values()) == ["category.set", "escalate"]
    assert all(contracts.check("action.v1", p) == [] for p in late.proposals.values())


def test_a_delayed_run_catches_up_in_stages_and_a_repeated_run_adds_nothing(make_item: Any) -> None:
    opened = local(2026, 11, 30, 9)
    items = [
        _client_wait(make_item(workitem_id=f"6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e{i:02x}"), opened, local(2026, 11, 30, 17))
        for i in range(5)
    ]
    late = local(2026, 12, 7, 10)  # the sweep did not run for a week
    first = deadlines.sweep(items, late, HOU, mailbox_code=BOX, rule_version="v", batch=3)
    assert first.remaining == 2 and len(first.proposals) == 6  # three OD and three desk-lead notices
    rest = deadlines.sweep(items[3:], late, HOU, mailbox_code=BOX, rule_version="v", batch=3)
    assert rest.remaining == 0 and len(rest.proposals) == 4
    again = deadlines.sweep(items, late, HOU, mailbox_code=BOX, rule_version="v")
    assert set(again.proposals) == set(first.proposals) | set(rest.proposals)  # the same keys: nothing twice


def test_the_wait_cycle_counts_waits_and_a_missing_opening_counts_from_the_creation(make_item: Any) -> None:
    item = _client_wait(make_item(), local(2026, 11, 30, 9), local(2026, 11, 30, 17))
    assert deadlines.wait_cycle(item) == 1 and deadlines.wait_cycle(make_item()) == 0
    bare = WorkItem.model_construct(**{**dict(item), "history": []})  # an item from before history was kept
    r = deadlines.sweep([bare], local(2026, 12, 9, 9), HOU, mailbox_code=BOX, rule_version="v")
    # C6 v2, EM22 G-F89: the desk lead counts from the work item's creation instead of falling away
    assert sorted(p["key"]["effect"] for p in r.proposals.values()) == ["category.set", "escalate"]
