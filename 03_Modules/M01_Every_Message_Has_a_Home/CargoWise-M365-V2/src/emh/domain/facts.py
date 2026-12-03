"""The ordered fact function (Design 2A.10, EM07 G-B05).

Facts from one message are applied in rank order. A never-close fact outranks every closing fact in the same
message: an out-of-office reply that quotes our request and carries an attachment closes nothing.

| Rank | Facts | Effect |
|---|---|---|
| 1 | out-of-office, delivery report, read receipt, draft, quote-only reply, other job, automation signal | never closes |
| 2 | not yet | new deadline, same tier, at most three times; the fourth escalates |
| 3 | attachment of the requested type | answer_to_review, never done |
| 4 | read model clears exactly the requested type; a person confirms | done |
| 5 | our first sent reply | waiting_on_us -> answered |
| 6 | a person marks it answered | answered -> done |
| 6 | a person answered it by phone (ENT25) | waiting_on_us -> done, closure `person_answered_by_phone` |

Lifecycle facts (owner assigned, request seen, deadline passed, review) come from the system, not a message.
A wait opens only with its deadline (EM09 G-C09). When a client's reply target passes, the state stays
`waiting_on_us`: OD and the desk lead after twice the deadline follow from `due_at` (Design 2B.4, EM09 U1).
Every change is re-validated against `workitem.v1`, so an illegal state cannot be produced.
"""

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from emh.domain.enums import (
    HIGH_RISK_CLOSURES,
    HIGH_RISK_REVIEW,
    WAIT_TIERS,
    ClosureMethod,
    HighRiskReason,
    ReviewReason,
    State,
    Tier,
)
from emh.domain.errors import DomainError
from emh.domain.model import WorkItem
from emh.domain.states import TRANSITIONS

MAX_NOT_YET = 3


class FactKind(StrEnum):
    # rank 1: never close
    OUT_OF_OFFICE = "out_of_office"
    DELIVERY_REPORT = "delivery_report"
    READ_RECEIPT = "read_receipt"
    DRAFT = "draft"
    QUOTE_ONLY_REPLY = "quote_only_reply"
    OTHER_JOB_MAIL = "other_job_mail"
    AUTOMATION_SIGNAL = "automation_signal"
    # ranks 2 to 6
    NOT_YET = "not_yet"
    REQUESTED_ATTACHMENT = "requested_attachment"
    READMODEL_CLEARED = "readmodel_cleared"
    PERSON_CONFIRMED = "person_confirmed"
    FIRST_SENT_REPLY = "first_sent_reply"
    PERSON_MARKED_ANSWERED = "person_marked_answered"
    ANSWERED_BY_PHONE = "answered_by_phone"
    # lifecycle
    OWNER_ASSIGNED = "owner_assigned"
    INBOUND_REQUEST = "inbound_request"
    OUR_REQUEST_SEEN = "our_request_seen"
    DEADLINE_PASSED = "deadline_passed"
    PERSON_REJECTED = "person_rejected"
    SENT_TO_REVIEW = "sent_to_review"
    NOISE_SIGNAL = "noise_signal"
    REVIEW_DECIDED = "review_decided"
    REVIEW_CLOSED = "review_closed"


NEVER_CLOSE = frozenset(
    {
        FactKind.OUT_OF_OFFICE,
        FactKind.DELIVERY_REPORT,
        FactKind.READ_RECEIPT,
        FactKind.DRAFT,
        FactKind.QUOTE_ONLY_REPLY,
        FactKind.OTHER_JOB_MAIL,
        FactKind.AUTOMATION_SIGNAL,
    }
)
RANK: dict[FactKind, int] = dict.fromkeys(NEVER_CLOSE, 1) | {
    FactKind.NOT_YET: 2,
    FactKind.REQUESTED_ATTACHMENT: 3,
    FactKind.READMODEL_CLEARED: 4,
    FactKind.PERSON_CONFIRMED: 4,
    FactKind.FIRST_SENT_REPLY: 5,
    FactKind.PERSON_MARKED_ANSWERED: 6,
    FactKind.ANSWERED_BY_PHONE: 6,
}
MESSAGE_FACTS = frozenset(RANK)


@dataclass(frozen=True, slots=True)
class Fact:
    kind: FactKind
    document_type: str | None = None  # what arrived or what the read model cleared
    requested_type: str | None = None  # what we asked for, from the read model's request
    tier: Tier | None = None  # our_request_seen
    due_at: dt.datetime | None = None  # a new deadline
    review_reason: ReviewReason | None = None
    risk_reasons: tuple[HighRiskReason, ...] = ()  # set by the high-risk scan together with its review
    closure: ClosureMethod | None = None


@dataclass(frozen=True, slots=True)
class Outcome:
    fact: FactKind
    applied: bool
    reason: str  # "transition", "never_close", "outranked", "no_effect_in_state", "other_document"


def _iso(at: dt.datetime) -> str:
    if at.tzinfo is None:
        raise DomainError("facts.naive", "fact time must be timezone-aware")
    return at.isoformat()


def _move(item: WorkItem, to: State, fact: FactKind | str, at: dt.datetime, **changes: Any) -> WorkItem:
    if (item.state, to) not in TRANSITIONS:
        raise DomainError("facts.transition", f"{item.state.value} -> {to.value} is not allowed")
    history = [h.to_obj() for h in item.history or []]
    name = fact.value if isinstance(fact, FactKind) else fact
    history.append({"at": _iso(at), "from": item.state.value, "to": to.value, "fact": name})
    update: dict[str, Any] = {"state": to.value, "history": history}
    for name, value in changes.items():
        update[name] = value.value if isinstance(value, StrEnum) else value
    return item.evolve(update)


def _documents_match(fact: Fact) -> bool:
    return fact.document_type is not None and fact.document_type == fact.requested_type


def apply(item: WorkItem, fact: Fact, at: dt.datetime) -> tuple[WorkItem, Outcome]:
    """Apply one fact. Returns the (possibly unchanged) item and what happened."""
    s, k = item.state, fact.kind
    done = Outcome(k, True, "transition")
    if k in NEVER_CLOSE:
        return item, Outcome(k, False, "never_close")

    if k is FactKind.OWNER_ASSIGNED and s is State.NEW:
        return _move(item, State.ASSIGNED, k, at), done
    if k is FactKind.INBOUND_REQUEST and s is State.ASSIGNED:
        return _move(item, State.WAITING_ON_US, k, at, tier=Tier.TW, due_at=_required_due(fact)), done
    if k is FactKind.OUR_REQUEST_SEEN and s is State.ASSIGNED:
        if fact.tier not in WAIT_TIERS:
            raise DomainError("facts.tier", "a wait needs W1, W2 or W4")
        return _move(item, State.WAITING_ON_THEM, k, at, tier=fact.tier, due_at=_required_due(fact)), done
    if k is FactKind.SENT_TO_REVIEW and s is State.ASSIGNED:
        if fact.review_reason is None or fact.due_at is None:
            raise DomainError("facts.review", "review needs a reason and a deadline")
        review = {"reason": fact.review_reason.value, "due_at": _iso(fact.due_at)}
        changes: dict[str, Any] = {"tier": None, "review": review, "due_at": None}
        if fact.risk_reasons:
            reasons = sorted({r.value for r in fact.risk_reasons})
            changes["risk"] = {"high_risk": True, "reasons": reasons, "trust": item.risk.trust.value}
        elif fact.review_reason in HIGH_RISK_REVIEW and not item.risk.high_risk:
            raise DomainError("facts.high_risk_reasons", "a high-risk review needs the scan's reasons")
        return _move(item, State.REVIEW, k, at, **changes), done
    if k is FactKind.NOISE_SIGNAL and s is State.ASSIGNED:
        return _move(item, State.NOISE, k, at, tier=None, due_at=None), done
    if k is FactKind.REVIEW_DECIDED and s is State.REVIEW:
        if item.risk.high_risk:
            raise DomainError("facts.high_risk", "a high-risk item leaves review only by a verified closure")
        return _move(item, State.ASSIGNED, k, at, review=None), done
    if k is FactKind.REVIEW_CLOSED and s is State.REVIEW:
        if fact.closure is None:
            raise DomainError("facts.closure", "closing a review needs a method")
        if item.risk.high_risk and fact.closure not in HIGH_RISK_CLOSURES:
            raise DomainError("facts.high_risk", "high risk closes only after a callback or the desk lead's check")
        return _move(item, State.DONE, k, at, closure={"method": fact.closure.value, "at": _iso(at)}), done

    if k is FactKind.NOT_YET and s is State.WAITING_ON_THEM:
        if fact.due_at is None:
            raise DomainError("facts.not_yet", "a reset needs the new deadline")
        if item.not_yet_resets < MAX_NOT_YET:
            return _move(item, State.WAITING_ON_THEM, k, at, not_yet_resets=item.not_yet_resets + 1, due_at=_due(fact)), Outcome(
                k, True, "not_yet_reset"
            )
        return _move(item, State.ESCALATED, "fourth_not_yet", at), Outcome(k, True, "fourth_not_yet")
    if k is FactKind.DEADLINE_PASSED and s is State.WAITING_ON_THEM:
        return _move(item, State.ESCALATED, k, at), done
    if k is FactKind.DEADLINE_PASSED and s is State.WAITING_ON_US:
        return item, Outcome(k, False, "overdue_is_a_projection")
    if k is FactKind.REQUESTED_ATTACHMENT and s in (State.WAITING_ON_THEM, State.ESCALATED):
        if not _documents_match(fact):
            return item, Outcome(k, False, "other_document")
        return _move(item, State.ANSWER_TO_REVIEW, k, at), done
    if k is FactKind.READMODEL_CLEARED and s in (State.WAITING_ON_THEM, State.ESCALATED, State.ANSWER_TO_REVIEW):
        if not _documents_match(fact):
            return item, Outcome(k, False, "other_document")
        return _close(item, k, at, ClosureMethod.READMODEL_CLEARED), done
    if k is FactKind.PERSON_CONFIRMED and s in (State.WAITING_ON_THEM, State.ESCALATED, State.ANSWER_TO_REVIEW):
        return _close(item, k, at, ClosureMethod.PERSON_CONFIRMED), done
    if k is FactKind.PERSON_REJECTED and s is State.ANSWER_TO_REVIEW:
        return _move(item, State.WAITING_ON_THEM, k, at), done
    if k is FactKind.FIRST_SENT_REPLY and s is State.WAITING_ON_US:
        return _move(item, State.ANSWERED, k, at, tier=None, due_at=None), done
    if k is FactKind.PERSON_MARKED_ANSWERED and s is State.ANSWERED:
        return _close(item, k, at, ClosureMethod.PERSON_MARKED_ANSWERED), done
    if k is FactKind.ANSWERED_BY_PHONE and s is State.WAITING_ON_US:
        return _close(item, k, at, ClosureMethod.PERSON_ANSWERED_BY_PHONE), done
    return item, Outcome(k, False, "no_effect_in_state")


def _due(fact: Fact) -> str | None:
    return None if fact.due_at is None else _iso(fact.due_at)


def _required_due(fact: Fact) -> str:
    if fact.due_at is None:
        raise DomainError("facts.due", "a wait opens only with its deadline")
    return _iso(fact.due_at)


def _close(item: WorkItem, k: FactKind, at: dt.datetime, method: ClosureMethod) -> WorkItem:
    return _move(item, State.DONE, k, at, tier=None, due_at=None, closure={"method": method.value, "at": _iso(at)})


def apply_message(item: WorkItem, facts: Iterable[Fact], at: dt.datetime) -> tuple[WorkItem, list[Outcome]]:
    """Apply all facts of one message in rank order; a never-close fact voids the closing facts beside it."""
    batch = list(facts)
    for f in batch:
        if f.kind not in MESSAGE_FACTS:
            raise DomainError("facts.not_a_message_fact", f"{f.kind.value} does not come from a message")
    if any(f.kind in NEVER_CLOSE for f in batch):
        return item, [Outcome(f.kind, False, "never_close" if f.kind in NEVER_CLOSE else "outranked") for f in batch]
    outcomes: list[Outcome] = []
    for f in sorted(batch, key=lambda f: RANK[f.kind]):
        item, outcome = apply(item, f, at)
        outcomes.append(outcome)
    return item, outcomes
