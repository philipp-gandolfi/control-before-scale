"""Tests written for the survivors of C2's first mutation run (MUTANTS.md, «C2 v1»): each pins a behavior of the
branch calendar, ENT28 or the ENT28 domain check that no test had pinned before. One more since C2 v2: a mutant that
looped until the process was killed is now refused fast and the same way in every run."""

import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from emh import contracts
from emh.domain import keys
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import Effect
from emh.domain.errors import DomainError
from emh.domain.keys import ActionKey

CHI = ZoneInfo("America/Chicago")
WEEK = {"time_zone": "America/Chicago", "business_days": ["Mon", "Tue", "Wed", "Thu", "Fri"], "opens": "08:30", "closes": "17:15"}


def test_opening_and_closing_keep_their_minutes() -> None:  # kills _hhmm__mutmut_7
    cal = BranchCalendar.from_contract(WEEK)
    assert (cal.opens, cal.closes) == (dt.time(8, 30), dt.time(17, 15))


def test_holidays_pass_through_from_the_contract() -> None:  # kills from_contract__mutmut_27
    cal = BranchCalendar.from_contract(WEEK, [dt.date(2026, 12, 25)])
    assert cal.holidays == frozenset({dt.date(2026, 12, 25)}) and not cal.is_business_day(dt.date(2026, 12, 25))


def test_a_branch_that_opens_when_it_closes_is_refused() -> None:  # kills __post_init____mutmut_17
    with pytest.raises(DomainError) as exc:
        BranchCalendar("America/Chicago", frozenset({0}), dt.time(9), dt.time(9))
    assert exc.value.code == "calendar.hours"


def test_a_seven_day_branch_is_allowed() -> None:  # kills __post_init____mutmut_5
    assert BranchCalendar("America/Chicago", frozenset(range(7)), dt.time(0), dt.time(23, 59)).is_business_day(
        dt.date(2026, 12, 6)
    )


class _NoOffset(dt.tzinfo):
    def utcoffset(self, _d: dt.datetime | None) -> dt.timedelta | None:
        return None

    def dst(self, _d: dt.datetime | None) -> dt.timedelta | None:
        return None


def test_a_zone_without_an_offset_counts_as_naive() -> None:  # kills _local__mutmut_1
    cal = BranchCalendar.from_contract(WEEK)
    with pytest.raises(DomainError) as exc:
        cal.business_start(dt.datetime(2026, 12, 1, 9, tzinfo=_NoOffset()))
    assert exc.value.code == "calendar.naive"


def test_a_business_day_outside_the_span_adds_no_second() -> None:  # kills business_seconds__mutmut_34
    cal = BranchCalendar.from_contract(WEEK)
    evening = dt.datetime(2026, 11, 30, 18, 0, tzinfo=CHI)
    morning = dt.datetime(2026, 12, 1, 7, 0, tzinfo=CHI)
    assert cal.business_seconds(evening, morning) == 0


def test_the_opening_minute_is_business_time() -> None:  # kills business_start__mutmut_6
    cal = BranchCalendar.from_contract(WEEK)
    opening = dt.datetime(2026, 12, 1, 8, 30, tzinfo=CHI)
    assert cal.business_start(opening) == opening


def test_the_end_reminder_check_names_its_reason() -> None:  # kills action_domain__mutmut_48, _49, _50
    bid = "quote:Q-1|reminder:end:2026-02-30"
    key = ActionKey(Effect.QUOTE_REMIND, bid, "owner:staff:0a1b2c3d4e5f6071", "none")
    row = {
        "schema_version": "action.v1",
        "key": key.as_dict(),
        "key_hash": key.key_hash(),
        "canonical_tuple_b64": key.tuple_b64(),
        "key_label": key.label(),
        "status": "shadow",
        "fence": 0,
        "calls": 0,
        "rule": {"rule_id": "quote-cycle", "rule_version": "ocean-import-clerk@3"},
        "mode": "shadow",
        "created_at": "2026-12-01T15:00:00Z",
    }
    assert contracts.check("action.v1", row) == ["the reminder before the end names no real date (ENT28)"]
    good = keys.quote_reminder_end_id("Q-1", dt.date(2026, 2, 28))
    assert good == "quote:Q-1|reminder:end:2026-02-28"


def test_a_tuple_of_two_fields_of_different_lengths_decodes_in_order() -> None:  # decode_tuple__mutmut_25, fast
    """`i = 4` instead of `i += 4` re-reads the first field and loops; with fields of different lengths it fails at once,
    so the mutant is killed by this test before a slower one can run out of memory (C2 v2, final mutation run)."""
    data = keys.canonical_tuple(("a", "bbb"))
    assert data == b"\x00\x00\x00\x01a\x00\x00\x00\x03bbb"
    assert keys.decode_tuple(data) == ("a", "bbb")
