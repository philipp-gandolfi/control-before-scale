"""Edges of the rules that the model order does not reach."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest
from conftest import accepted, booked, received, visible

from eoh import contracts
from eoh.keys import normalize_facts, normalize_locode, normalize_order_id, order_key
from eoh.model import BookingStatus, Milestone, OrderLine, OrderStatus, QuoteEdition, WorkKind
from eoh.quotes import QuoteBook
from eoh.scenario import CARRIER, FEED, OWNER, DEPUTY, edi_receipt, evidence, po_facts, t
from eoh.service import OrderStore, WriteUncertain, request_id
from eoh.text import ap_clock, ap_date
from eoh.view import customer_view


# ---------------------------------------------------------------- writes and the store


def test_a_write_that_did_not_commit_is_written_once_after_readback(home):
    home.store.fail_before_commit = 1
    outcome = home.receive(edi_receipt("2026-12-03T14:03:00Z"))
    assert outcome.disposition == "new_order"
    assert home.write_recoveries == 1 and home.store.writes == 1 and len(home.store.all()) == 1


def test_the_store_is_idempotent_per_request_and_refuses_a_second_record_for_one_key(home):
    ref = received(home)
    order = home.store.get(ref)
    home.store.insert(order, request_id(("edi", "ISA-000000101"), order.key))
    assert home.store.writes == 1
    with pytest.raises(ValueError):
        home.store.insert(replace(order, order_ref="EO-MODEL-9999"), ("edi", "OTHER"))


def test_a_timeout_after_commit_leaves_the_record_findable_by_its_business_key(home):
    ref = received(home)
    store = OrderStore()
    store.fail_after_commit = 1
    order = home.store.get(ref)
    with pytest.raises(WriteUncertain):
        store.insert(order, ("edi", "ISA-000000101"))
    assert store.find_by_key(order.key) is order


# ---------------------------------------------------------------- acceptance and bookings


def test_a_quote_withdrawn_after_receipt_blocks_acceptance(home):
    ref = visible(home)
    home.quotes = QuoteBook([QuoteEdition("Q-MODEL-1044", 2, "MODEL-ORG-A", "superseded", date(2026, 12, 31))])
    with pytest.raises(ValueError):
        home.accept(ref, t("2026-12-03T15:10:00Z"), OWNER, OWNER, DEPUTY)


def test_bookings_follow_acceptance(home):
    ref = visible(home)
    with pytest.raises(ValueError):
        home.request_booking(ref, "S1", CARRIER, "CBR-MODEL-01", t("2026-12-10T20:00:00Z"), t("2026-12-03T15:40:00Z"), OWNER)


def test_a_new_booking_request_for_a_confirmed_leg_keeps_it_confirmed_and_rebinds(home):
    ref = booked(home)
    home.request_booking(ref, "S1", CARRIER, "CBR-MODEL-11", t("2026-12-10T20:00:00Z"), t("2026-12-05T10:00:00Z"), OWNER)
    shipment = home.store.get(ref).shipments["S1"]
    assert shipment.booking is BookingStatus.CONFIRMED and shipment.carrier_booking_ref == "CBR-MODEL-11"


def test_a_correction_with_another_quote_problem_keeps_the_order_in_clarification(home):
    outcome = home.receive(edi_receipt("2026-12-03T14:03:00Z", facts=po_facts(edition=1)))
    fix = home.receive(edi_receipt("2026-12-03T16:00:00Z", "ISA-000000102", replace(po_facts(), quote_id="Q-MODEL-9999")))
    home.decide_amendment(outcome.order_ref, fix.amendment_id, True, t("2026-12-03T16:20:00Z"), "HOU-INT-01 (MODEL)")
    order = home.store.get(outcome.order_ref)
    assert order.status is OrderStatus.IN_CLARIFICATION and order.clarification == "quote.unknown"


# ---------------------------------------------------------------- expectations, updates and delivery


def test_expectations_skip_orders_not_yet_accepted_and_wait_for_a_feed_answer_after_the_due_time(home):
    booked(home)
    other = home.receive(
        replace(edi_receipt("2026-12-04T10:00:00Z", "ISA-000000300"), customer_order_id="PO-MODEL-4712")
    )
    assert home.store.get(other.order_ref).status is OrderStatus.RECEIVED
    home.poll(FEED, t("2026-12-10T09:00:00Z"), True, [])
    assert home.check_expected(FEED, t("2026-12-13T15:00:00Z")) == []  # last answer came before the due time
    home.poll(FEED, t("2026-12-13T15:00:00Z"), True, [])
    assert len(home.check_expected(FEED, t("2026-12-13T15:00:00Z"))) == 2


def test_a_promised_update_is_noted_only_on_the_items_of_that_shipment(home):
    ref = booked(home)
    home.receive(replace(edi_receipt("2026-12-05T10:00:00Z", "ISA-X-1"), sender="ZZ:UNKNOWN"))
    home.set_next_update(ref, "S2", t("2026-12-14T16:00:00Z"), t("2026-12-13T16:30:00Z"), OWNER)
    intake = home.open_items(WorkKind.INTAKE)[0]
    assert intake.updates == []


def test_confirming_a_delivery_twice_keeps_the_first_confirmation(home):
    ref = booked(home)
    home.confirm_delivery(ref, "S1", t("2027-01-06T18:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)")
    home.confirm_delivery(ref, "S1", t("2027-01-07T18:00:00Z"), "destination_operations", "HOU-DEL-02 (MODEL)")
    assert home.store.get(ref).shipments["S1"].milestones[Milestone.DELIVERED].at == t("2027-01-06T18:00:00Z")


def test_closing_an_item_twice_keeps_the_first_closure(home):
    ref = booked(home)
    proposal = home.receive(edi_receipt("2026-12-07T15:00:00Z", "ISA-000000177", po_facts(date(2026, 12, 13))))
    home.decide_amendment(ref, proposal.amendment_id, False, t("2026-12-07T19:00:00Z"), OWNER, "cutoff")
    item = home.item(proposal.work_item)
    home._close(item.item_id, t("2026-12-08T10:00:00Z"), "second closure")
    assert item.closed_at == t("2026-12-07T19:00:00Z") and item.closure.startswith("declined")


def test_last_action_is_per_order(home):
    ref = accepted(home)
    home.receive(edi_receipt("2026-12-03T16:00:00Z", "ISA-000000140", replace(po_facts(), delivery_to="MODEL-DOOR-HOU-78")))
    assert home.last_action(ref)[2] == "proposed change"
    assert home.last_action("EO-MODEL-9999") is None


# ---------------------------------------------------------------- keys, text, view and contracts


@pytest.mark.parametrize(
    "facts",
    [
        replace(po_facts(), lines=()),
        replace(po_facts(), lines=(po_facts().lines[0], po_facts().lines[0])),
        replace(po_facts(), lines=(OrderLine(1, 0, "40HC", date(2026, 12, 7), "P"),)),
        replace(po_facts(), quote_id="Q MODEL 1044!"),
        replace(po_facts(), destination="Houston"),
    ],
)
def test_facts_that_cannot_be_normalized_are_refused(facts):
    with pytest.raises(ValueError):
        normalize_facts(facts)


def test_keys_and_locations_normalize():
    assert normalize_order_id(" po model 4711 ") == "POMODEL4711"
    with pytest.raises(ValueError):
        normalize_order_id("  ")
    assert normalize_locode("us hou") == "USHOU"
    assert normalize_locode("HOUSTON", {"HOUSTON": "USHOU"}) == "USHOU"
    assert order_key("MODEL-ORG-A", "po-1").customer_order_id == "PO-1"


def test_facts_helpers():
    facts = po_facts()
    assert facts.containers == 3 and facts.line(9) is None
    assert facts.changed_lines(replace(facts, origin="NLRTM")) == (1, 2)


@pytest.mark.parametrize(
    "hour, minute, text",
    [(0, 0, "midnight"), (12, 0, "noon"), (15, 30, "3:30 p.m."), (9, 0, "9 a.m."), (12, 5, "12:05 p.m.")],
)
def test_ap_clock(hour, minute, text):
    from datetime import datetime

    assert ap_clock(datetime(2026, 12, 3, hour, minute)) == text


def test_ap_dates_use_ap_month_names():
    assert [ap_date(date(2026, m, 1)) for m in (3, 6, 9)] == ["March 1", "June 1", "Sept. 1"]


def test_a_snapshot_is_never_shown_to_another_organization(home):
    ref = booked(home)
    snap = home._published[ref]
    assert customer_view(snap, home.directory.principals["B-SHIP"]) is None


def test_contract_helpers_refuse_unknown_names_and_carry_missing_facts():
    with pytest.raises(KeyError):
        contracts.load("nothing.v9")
    unresolved = replace(edi_receipt("2026-12-03T14:03:00Z"), facts=None)
    assert contracts.receipt(unresolved, "unresolved", None)["facts"] is None


def test_a_booking_without_a_planned_departure_has_no_loading_expectation(home):
    ref = booked(home)
    home.store.get(ref).shipments["S2"].planned_departure = None
    home.poll(FEED, t("2026-12-20T15:00:00Z"), True, [])
    opened = home.check_expected(FEED, t("2026-12-20T15:00:00Z"))
    assert [home.item(i).refs[1] for i in opened] == ["S1"]
