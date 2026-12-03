"""Time parsing and AP-style display.

Records keep absolute UTC timestamps. Display follows AP style, as in the
Kinward Freight series: "Feb. 1, 2027" and "8:20 a.m." or "9 a.m.", never ":00".
"""

from __future__ import annotations

from datetime import date, datetime, timezone

_MONTHS = {1: "Jan.", 2: "Feb.", 3: "March", 4: "April", 5: "May", 6: "June",
           7: "July", 8: "Aug.", 9: "Sept.", 10: "Oct.", 11: "Nov.", 12: "Dec."}


def parse_utc(text: str) -> datetime:
    """Parse an ISO 8601 UTC timestamp that ends in Z."""
    if not text.endswith("Z"):
        raise ValueError(f"timestamp must be UTC and end in Z: {text!r}")
    return datetime.fromisoformat(text[:-1]).replace(tzinfo=timezone.utc)


def to_utc_text(moment: datetime) -> str:
    """Format an aware datetime as an ISO 8601 UTC timestamp ending in Z."""
    if moment.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ap_date(day: date) -> str:
    """AP date: abbreviated month where AP abbreviates, no ordinal."""
    return f"{_MONTHS[day.month]} {day.day}, {day.year}"


def ap_time(moment: datetime) -> str:
    """AP time of day for a local (naive or aware) datetime: 9 a.m., 8:20 a.m."""
    hour = moment.hour % 12 or 12
    suffix = "a.m." if moment.hour < 12 else "p.m."
    if moment.minute == 0:
        return f"{hour} {suffix}"
    return f"{hour}:{moment.minute:02d} {suffix}"


def ap_moment(moment: datetime, zone: str) -> str:
    """AP date and time with a zone label, for a local datetime."""
    return f"{ap_date(moment.date())}, {ap_time(moment)} {zone}"
