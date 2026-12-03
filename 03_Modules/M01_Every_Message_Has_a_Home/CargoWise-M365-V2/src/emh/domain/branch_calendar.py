"""The branch calendar (Design 2A.10, 2B.4; ENT28): business days and business hours in the branch zone.

Every deadline and every count of business days uses this one calendar. Houston (MODEL) is America/Chicago, Monday to
Friday, 08:00 to 17:00. Holidays are not part of the calendar contract yet: until Kinward Freight names them (ACCEPTANCE.md),
the set is empty, and a holiday counts as a business day.

Instants are timezone-aware. Arithmetic happens on local wall-clock times in the branch zone, so a deadline of one
business day across the end of daylight saving time (November 1, 2026) keeps its local hour.
"""

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain import window
from emh.domain.errors import DomainError

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MAX_STEPS = 3660  # ten years of calendar days: a bound on every walk, never reached by a real deadline


def _hhmm(text: str) -> dt.time:
    try:
        hours, minutes = text.split(":")
        return dt.time(int(hours), int(minutes))
    except ValueError as exc:
        raise DomainError("calendar.time", f"not a time of day: {text!r}") from exc


@dataclass(frozen=True, slots=True)
class BranchCalendar:
    zone_name: str
    business_days: frozenset[int]  # 0 is Monday, as in date.weekday()
    opens: dt.time
    closes: dt.time
    holidays: frozenset[dt.date] = frozenset()

    def __post_init__(self) -> None:
        window.zone(self.zone_name)  # canonical branch zones only (EM09 G-C07)
        if not self.business_days or not self.business_days <= set(range(7)):
            raise DomainError("calendar.days", "business days are weekdays 0 to 6, at least one")
        if self.opens >= self.closes:
            raise DomainError("calendar.hours", "the branch opens before it closes")

    @classmethod
    def from_contract(cls, calendar: Mapping[str, Any], holidays: Iterable[dt.date] = ()) -> "BranchCalendar":
        """From the `calendar` block of `template.v1` or `config.v1`."""
        unknown = [d for d in calendar["business_days"] if d not in WEEKDAYS]
        if unknown:
            raise DomainError("calendar.days", f"unknown weekday {unknown[0]!r}")
        days = frozenset(WEEKDAYS.index(d) for d in calendar["business_days"])
        return cls(calendar["time_zone"], days, _hhmm(calendar["opens"]), _hhmm(calendar["closes"]), frozenset(holidays))

    def is_business_day(self, day: dt.date) -> bool:
        return day.weekday() in self.business_days and day not in self.holidays

    def business_days_before(self, day: dt.date, n: int) -> dt.date:
        """The n-th business day before `day`, not counting `day` itself (ENT28: two business days before the end)."""
        if n < 1:
            raise DomainError("calendar.count", "count at least one business day")
        found = 0
        current = day
        for _ in range(MAX_STEPS):
            current -= dt.timedelta(days=1)
            if self.is_business_day(current):
                found += 1
                if found == n:
                    return current
        raise DomainError("calendar.walk", "no business day within ten years")

    def business_day_on_or_after(self, day: dt.date) -> dt.date:
        current = day
        for _ in range(MAX_STEPS):
            if self.is_business_day(current):
                return current
            current += dt.timedelta(days=1)
        raise DomainError("calendar.walk", "no business day within ten years")

    def next_business_day(self, day: dt.date) -> dt.date:
        return self.business_day_on_or_after(day + dt.timedelta(days=1))

    def _local(self, at: dt.datetime) -> dt.datetime:
        if at.tzinfo is None or at.utcoffset() is None:
            raise DomainError("calendar.naive", "instant must be timezone-aware")
        return at.astimezone(window.zone(self.zone_name))

    def _at(self, day: dt.date, time: dt.time) -> dt.datetime:
        return dt.datetime.combine(day, time, tzinfo=window.zone(self.zone_name))

    def business_start(self, at: dt.datetime) -> dt.datetime:
        """The instant itself during business hours, otherwise the next opening."""
        local = self._local(at)
        day = local.date()
        if self.is_business_day(day) and self.opens <= local.time() < self.closes:
            return local
        if self.is_business_day(day) and local.time() < self.opens:
            return self._at(day, self.opens)
        return self._at(self.next_business_day(day), self.opens)

    def add_business_days(self, at: dt.datetime, n: int) -> dt.datetime:
        """The same local time n business days after the business start of `at` (W1, W2, W4)."""
        if n < 1:
            raise DomainError("calendar.count", "count at least one business day")
        start = self.business_start(at)
        day = start.date()
        for _ in range(n):
            day = self.next_business_day(day)
        return self._at(day, start.time())

    def close_of_business_day(self, at: dt.datetime, offset: int) -> dt.datetime:
        """Closing time of the business day that `at` falls on (or the next one), plus `offset` business days.
        Reply targets: same business day is offset 0, next business day 1, two business days 2."""
        if offset < 0:
            raise DomainError("calendar.count", "an offset cannot be negative")
        day = self.business_start(at).date()
        for _ in range(offset):
            day = self.next_business_day(day)
        return self._at(day, self.closes)

    def business_seconds(self, start: dt.datetime, end: dt.datetime) -> int:
        """Seconds of business hours between two instants (zero if end is not after start)."""
        a, b = self._local(start), self._local(end)
        total = 0
        day = a.date()
        for _ in range(MAX_STEPS):
            if day > b.date():
                return total
            if self.is_business_day(day):
                lo = max(a, self._at(day, self.opens))
                hi = min(b, self._at(day, self.closes))
                total += max(0, int((hi - lo).total_seconds()))
            day += dt.timedelta(days=1)
        raise DomainError("calendar.walk", "span longer than ten years")

    def add_business_seconds(self, at: dt.datetime, seconds: int) -> dt.datetime:
        """The instant after `seconds` of business hours from `at` (review deadlines, twice a client deadline)."""
        if seconds < 0:
            raise DomainError("calendar.count", "seconds cannot be negative")
        current = self.business_start(at)
        left = seconds
        for _ in range(MAX_STEPS):
            close = self._at(current.date(), self.closes)
            room = int((close - current).total_seconds())
            if left <= room:
                return current + dt.timedelta(seconds=left)
            left -= room
            current = self._at(self.next_business_day(current.date()), self.opens)
        raise DomainError("calendar.walk", "span longer than ten years")
