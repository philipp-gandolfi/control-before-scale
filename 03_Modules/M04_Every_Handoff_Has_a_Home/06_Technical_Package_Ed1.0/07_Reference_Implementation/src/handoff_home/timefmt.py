"""Time handling. Exchanged data is ISO 8601 UTC with a Z. Customer text is AP style with UTC."""

from __future__ import annotations

import re
from datetime import datetime, timezone

UTC = timezone.utc
AP_MONTHS = ("Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")
_COMPACT = re.compile(r"[0-9]{12}")
_OFFSET = re.compile(r"[+-][0-9]{2}:[0-9]{2}")


class TimeError(ValueError):
    """A time that cannot be placed on the UTC line. The reason is a stable code."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def parse_iso(text: object) -> datetime:
    """Parse ISO 8601 with Z or an explicit offset. A time without a zone is refused."""
    if not isinstance(text, str) or not text.strip():
        raise TimeError("TIME_MISSING")
    value = text.strip()
    if value[-1] in "Zz":
        value = value[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise TimeError("TIME_UNREADABLE") from exc
    if parsed.tzinfo is None:
        raise TimeError("TIME_WITHOUT_ZONE")
    return parsed.astimezone(UTC)


def parse_compact(text: object, zone: object) -> datetime:
    """EDI style CCYYMMDDHHMM with an explicit zone: UTC, Z or +HH:MM."""
    if not isinstance(text, str) or not _COMPACT.fullmatch(text):
        raise TimeError("TIME_UNREADABLE")
    if not isinstance(zone, str) or not zone.strip():
        raise TimeError("TIME_WITHOUT_ZONE")
    marker = zone.strip().upper()
    offset = "+00:00" if marker in ("UTC", "Z") else marker
    if not _OFFSET.fullmatch(offset):
        raise TimeError("TIME_WITHOUT_ZONE")
    iso = f"{text[0:4]}-{text[4:6]}-{text[6:8]}T{text[8:10]}:{text[10:12]}{offset}"
    return parse_iso(iso)


def to_minute(value: datetime) -> datetime:
    return value.astimezone(UTC).replace(second=0, microsecond=0)


def iso_z(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def readable_utc(value: datetime) -> str:
    """AP style date and time with the UTC zone, for customer text."""
    moment = value.astimezone(UTC)
    if moment.hour == 0 and moment.minute == 0:
        clock = "midnight"
    elif moment.hour == 12 and moment.minute == 0:
        clock = "noon"
    else:
        hour = moment.hour % 12 or 12
        suffix = "a.m." if moment.hour < 12 else "p.m."
        clock = f"{hour}:{moment.minute:02d} {suffix}" if moment.minute else f"{hour} {suffix}"
    return f"{AP_MONTHS[moment.month - 1]} {moment.day}, {moment.year}, {clock} UTC"
