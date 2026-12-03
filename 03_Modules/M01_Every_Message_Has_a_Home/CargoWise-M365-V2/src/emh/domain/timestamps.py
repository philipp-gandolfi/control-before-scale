"""RFC 3339 dates and times, the one profile both contract layers check (finding C-04, Logbuch v20).

JSON Schema's `date-time` and `date` formats mean RFC 3339, section 5.6. Python's `fromisoformat` accepts more (ISO 8601
basic forms such as `20261130T090000+0000`, week dates, a space for `T`, a time without seconds), and pydantic accepts a
different superset, so the two layers of ADR-015 disagreed. Both layers now call these two functions.

The profile: `YYYY-MM-DD`, then `T` or `t`, then `hh:mm:ss` with an optional fraction of one to six digits, then `Z`, `z`
or an offset with a colon. ASCII digits only. No leap second, because a Python datetime cannot hold one; no fraction
beyond microseconds, the precision of every timestamp V2 writes. A refused value raises `time.format`; a value that is
not text raises `time.type`.

`-00:00` means «the offset to local time is unknown» (RFC 3339, section 4.3). Gandolfi Insight's decision U16 (Logbuch v24): such
a time is read in the zone of its environment, the branch zone of the record it belongs to (`local_zone`), as the wall
time it shows there. In a daylight-saving overlap it is the earlier instant, in a gap the offset before the gap, as
Python's `zoneinfo` resolves `fold=0`. Without an environment, `-00:00` raises `time.unknown_offset`: it is never
guessed as UTC.
"""

import datetime as dt
import re

from emh.domain.errors import DomainError

_DATE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
_DATE_TIME = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,6}))?"
    r"(?:([Zz])|([+-])([0-9]{2}):([0-9]{2}))"
)


def _text(value: object, what: str) -> str:
    if not isinstance(value, str):
        raise DomainError("time.type", f"{what} must be text")
    return value


def parse_date(value: object) -> dt.date:
    """An RFC 3339 full-date."""
    m = _DATE.fullmatch(_text(value, "a date"))
    if m is None:
        raise DomainError("time.format", "not an RFC 3339 full-date (YYYY-MM-DD)")
    try:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError as exc:
        raise DomainError("time.format", "no such day") from exc


def parse_date_time(value: object, *, local_zone: dt.tzinfo | None = None) -> dt.datetime:
    """An RFC 3339 date-time, always with its offset; `-00:00` in `local_zone`, the zone of its environment (U16)."""
    m = _DATE_TIME.fullmatch(_text(value, "a date-time"))
    if m is None:
        raise DomainError("time.format", "not an RFC 3339 date-time with seconds and an offset")
    fraction = m[7] or ""
    unknown = (m[9], m[10], m[11]) == ("-", "00", "00")
    if unknown and local_zone is None:
        raise DomainError("time.unknown_offset", "-00:00 needs the zone of its environment (U16)")
    try:
        if m[8]:
            zone: dt.tzinfo = dt.UTC
        elif unknown:
            zone = local_zone  # type: ignore[assignment]  # not None: checked above
        else:
            hours, minutes = int(m[10]), int(m[11])
            if minutes > 59:
                raise ValueError("offset minutes")
            offset = dt.timedelta(hours=hours, minutes=minutes)
            zone = dt.timezone(-offset if m[9] == "-" else offset)
        return dt.datetime(
            int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]), int(m[6]), int(fraction.ljust(6, "0")), tzinfo=zone
        )
    except ValueError as exc:  # a day, an hour or an offset that does not exist
        raise DomainError("time.format", "no such date, time or offset") from exc
