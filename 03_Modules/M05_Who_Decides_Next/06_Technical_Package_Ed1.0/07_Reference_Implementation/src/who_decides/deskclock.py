"""Desk calendars and the business clock.

A handover window, an exception due time and an overdue check all run on the
receiving desk's own calendar. Records keep UTC; the clock converts with a
fixed offset that is valid only inside the MODEL window. Outside the window
the clock refuses to answer, because a production clock must read the IANA
time zone database and the branch's holidays instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from . import canon

_DAYS = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}


class CalendarError(ValueError):
    """Raised when the clock is asked about a time it cannot answer safely."""


def _hhmm(text: str) -> time:
    hours, minutes = text.split(":")
    return time(int(hours), int(minutes))


@dataclass(frozen=True)
class DeskCalendar:
    """One desk's calendar: offset, opening hours, business days and holidays."""

    code: str
    zone: str
    zone_label: str
    offset: timedelta
    opens: time
    closes: time
    business_days: frozenset
    holidays: frozenset
    valid_from: date
    valid_through: date

    @classmethod
    def from_canon(cls, code: str, extra_holidays: tuple = ()) -> "DeskCalendar":
        """Build the calendar of a desk from canon/calendars.json."""
        data = canon.load("calendars")
        branch = data["branches"][code]
        holidays = {date.fromisoformat(d) for d in branch["holidays"]}
        holidays.update(date.fromisoformat(d) for d in extra_holidays)
        return cls(
            code=code,
            zone=branch["time_zone"],
            zone_label=branch["zone_label"],
            offset=timedelta(minutes=branch["utc_offset_minutes"]),
            opens=_hhmm(branch["opens"]),
            closes=_hhmm(branch["closes"]),
            business_days=frozenset(_DAYS[d] for d in branch["business_days"]),
            holidays=frozenset(holidays),
            valid_from=date.fromisoformat(data["window"]["from"]),
            valid_through=date.fromisoformat(data["window"]["through"]),
        )

    def local(self, moment: datetime) -> datetime:
        """Convert an aware UTC moment to naive local time, inside the window."""
        if moment.tzinfo is None:
            raise CalendarError("the clock needs timezone-aware moments")
        local = (moment.astimezone(timezone.utc) + self.offset).replace(tzinfo=None)
        if not self.valid_from <= local.date() <= self.valid_through:
            raise CalendarError(
                f"{self.code}: {local.date()} is outside the MODEL calendar window"
            )
        return local

    def utc(self, local: datetime) -> datetime:
        """Convert naive local time back to an aware UTC moment."""
        return (local - self.offset).replace(tzinfo=timezone.utc)

    def is_business_day(self, day: date) -> bool:
        """True on a business day that is not a named holiday."""
        return day.weekday() in self.business_days and day not in self.holidays

    def is_open(self, moment: datetime) -> bool:
        """True while the desk is open."""
        local = self.local(moment)
        if not self.is_business_day(local.date()):
            return False
        return self.opens <= local.time() < self.closes

    def next_open(self, moment: datetime) -> datetime:
        """The moment itself if the desk is open, otherwise its next opening."""
        local = self.local(moment)
        for offset_days in range(15):
            day = local.date() + timedelta(days=offset_days)
            if not self.is_business_day(day):
                continue
            opening = datetime.combine(day, self.opens)
            closing = datetime.combine(day, self.closes)
            if offset_days == 0 and opening <= local < closing:
                return moment.astimezone(timezone.utc)
            if offset_days > 0 or local < opening:
                return self.utc(opening)
        raise CalendarError(f"{self.code}: no opening within 14 days of {local}")

    def add_business_minutes(self, start: datetime, minutes: int) -> datetime:
        """Add desk-open minutes to a moment, skipping nights, weekends and holidays."""
        if minutes < 0:
            raise CalendarError("business minutes cannot be negative")
        remaining = minutes
        current = self.next_open(start)
        while True:
            local = self.local(current)
            closing = datetime.combine(local.date(), self.closes)
            available = int((closing - local).total_seconds() // 60)
            if remaining <= available:
                return current + timedelta(minutes=remaining)
            remaining -= available
            current = self.next_open(self.utc(closing))

    def window_end(self, sent_at: datetime, minutes: int) -> datetime:
        """End of an acceptance window: minutes after the later of send and opening."""
        return self.add_business_minutes(self.next_open(sent_at), minutes)
