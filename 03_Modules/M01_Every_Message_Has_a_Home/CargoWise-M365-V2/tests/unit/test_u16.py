"""Gandolfi Insight's decision U16 (Logbuch v24): a time written with `-00:00` («offset unknown», RFC 3339 section 4.3) is read in
the zone of its environment, the branch zone of the record it belongs to; without an environment it is refused, never
guessed as UTC. The contract layer checks the format only, and `-00:00` is valid RFC 3339."""

import datetime as dt
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from mails import raw
from pydantic import ValidationError
from receiving import BOX, NOW, readmodel, receiver

from emh import contracts
from emh.domain import model, timestamps
from emh.domain.enums import ReviewReason
from emh.domain.errors import DomainError

CHICAGO = ZoneInfo("America/Chicago")


def test_u16_unknown_offset_without_an_environment_is_refused() -> None:
    for value in ("2026-11-30T09:00:00-00:00", "2026-11-30T09:00:00.5-00:00"):
        with pytest.raises(DomainError) as err:
            timestamps.parse_date_time(value)
        assert err.value.code == "time.unknown_offset"


def test_u16_unknown_offset_is_the_wall_time_of_the_environment() -> None:
    at = timestamps.parse_date_time("2026-11-30T09:00:00.25-00:00", local_zone=CHICAGO)
    assert at == dt.datetime(2026, 11, 30, 15, 0, 0, 250000, tzinfo=dt.UTC)
    assert at.utcoffset() == dt.timedelta(hours=-6) and at.tzinfo is CHICAGO
    summer = timestamps.parse_date_time("2026-07-01T09:00:00-00:00", local_zone=CHICAGO)
    assert summer.utcoffset() == dt.timedelta(hours=-5)


def test_u16_overlap_and_gap_follow_fold_zero() -> None:
    overlap = timestamps.parse_date_time("2026-11-01T01:30:00-00:00", local_zone=CHICAGO)
    assert overlap.utcoffset() == dt.timedelta(hours=-5)  # the earlier instant, still daylight time
    gap = timestamps.parse_date_time("2026-03-08T02:30:00-00:00", local_zone=CHICAGO)
    assert gap.utcoffset() == dt.timedelta(hours=-6)  # the offset before the gap


def test_u16_known_offsets_ignore_the_environment() -> None:
    for value, offset in (
        ("2026-11-30T09:00:00Z", dt.timedelta(0)),
        ("2026-11-30T09:00:00+00:00", dt.timedelta(0)),
        ("2026-11-30T09:00:00-00:30", dt.timedelta(minutes=-30)),
        ("2026-11-30T09:00:00+05:45", dt.timedelta(hours=5, minutes=45)),
        ("2026-11-30T09:00:00-01:00", dt.timedelta(hours=-1)),
        ("2026-11-30T09:00:00-06:00", dt.timedelta(hours=-6)),
    ):
        at = timestamps.parse_date_time(value, local_zone=CHICAGO)
        assert at.utcoffset() == offset and at == timestamps.parse_date_time(value), value
    assert timestamps.parse_date_time("2026-11-30T09:00:00-00:00", local_zone=dt.UTC).utcoffset() == dt.timedelta(0)


def test_u16_the_contract_checks_the_format_and_the_mirror_needs_the_environment(examples: dict[str, Any]) -> None:
    ev = dict(examples["event.v1"], occurred_at="2026-11-30T09:00:00-00:00")
    assert contracts.check("event.v1", ev) == []
    with pytest.raises(ValidationError):
        model.parse("event.v1", ev)
    parsed = model.parse("event.v1", ev, local_zone=CHICAGO)
    assert parsed.occurred_at == dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)  # type: ignore[attr-defined]
    assert parsed.to_obj()["occurred_at"] == "2026-11-30T09:00:00-06:00"


def test_u16_a_read_model_exported_in_branch_time_is_fresh() -> None:
    fresh = readmodel(NOW)
    fresh["snapshot"]["exported_at"] = "2026-11-30T08:30:00-00:00"  # 08:30 in Houston, half an hour ago
    out = receiver(model=fresh).receive(raw(), BOX, "AAMkAGI2-u16-1", NOW)
    assert ReviewReason.STALE_READMODEL not in out.review_reasons and out.workitem.job == "S900000010"
    old = readmodel(NOW)
    old["snapshot"]["exported_at"] = "2026-11-30T07:30:00-00:00"  # 07:30 in Houston: past the 60 minutes
    out = receiver(model=old).receive(raw(), BOX, "AAMkAGI2-u16-2", NOW)
    assert ReviewReason.STALE_READMODEL in out.review_reasons
