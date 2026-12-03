"""The quote cycle's dates (Design 2B.5, ENT27, ENT28).

Every quote carries its validity date, and V2 takes the end from the quote. There is no default: a quote without
a readable date goes to the review list with `quote_validity_missing`. Reminders go to the owner, never to the
customer, on the desk's reminder days after sending, and only those that fall before the validity end. Expiry is the
validity date.

ENT28 (Logbuch v16, section 3): every quote also gets one reminder a number of business days before its validity
date (two in the MODEL template), counted in the branch calendar. If that day is one of the desk's reminder days, only
one reminder goes. If it does not lie after the sending day, it is dropped. Its key carries the validity date, so a
corrected validity date is a new fact with its own reminder, and a repeated run is the same key.
"""

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass

from emh.domain import keys
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import ReviewReason
from emh.domain.errors import DomainError

MAX_BEFORE_END = 10  # business days; template.v1 allows 1 to 10


def validity_review(valid_until: dt.date | None) -> ReviewReason | None:
    """The review reason for a quote without its date; None when the date is there."""
    return ReviewReason.QUOTE_VALIDITY_MISSING if valid_until is None else None


@dataclass(frozen=True, slots=True)
class Reminder:
    on: dt.date
    day: int | None  # the desk's reminder day after sending; None for the ENT28 reminder before the end

    def business_id(self, quote_no: str, valid_until: dt.date) -> str:
        if self.day is None:
            return keys.quote_reminder_end_id(quote_no, valid_until)
        return keys.quote_reminder_id(quote_no, self.day)


def reminder_dates(
    sent_on: dt.date,
    valid_until: dt.date,
    reminder_days: Sequence[int],
    *,
    calendar: BranchCalendar,
    before_end_business_days: int,
) -> list[Reminder]:
    """The reminders of one quote, in date order: the desk's days before the validity end, plus ENT28's reminder
    `before_end_business_days` business days before the validity date, unless it falls on a desk day or not after
    the sending day."""
    if valid_until < sent_on:
        raise DomainError("quote.validity", "a quote cannot expire before it was sent")
    if any(not 1 <= d <= 364 for d in reminder_days) or len(set(reminder_days)) != len(reminder_days):
        raise DomainError("quote.reminders", "reminder days are distinct, from 1 to 364")
    if not 1 <= before_end_business_days <= MAX_BEFORE_END:
        raise DomainError("quote.before_end", "the reminder before the end is 1 to 10 business days early")
    reminders = [Reminder(sent_on + dt.timedelta(days=d), d) for d in sorted(reminder_days)]
    reminders = [r for r in reminders if r.on < valid_until]
    before_end = calendar.business_days_before(valid_until, before_end_business_days)
    if before_end > sent_on and before_end not in {r.on for r in reminders}:
        reminders.append(Reminder(before_end, None))
    return sorted(reminders, key=lambda r: r.on)
