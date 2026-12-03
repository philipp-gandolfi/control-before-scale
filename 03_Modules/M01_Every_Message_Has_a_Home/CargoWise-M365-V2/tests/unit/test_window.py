"""Window IDs across daylight saving (November 1, 2026; March 14, 2027) and the year boundary."""

import datetime as dt

import pytest

from emh.domain import window
from emh.domain.errors import DomainError

UTC = dt.UTC
CHI = "America/Chicago"


def at(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text)


def test_examples() -> None:
    assert window.window_id(at("2026-11-30T14:00:00-06:00"), CHI, "week") == "2026-W49@America/Chicago"
    assert window.window_id(at("2026-12-01T05:59:00+00:00"), CHI, "day") == "2026-11-30@America/Chicago"


def test_end_of_daylight_saving_2026() -> None:
    # 01:59 CDT and 01:00 CST on Sunday, November 1, 2026: both still ISO week 44
    before, after = at("2026-11-01T06:59:00+00:00"), at("2026-11-01T07:00:00+00:00")
    assert window.window_id(before, CHI, "week") == window.window_id(after, CHI, "week") == "2026-W44@America/Chicago"
    w45 = window.parse("2026-W45@America/Chicago")
    assert w45 is not None
    assert w45.start() == at("2026-11-02T06:00:00+00:00")  # Monday 00:00 CST
    assert not w45.contains(at("2026-11-02T05:59:59+00:00"))
    assert w45.contains(at("2026-11-02T06:00:00+00:00"))


def test_start_of_daylight_saving_2027() -> None:
    w10 = window.parse("2027-W10@America/Chicago")
    assert w10 is not None
    assert w10.start() == at("2027-03-08T06:00:00+00:00")  # Monday 00:00 CST
    assert w10.end() == at("2027-03-15T05:00:00+00:00")  # Monday 00:00 CDT: the week is one hour short
    assert window.window_id(at("2027-03-14T08:30:00+00:00"), CHI, "week") == "2027-W10@America/Chicago"


def test_year_boundary() -> None:
    assert window.window_id(at("2026-12-31T12:00:00-06:00"), CHI, "week") == "2026-W53@America/Chicago"
    assert window.window_id(at("2027-01-03T23:59:00-06:00"), CHI, "week") == "2026-W53@America/Chicago"
    assert window.window_id(at("2027-01-04T00:00:00-06:00"), CHI, "week") == "2027-W01@America/Chicago"


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("2027-W53@America/Chicago", "window.week"),
        ("2026-02-30@America/Chicago", "window.day"),
        ("2026-W49@Mars/Olympus", "window.zone"),
        ("2026-W49", "window.format"),
        ("W49@America/Chicago", "window.format"),
    ],
)
def test_refusals(text: str, code: str) -> None:
    with pytest.raises(DomainError) as exc:
        window.parse(text)
    assert exc.value.code == code
    assert window.check(text) != []


def test_none_and_naive() -> None:
    assert window.parse("none") is None
    assert window.check("none") == []
    with pytest.raises(DomainError) as exc:
        window.window_id(dt.datetime(2026, 11, 30, 14, 0), CHI, "week")  # noqa: DTZ001 - naive on purpose
    assert exc.value.code == "window.naive"


def test_ident_round_trip() -> None:
    for text in ("2026-W53@America/Chicago", "2027-W01@Europe/Zurich", "2026-11-01@America/Chicago"):
        w = window.parse(text)
        assert w is not None
        assert w.ident() == text
