"""The ordered fact function (Design 2A.10): never-close facts, «not yet», closing only by the right fact."""

import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest

from emh import contracts
from emh.domain import facts
from emh.domain.enums import ClosureMethod, HighRiskReason, ReviewReason, State, Tier
from emh.domain.errors import DomainError
from emh.domain.facts import Fact, FactKind
from emh.domain.model import WorkItem

T0 = dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)
K = FactKind


def t(minutes: int) -> dt.datetime:
    return T0 + dt.timedelta(minutes=minutes)


def step(item: WorkItem, kind: FactKind, minutes: int, **kw: Any) -> WorkItem:
    new, outcome = facts.apply(item, Fact(kind, **kw), t(minutes))
    assert outcome.applied, outcome
    assert contracts.check("workitem.v1", new.to_obj()) == []  # the JSON Schema path agrees
    return new


def waiting(make_item: Callable[..., WorkItem]) -> WorkItem:
    item = step(make_item(), K.OWNER_ASSIGNED, 1)
    return step(item, K.OUR_REQUEST_SEEN, 2, tier=Tier.W2, due_at=t(60 * 24 * 2))


def test_we_wait_closes_only_on_the_requested_document(make_item: Callable[..., WorkItem]) -> None:
    item = waiting(make_item)
    assert (item.state, item.tier) == (State.WAITING_ON_THEM, Tier.W2)
    same, out = facts.apply(
        item, Fact(K.READMODEL_CLEARED, document_type="ARRIVAL_NOTICE", requested_type="BILL_OF_LADING"), t(3)
    )
    assert (same.state, out.reason) == (State.WAITING_ON_THEM, "other_document")
    done = step(item, K.READMODEL_CLEARED, 4, document_type="BILL_OF_LADING", requested_type="BILL_OF_LADING")
    assert done.state is State.DONE
    assert done.closure is not None and done.closure.method is ClosureMethod.READMODEL_CLEARED
    assert done.tier is None


def test_attachment_goes_to_a_person_never_to_done(make_item: Callable[..., WorkItem]) -> None:
    item = waiting(make_item)
    item = step(item, K.REQUESTED_ATTACHMENT, 3, document_type="COMMERCIAL_INVOICE", requested_type="COMMERCIAL_INVOICE")
    assert item.state is State.ANSWER_TO_REVIEW
    item = step(item, K.PERSON_REJECTED, 4)
    assert (item.state, item.tier) == (State.WAITING_ON_THEM, Tier.W2)
    item = step(item, K.REQUESTED_ATTACHMENT, 5, document_type="COMMERCIAL_INVOICE", requested_type="COMMERCIAL_INVOICE")
    item = step(item, K.PERSON_CONFIRMED, 6)
    assert item.closure is not None and item.closure.method is ClosureMethod.PERSON_CONFIRMED


def test_not_yet_three_times_then_escalation(make_item: Callable[..., WorkItem]) -> None:
    item = waiting(make_item)
    for n in range(1, 4):
        item = step(item, K.NOT_YET, 10 + n, due_at=t(60 * 24 * (2 + n)))
        assert (item.state, item.not_yet_resets) == (State.WAITING_ON_THEM, n)
    item, outcome = facts.apply(item, Fact(K.NOT_YET, due_at=t(9999)), t(20))
    assert (item.state, outcome.reason, item.not_yet_resets) == (State.ESCALATED, "fourth_not_yet", 3)
    assert item.history is not None and item.history[-1].fact == "fourth_not_yet"
    # the same closing facts apply from escalated
    item = step(item, K.READMODEL_CLEARED, 21, document_type="POD", requested_type="POD")
    assert item.state is State.DONE
    with pytest.raises(DomainError) as exc:
        facts.apply(waiting(make_item), Fact(K.NOT_YET), t(30))
    assert exc.value.code == "facts.not_yet"


def test_deadline_escalates(make_item: Callable[..., WorkItem]) -> None:
    item = step(waiting(make_item), K.DEADLINE_PASSED, 3)
    assert (item.state, item.tier) == (State.ESCALATED, Tier.W2)


def test_never_close_facts_void_the_message(make_item: Callable[..., WorkItem]) -> None:
    item = waiting(make_item)
    batch = [
        Fact(K.OUT_OF_OFFICE),
        Fact(K.REQUESTED_ATTACHMENT, document_type="POD", requested_type="POD"),
        Fact(K.READMODEL_CLEARED, document_type="POD", requested_type="POD"),
    ]
    same, outcomes = facts.apply_message(item, batch, t(5))
    assert same == item
    assert [o.reason for o in outcomes] == ["never_close", "outranked", "outranked"]
    for kind in facts.NEVER_CLOSE:
        unchanged, outcome = facts.apply(item, Fact(kind), t(6))
        assert unchanged == item and outcome.reason == "never_close"


def test_message_facts_apply_in_rank_order(make_item: Callable[..., WorkItem]) -> None:
    item = waiting(make_item)
    batch = [Fact(K.REQUESTED_ATTACHMENT, document_type="POD", requested_type="POD"), Fact(K.NOT_YET, due_at=t(5000))]
    item, outcomes = facts.apply_message(item, batch, t(7))
    assert [o.fact for o in outcomes] == [K.NOT_YET, K.REQUESTED_ATTACHMENT]
    assert (item.state, item.not_yet_resets) == (State.ANSWER_TO_REVIEW, 1)
    with pytest.raises(DomainError) as exc:
        facts.apply_message(item, [Fact(K.OWNER_ASSIGNED)], t(8))
    assert exc.value.code == "facts.not_a_message_fact"


def test_they_wait_for_us(make_item: Callable[..., WorkItem]) -> None:
    item = step(make_item(), K.OWNER_ASSIGNED, 1)
    item = step(item, K.INBOUND_REQUEST, 2, due_at=t(120))
    assert (item.state, item.tier) == (State.WAITING_ON_US, Tier.TW)
    item = step(item, K.FIRST_SENT_REPLY, 30)
    assert (item.state, item.tier) == (State.ANSWERED, None)  # TW goes, the item stays open
    unchanged, out = facts.apply(item, Fact(K.FIRST_SENT_REPLY), t(31))
    assert out.reason == "no_effect_in_state" and unchanged == item
    item = step(item, K.PERSON_MARKED_ANSWERED, 40)
    assert item.closure is not None and item.closure.method is ClosureMethod.PERSON_MARKED_ANSWERED


def test_high_risk_closes_only_after_verification(make_item: Callable[..., WorkItem]) -> None:
    item = step(make_item(**{"class": "bank_detail_change"}), K.OWNER_ASSIGNED, 0)
    with pytest.raises(DomainError) as e0:
        facts.apply(item, Fact(K.SENT_TO_REVIEW, review_reason=ReviewReason.HIGH_RISK_BANK_CHANGE, due_at=t(60)), t(1))
    assert e0.value.code == "facts.high_risk_reasons"
    item = step(
        item,
        K.SENT_TO_REVIEW,
        1,
        review_reason=ReviewReason.HIGH_RISK_BANK_CHANGE,
        due_at=t(60),
        risk_reasons=(HighRiskReason.BANK_CHANGE,),
    )
    assert item.state is State.REVIEW and item.risk.high_risk
    with pytest.raises(DomainError) as e1:
        facts.apply(item, Fact(K.REVIEW_DECIDED), t(2))
    assert e1.value.code == "facts.high_risk"
    with pytest.raises(DomainError) as e2:
        facts.apply(item, Fact(K.REVIEW_CLOSED, closure=ClosureMethod.PERSON_CONFIRMED), t(3))
    assert e2.value.code == "facts.high_risk"
    done = step(item, K.REVIEW_CLOSED, 4, closure=ClosureMethod.CALLBACK_VERIFIED_NUMBER)
    assert done.closure is not None and done.closure.method is ClosureMethod.CALLBACK_VERIFIED_NUMBER


def test_review_and_noise(make_item: Callable[..., WorkItem]) -> None:
    item = step(make_item(), K.OWNER_ASSIGNED, 1)
    reviewed = step(item, K.SENT_TO_REVIEW, 2, review_reason=ReviewReason.NO_MATCH, due_at=t(60))
    back = step(reviewed, K.REVIEW_DECIDED, 3)
    assert (back.state, back.review) == (State.ASSIGNED, None)
    noise_item = step(make_item(**{"class": "noise_auto_reply"}), K.OWNER_ASSIGNED, 1)
    assert step(noise_item, K.NOISE_SIGNAL, 2).state is State.NOISE
    with pytest.raises(ValueError, match="noise"):
        facts.apply(item, Fact(K.NOISE_SIGNAL), t(4))  # a status inquiry cannot become noise
    with pytest.raises(DomainError) as exc:
        facts.apply(item, Fact(K.SENT_TO_REVIEW), t(5))
    assert exc.value.code == "facts.review"
    with pytest.raises(DomainError):
        facts.apply(item, Fact(K.OUR_REQUEST_SEEN, tier=Tier.TW), t(6))
    with pytest.raises(DomainError):
        facts.apply(reviewed, Fact(K.REVIEW_CLOSED), t(7))


def test_naive_time_is_refused(make_item: Callable[..., WorkItem]) -> None:
    with pytest.raises(DomainError) as exc:
        facts.apply(make_item(), Fact(K.OWNER_ASSIGNED), dt.datetime(2026, 11, 30, 15, 0))  # noqa: DTZ001
    assert exc.value.code == "facts.naive"
