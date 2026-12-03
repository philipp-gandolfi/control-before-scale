"""ENT28 (Logbuch v16, section 3): one more reminder to the owner, two business days before the validity date,
counted in the branch calendar; only one if it falls on day 7, 21 or 28; none if it does not lie after the sending
day; never to the customer. With the quote cycle around it (Design 2B.5, ENT27)."""

import datetime as dt
from pathlib import Path
from typing import Any

import pytest
import yaml

from emh import contracts
from emh.domain import keys, quotes
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import DecidedBy, QuoteReason, QuoteStage, ReviewReason
from emh.domain.errors import DomainError
from emh.inbound import quote_cycle

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE: dict[str, Any] = yaml.safe_load((ROOT / "config/examples/templates/ocean-import-clerk.v3.yaml").read_text())
HOU = BranchCalendar.from_contract(TEMPLATE["calendar"])
AT = dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))
OWNER = "staff:0a1b2c3d4e5f6071"
SENT = dt.date(2026, 12, 1)  # Tuesday


def days(valid_until: dt.date, sent: dt.date = SENT, cal: BranchCalendar = HOU) -> list[tuple[dt.date, int | None]]:
    return [
        (r.on, r.day) for r in quotes.reminder_dates(sent, valid_until, [7, 21, 28], calendar=cal, before_end_business_days=2)
    ]


def test_ent28_two_business_days_before_the_end() -> None:
    assert days(dt.date(2027, 1, 29)) == [  # valid to Friday, January 29: the reminder on Wednesday the 27th
        (dt.date(2026, 12, 8), 7),
        (dt.date(2026, 12, 22), 21),
        (dt.date(2026, 12, 29), 28),
        (dt.date(2027, 1, 27), None),
    ]


def test_ent28_counts_business_days_across_a_weekend() -> None:
    assert days(dt.date(2026, 12, 14))[-1] == (dt.date(2026, 12, 10), None)  # Monday end: Thursday before
    assert days(dt.date(2026, 12, 13))[-1] == (dt.date(2026, 12, 10), None)  # a Sunday end: Thursday as well
    assert HOU.business_days_before(dt.date(2026, 12, 12), 2) == dt.date(2026, 12, 10)  # a Saturday end


@pytest.mark.parametrize(
    ("valid_until", "day"), [(dt.date(2026, 12, 10), 7), (dt.date(2026, 12, 24), 21), (dt.date(2026, 12, 31), 28)]
)
def test_ent28_on_day_7_21_or_28_only_one_reminder_goes(valid_until: dt.date, day: int) -> None:
    result = days(valid_until)
    assert result[-1] == (SENT + dt.timedelta(days=day), day)  # the desk day keeps its key
    assert len({on for on, _ in result}) == len(result) and all(d is not None for _, d in result)


def test_ent28_not_after_the_sending_day_means_no_reminder() -> None:
    assert days(dt.date(2026, 12, 3)) == []  # end Thursday: Monday the 30th lies before sending
    assert days(dt.date(2026, 12, 2)) == []
    assert days(SENT) == []
    assert days(dt.date(2026, 12, 4)) == [(dt.date(2026, 12, 2), None)]  # end Friday: Wednesday, the day after sending
    assert days(dt.date(2026, 12, 7)) == [(dt.date(2026, 12, 3), None)]


def test_ent28_uses_the_branch_calendar() -> None:
    six_days = BranchCalendar("America/Chicago", frozenset(range(6)), dt.time(8), dt.time(12))  # Monday to Saturday
    assert days(dt.date(2026, 12, 14), cal=six_days)[-1] == (dt.date(2026, 12, 11), None)
    holiday = BranchCalendar("America/Chicago", frozenset(range(5)), dt.time(8), dt.time(17), frozenset({dt.date(2026, 12, 10)}))
    assert days(dt.date(2026, 12, 14), cal=holiday)[-1] == (dt.date(2026, 12, 9), None)


def test_ent28_bounds() -> None:
    for bad in (0, 11):
        with pytest.raises(DomainError) as exc:
            quotes.reminder_dates(SENT, dt.date(2027, 1, 29), [7], calendar=HOU, before_end_business_days=bad)
        assert exc.value.code == "quote.before_end"
    assert quotes.reminder_dates(SENT, dt.date(2027, 1, 29), [], calendar=HOU, before_end_business_days=10)[0].on == dt.date(
        2027, 1, 15
    )
    assert quotes.reminder_dates(SENT, dt.date(2027, 1, 29), [], calendar=HOU, before_end_business_days=1)[0].on == dt.date(
        2027, 1, 28
    )


def test_ent28_keys_carry_the_validity_date() -> None:
    end = quotes.Reminder(dt.date(2027, 1, 27), None)
    assert end.business_id("Q-HOU-26-0412", dt.date(2027, 1, 29)) == "quote:Q-HOU-26-0412|reminder:end:2027-01-29"
    assert (
        quotes.Reminder(dt.date(2026, 12, 8), 7).business_id("Q-HOU-26-0412", dt.date(2027, 1, 29))
        == "quote:Q-HOU-26-0412|reminder:7"
    )
    with pytest.raises(DomainError) as exc:
        keys.quote_reminder_end_id("q lower", dt.date(2027, 1, 29))
    assert exc.value.code == "bid.quote"


def test_ent28_the_template_field_is_required_and_bounded() -> None:
    assert TEMPLATE["version"] == 3 and TEMPLATE["quotes"]["reminder_before_end_business_days"] == 2
    assert TEMPLATE["quotes"]["reminders_to"] == "owner"
    assert contracts.check("template.v1", TEMPLATE) == []
    for value in (0, 11, "2", None):
        bad = {**TEMPLATE, "quotes": {**TEMPLATE["quotes"], "reminder_before_end_business_days": value}}
        assert contracts.check("template.v1", bad) != []
    missing = {**TEMPLATE, "quotes": {k: v for k, v in TEMPLATE["quotes"].items() if k != "reminder_before_end_business_days"}}
    assert contracts.check("template.v1", missing) != []


def test_ent28_the_plan_proposes_one_shadow_row_per_reminder_to_the_owner() -> None:
    plan = quote_cycle.plan(
        "Q-HOU-26-0412", sent_on=SENT, valid_until=dt.date(2027, 1, 29), template=TEMPLATE, calendar=HOU, owner_ref=OWNER, at=AT
    )
    assert plan.review is None and len(plan.rows) == 4
    assert [r["key"]["business_id"] for r in plan.rows] == [
        "quote:Q-HOU-26-0412|reminder:7",
        "quote:Q-HOU-26-0412|reminder:21",
        "quote:Q-HOU-26-0412|reminder:28",
        "quote:Q-HOU-26-0412|reminder:end:2027-01-29",
    ]
    for row in plan.rows:
        assert contracts.check("action.v1", row) == [] and row["status"] == "shadow" and row["calls"] == 0
        assert row["key"]["target_instance"] == f"owner:{OWNER}" and "@" not in row["key"]["target_instance"]
        assert row["rule"]["rule_version"] == "ocean-import-clerk@3"
    again = quote_cycle.plan(
        "Q-HOU-26-0412", sent_on=SENT, valid_until=dt.date(2027, 1, 29), template=TEMPLATE, calendar=HOU, owner_ref=OWNER, at=AT
    )
    assert [r["key_hash"] for r in again.rows] == [r["key_hash"] for r in plan.rows]  # a repeated run is the same keys
    moved = quote_cycle.plan(
        "Q-HOU-26-0412", sent_on=SENT, valid_until=dt.date(2027, 2, 5), template=TEMPLATE, calendar=HOU, owner_ref=OWNER, at=AT
    )
    assert moved.rows[-1]["key"]["business_id"].endswith("end:2027-02-05")  # a corrected date is a new fact


def test_ent28_never_to_the_customer() -> None:
    customer = {**TEMPLATE, "quotes": {**TEMPLATE["quotes"], "reminders_to": "customer"}}
    with pytest.raises(DomainError) as exc:
        quote_cycle.plan(
            "Q-1", sent_on=SENT, valid_until=dt.date(2027, 1, 29), template=customer, calendar=HOU, owner_ref=OWNER, at=AT
        )
    assert exc.value.code == "quote.reminders_to"


def test_ent27_a_quote_without_its_date_goes_to_review() -> None:
    plan = quote_cycle.plan("Q-1", sent_on=SENT, valid_until=None, template=TEMPLATE, calendar=HOU, owner_ref=OWNER, at=AT)
    assert plan.review is ReviewReason.QUOTE_VALIDITY_MISSING and plan.rows == ()


def test_due_reminders_catch_up_after_a_late_run() -> None:
    plan = quote_cycle.plan(
        "Q-1", sent_on=SENT, valid_until=dt.date(2027, 1, 29), template=TEMPLATE, calendar=HOU, owner_ref=OWNER, at=AT
    )
    assert quote_cycle.due(plan, dt.date(2026, 12, 7)) == ()
    assert len(quote_cycle.due(plan, dt.date(2026, 12, 8))) == 1
    assert len(quote_cycle.due(plan, dt.date(2026, 12, 30))) == 3  # three days missed: all three, each once by key
    assert len(quote_cycle.due(plan, dt.date(2027, 1, 29))) == 4


def test_expiry_and_decisions() -> None:
    q = {"stage": "open", "valid_until": "2027-01-29", "reason": None, "decided_by": None}
    assert quote_cycle.expire(q, dt.date(2027, 1, 29)) == q  # valid through its date
    expired = quote_cycle.expire(q, dt.date(2027, 1, 30))
    assert expired == {"stage": "expired", "valid_until": "2027-01-29", "reason": None, "decided_by": "expiry"}
    assert quote_cycle.expire(expired, dt.date(2027, 3, 1)) == expired
    accepted = quote_cycle.decide(q, QuoteStage.ACCEPTED, DecidedBy.PERSON)
    assert accepted["stage"] == "accepted" and accepted["decided_by"] == "person"
    rejected = quote_cycle.decide(q, QuoteStage.REJECTED, DecidedBy.CARGOWISE_QUOTE_STATUS, QuoteReason.PRICE)
    assert rejected["reason"] == "PRICE"
    for args, code in [
        ((accepted, QuoteStage.REJECTED, DecidedBy.PERSON, QuoteReason.PRICE), "quote.decided"),
        ((q, QuoteStage.ACCEPTED, DecidedBy.EXPIRY), "quote.decider"),
        ((q, QuoteStage.REJECTED, DecidedBy.PERSON), "quote.decision"),
        ((q, QuoteStage.ACCEPTED, DecidedBy.PERSON, QuoteReason.OTHER), "quote.decision"),
    ]:
        with pytest.raises(DomainError) as exc:
            quote_cycle.decide(*args)
        assert exc.value.code == code
