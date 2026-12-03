"""An order binds to the exact quote edition the customer accepted (A0-1.4, R08)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from eoh.model import OrderStatus, WorkKind
from eoh.scenario import DEPUTY, OWNER, edi_receipt, po_facts, t


def _order_with(home, facts):
    outcome = home.receive(edi_receipt("2026-12-03T14:03:00Z", facts=facts))
    home.confirm_readback(outcome.order_ref, t("2026-12-03T14:08:00Z"))
    return outcome


def test_a_superseded_edition_puts_the_order_in_clarification(home):
    outcome = _order_with(home, po_facts(edition=1))
    assert outcome.disposition == "clarification"
    order = home.store.get(outcome.order_ref)
    assert order.status is OrderStatus.IN_CLARIFICATION and order.clarification == "quote.not_accepted_edition"
    assert home.render("A-SHIP", outcome.order_ref) == "In clarification. Kinward Freight needs the quote edition you accepted."
    item = home.item(outcome.work_item)
    assert item.kind is WorkKind.INTAKE and item.owner == "HOU-INT-01 (MODEL)"
    with pytest.raises(ValueError):
        home.accept(outcome.order_ref, t("2026-12-03T15:10:00Z"), OWNER, OWNER, DEPUTY)


def test_a_corrected_order_resolves_the_clarification_through_one_recorded_change(home):
    outcome = _order_with(home, po_facts(edition=1))
    fix = home.receive(edi_receipt("2026-12-03T16:00:00Z", "ISA-000000102", po_facts(edition=2)))
    assert fix.disposition == "amendment_proposed"
    home.decide_amendment(outcome.order_ref, fix.amendment_id, True, t("2026-12-03T16:20:00Z"), "HOU-INT-01 (MODEL)")
    order = home.store.get(outcome.order_ref)
    assert order.status is OrderStatus.RECEIVED and order.clarification is None
    assert home.open_items(WorkKind.INTAKE) == []
    kinds = [n.kinds for n in home.notices_for("A-SHIP")]
    assert ("in_clarification",) in kinds and ("clarification_resolved", "change_decided") in kinds
    home.accept(outcome.order_ref, t("2026-12-03T16:30:00Z"), OWNER, OWNER, DEPUTY)
    assert home.store.get(outcome.order_ref).quote == ("Q-MODEL-1044", 2)


def test_unknown_and_other_organization_quotes_read_the_same_to_the_customer(home):
    unknown = _order_with(home, replace(po_facts(), quote_id="Q-MODEL-9999"))
    other = home.receive(
        edi_receipt("2026-12-03T14:05:00Z", "ISA-000000150", replace(po_facts(), quote_id="Q-MODEL-2001", quote_edition=1))
    )
    assert home.store.get(unknown.order_ref).clarification == "quote.unknown"
    # same organization and order ID: the second message is a change on the first order, never a leak
    assert other.order_ref == unknown.order_ref
    from eoh.quotes import NEEDS

    assert NEEDS["quote.unknown"] == NEEDS["quote.other_org"]


@pytest.mark.parametrize(
    "facts, reason",
    [
        (replace(po_facts(), quote_id=None, quote_edition=None), "quote.missing"),
        (replace(po_facts(), quote_id="Q-MODEL-0990", quote_edition=1), "quote.expired"),
        (replace(po_facts(), quote_id="Q-MODEL-2001", quote_edition=1), "quote.other_org"),
    ],
)
def test_each_quote_problem_has_its_own_reason(home, facts, reason):
    outcome = _order_with(home, facts)
    assert home.store.get(outcome.order_ref).clarification == reason


def test_the_customer_retrieves_the_exact_accepted_edition_after_acceptance(home):
    outcome = _order_with(home, po_facts())
    home.accept(outcome.order_ref, t("2026-12-03T15:10:00Z"), OWNER, OWNER, DEPUTY)
    docs = home.view("A-SHIP", outcome.order_ref).documents
    assert [(d.kind.value, d.doc_id, d.version) for d in docs] == [("quote", "Q-MODEL-1044-E2", 2)]
