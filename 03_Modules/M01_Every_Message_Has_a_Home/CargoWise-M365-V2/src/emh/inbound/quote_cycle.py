"""IN6 quote cycle (Design 2B.5, Blueprint v4 section 6, ENT27, ENT28).

- The validity comes from the quote (CargoWise, W22). Without a readable date the quote goes to the review list
  with `quote_validity_missing`; V2 never assumes a date.
- Reminders go to the owner, never to the customer: on the desk's reminder days before the validity end, and ENT28's
  reminder a number of business days before the validity date (MODEL template: 2), once only. Each reminder is a
  `quote.remind` proposal with its own key, so a repeated run proposes nothing twice.
- Accepted only when a person marks it or CargoWise's quote status shows it; a mail that says «approved» decides
  nothing. Rejected with a reason. At the end of the validity date without a decision the quote is expired, which is
  not rejected. The move to `24 Expired` is a filing effect (C4).
"""

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from emh.domain import quotes
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import DecidedBy, Effect, QuoteReason, QuoteStage, ReviewReason
from emh.domain.errors import DomainError
from emh.inbound.proposals import shadow_row


@dataclass(frozen=True, slots=True)
class QuotePlan:
    quote_no: str
    review: ReviewReason | None
    reminders: tuple[quotes.Reminder, ...] = ()
    rows: tuple[dict[str, Any], ...] = field(default_factory=tuple)


def plan(
    quote_no: str,
    *,
    sent_on: dt.date,
    valid_until: dt.date | None,
    template: Mapping[str, Any],
    calendar: BranchCalendar,
    owner_ref: str,
    at: dt.datetime,
) -> QuotePlan:
    q = template["quotes"]
    if q["reminders_to"] != "owner":
        raise DomainError("quote.reminders_to", "reminders go to the owner, never to the customer")
    review = quotes.validity_review(valid_until)
    if valid_until is None:
        return QuotePlan(quote_no, review)
    reminders = quotes.reminder_dates(
        sent_on,
        valid_until,
        q["reminders_days"],
        calendar=calendar,
        before_end_business_days=q["reminder_before_end_business_days"],
    )
    version = f"{template['template']}@{template['version']}"
    rows = tuple(
        shadow_row(
            Effect.QUOTE_REMIND,
            r.business_id(quote_no, valid_until),
            f"owner:{owner_ref}",
            rule_id="quote-cycle",
            rule_version=version,
            at=at,
        )
        for r in reminders
    )
    return QuotePlan(quote_no, None, tuple(reminders), rows)


def due(p: QuotePlan, today: dt.date) -> tuple[dict[str, Any], ...]:
    """The proposals whose day has come (a late run catches up; keys keep it to one each)."""
    return tuple(row for r, row in zip(p.reminders, p.rows, strict=True) if r.on <= today)


def expire(quote: Mapping[str, Any], today: dt.date) -> dict[str, Any]:
    """An open quote past its validity date is expired, by expiry; anything else is unchanged."""
    if quote["stage"] == QuoteStage.OPEN.value and today > dt.date.fromisoformat(quote["valid_until"]):
        return {**quote, "stage": QuoteStage.EXPIRED.value, "reason": None, "decided_by": DecidedBy.EXPIRY.value}
    return dict(quote)


def decide(quote: Mapping[str, Any], stage: QuoteStage, by: DecidedBy, reason: QuoteReason | None = None) -> dict[str, Any]:
    """Accept or reject, only by a person or by CargoWise's quote status (W22); a mail decides nothing."""
    if quote["stage"] != QuoteStage.OPEN.value:
        raise DomainError("quote.decided", "only an open quote can be decided")
    if by not in (DecidedBy.PERSON, DecidedBy.CARGOWISE_QUOTE_STATUS):
        raise DomainError("quote.decider", "a person or CargoWise decides a quote")
    if stage is QuoteStage.ACCEPTED and reason is None:
        return {**quote, "stage": stage.value, "reason": None, "decided_by": by.value}
    if stage is QuoteStage.REJECTED and reason is not None:
        return {**quote, "stage": stage.value, "reason": reason.value, "decided_by": by.value}
    raise DomainError("quote.decision", "accept without a reason, reject with one")
