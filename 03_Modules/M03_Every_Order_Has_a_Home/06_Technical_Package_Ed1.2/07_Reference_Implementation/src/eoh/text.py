"""Customer-facing dates and times in AP style, in the branch time zone."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

_AP_MONTHS = {
    1: "Jan.",
    2: "Feb.",
    3: "March",
    4: "April",
    5: "May",
    6: "June",
    7: "July",
    8: "Aug.",
    9: "Sept.",
    10: "Oct.",
    11: "Nov.",
    12: "Dec.",
}


def ap_date(value: date) -> str:
    return f"{_AP_MONTHS[value.month]} {value.day}"


def ap_clock(value: datetime) -> str:
    """8:03 a.m., 10 a.m., noon, midnight."""
    if value.hour == 12 and value.minute == 0:
        return "noon"
    if value.hour == 0 and value.minute == 0:
        return "midnight"
    suffix = "a.m." if value.hour < 12 else "p.m."
    hour = value.hour % 12 or 12
    if value.minute:
        return f"{hour}:{value.minute:02d} {suffix}"
    return f"{hour} {suffix}"


def to_local(value: datetime, zone: str) -> datetime:
    return value.astimezone(ZoneInfo(zone))


def iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")
