"""Genuine changes stay on the same order; an accepted change never leaves a false booking status (R01, R09)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import pytest
from conftest import accepted, booked, changed_facts

from eoh.model import BookingStatus, Classifier, Evidence, EvidenceKind, FeedScope, OrderLine, WorkKind
from eoh.scenario import CARRIER, FEED, OWNER, build_home, edi_receipt, evidence, po_facts, t
from eoh.service import OrderHome


def _propose(home: OrderHome, at: str = "2026-12-07T15:00:00Z", facts=None):
    return home.receive(edi_receipt(at, "ISA-000000177", facts or changed_facts()))


def _confirmation(event_id: str, created: str, received: str) -> Evidence:
    return Evidence(
        CARRIER, event_id, EvidenceKind.BOOKING_CONFIRMED, Classifier.ACTUAL, t(created), t(created), t(received), "CBR-MODEL-02"
    )


def test_a_declined_change_keeps_scope_and_bookings_and_tells_the_customer_once(home):
    ref = booked(home)
    proposal = _propose(home)
    assert home.render("A-SHIP", ref).endswith("Change in review. Docs: quote ed. 2.")
    home.decide_amendment(ref, proposal.amendment_id, False, t("2026-12-07T19:00:00Z"), OWNER, "misses cutoff")
    order = home.store.get(ref)
    assert order.effective == po_facts()
    assert all(s.booking is BookingStatus.CONFIRMED for s in order.shipments.values())
    assert home.open_items(WorkKind.AMENDMENT) == []
    assert [n.kinds for n in home.notices_for("A-SHIP")][-1] == ("change_decided",)


def test_an_accepted_change_after_booking_reopens_only_the_affected_leg(home):
    ref = booked(home)
    proposal = _propose(home)
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    order = home.store.get(ref)
    assert order.effective.line(2).ready_date == date(2026, 12, 13)
    assert order.shipments["S1"].booking is BookingStatus.CONFIRMED
    assert order.shipments["S2"].booking is BookingStatus.CHANGE_PENDING
    assert home.render("A-SHIP", ref) == (
        "Partly booked (1 of 2). S1: booked. S2: change awaiting carrier confirmation. Docs: quote ed. 2."
    )


def test_a_confirmation_created_before_the_change_does_not_restore_booked(home):
    ref = booked(home)
    proposal = _propose(home)
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    stale = home.apply_evidence(_confirmation("MODEL-EV-0201", "2026-12-07T18:00:00Z", "2026-12-07T19:30:00Z"))
    assert stale == "stale_confirmation"
    assert home.store.get(ref).shipments["S2"].booking is BookingStatus.CHANGE_PENDING
    fresh = home.apply_evidence(_confirmation("MODEL-EV-0202", "2026-12-08T09:00:00Z", "2026-12-08T09:05:00Z"))
    assert fresh == "applied"
    assert home.store.get(ref).shipments["S2"].booking is BookingStatus.CONFIRMED
    assert home.notices_for("A-SHIP")[-1].kinds == ("booked",)


def test_a_change_to_an_unaccepted_quote_edition_cannot_be_accepted(home):
    ref = booked(home)
    proposal = _propose(home, facts=po_facts(edition=1))
    with pytest.raises(ValueError):
        home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)


def test_a_later_different_change_supersedes_the_pending_one(home):
    ref = booked(home)
    first = _propose(home)
    second = home.receive(edi_receipt("2026-12-07T16:00:00Z", "ISA-000000178", changed_facts(date(2026, 12, 11))))
    order = home.store.get(ref)
    assert order.amendments[0].status.value == "declined" and order.amendments[0].reason == "superseded by a later change"
    assert order.pending_amendment().amendment_id == second.amendment_id
    assert home.item(first.work_item).status == "closed"


def test_a_repeated_change_message_is_a_duplicate_of_the_pending_change(home):
    booked(home)
    first = _propose(home)
    again = home.receive(edi_receipt("2026-12-07T15:05:00Z", "ISA-000000179", changed_facts()))
    assert again.disposition == "duplicate" and again.amendment_id == first.amendment_id


def test_a_decided_change_cannot_be_decided_again(home):
    ref = booked(home)
    proposal = _propose(home)
    home.decide_amendment(ref, proposal.amendment_id, False, t("2026-12-07T19:00:00Z"), OWNER)
    with pytest.raises(ValueError):
        home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T20:00:00Z"), OWNER)


def test_a_quantity_change_updates_the_shipment_count(home):
    ref = booked(home)
    facts = po_facts()
    more = replace(facts, lines=(facts.lines[0], replace(facts.lines[1], containers=2)))
    proposal = _propose(home, facts=more)
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    assert home.store.get(ref).shipments["S2"].containers == 2


def test_a_confirmation_without_creation_time_does_not_end_a_pending_change(home):
    ref = booked(home)
    proposal = _propose(home)
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    undated = Evidence(
        CARRIER, "MODEL-EV-0203", EvidenceKind.BOOKING_CONFIRMED, Classifier.ACTUAL, t("2026-12-08T09:00:00Z"), None,
        t("2026-12-08T09:05:00Z"), "CBR-MODEL-02",
    )
    assert home.apply_evidence(undated) == "held"
    assert home.store.get(ref).shipments["S2"].booking is BookingStatus.CHANGE_PENDING
    review = home.open_items(WorkKind.EVIDENCE_REVIEW)[0]
    assert review.owner == OWNER and "creation time" in review.reason


# ---------------------------------------------------------------- the legs follow the accepted lines


def _lines(*lines):
    return replace(po_facts(), lines=tuple(lines))


LINE_1, LINE_2 = po_facts().lines
LINE_3 = OrderLine(3, 1, "40HC", date(2026, 12, 28), "MODEL-PICKUP-DE-3")


def _deliver(home, ref, *legs):
    for leg in legs:
        home.confirm_delivery(ref, leg, t("2026-12-20T18:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)")


def test_an_added_line_gets_its_own_leg_and_the_order_is_no_longer_delivered(home):
    ref = booked(home)
    _deliver(home, ref, "S1", "S2")
    assert home.render("A-SHIP", ref).startswith("Delivered.")
    proposal = _propose(home, "2026-12-21T15:00:00Z", _lines(LINE_1, LINE_2, LINE_3))
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-21T16:00:00Z"), OWNER)
    assert home.render("A-SHIP", ref).startswith(
        "Partly delivered (2 of 3). S1: delivered, POD pending. S2: delivered, POD pending. S3: awaiting carrier booking."
    )
    home.request_booking(ref, "S3", CARRIER, "CBR-MODEL-03", t("2027-01-05T20:00:00Z"), t("2026-12-21T17:00:00Z"), OWNER)
    assert home.store.get(ref).shipments["S3"].booking is BookingStatus.REQUESTED


def test_a_removed_line_leaves_the_view_and_its_booking_goes_to_the_owner_to_cancel(home):
    ref = booked(home)
    proposal = _propose(home, facts=_lines(LINE_1))
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    assert home.render("A-SHIP", ref) == "Booked. S1: booked. Docs: quote ed. 2."
    cancel = home.open_items(WorkKind.AMENDMENT)[0]
    assert cancel.owner == OWNER and cancel.refs == (ref, "S2", "CBR-MODEL-02")
    assert cancel.next_action.startswith("Cancel the carrier booking")
    late = evidence("load_s2", "2026-12-13T21:00:00Z")
    assert home.apply_evidence(late) == "conflict"
    assert "removed by an accepted change" in home.open_items(WorkKind.EVIDENCE_REVIEW)[0].reason
    assert "S2" not in home.render("A-SHIP", ref)
    for action in (
        lambda: home.request_booking(ref, "S2", CARRIER, "CBR-MODEL-12", t("2026-12-12T18:00:00Z"), t("2026-12-08T10:00:00Z"), OWNER),
        lambda: home.set_next_update(ref, "S2", t("2026-12-14T16:00:00Z"), t("2026-12-08T10:00:00Z"), OWNER),
        lambda: home.confirm_delivery(ref, "S2", t("2027-01-08T14:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)"),
    ):
        with pytest.raises(ValueError):
            action()


def test_a_removed_line_without_a_booking_needs_no_cancellation(home):
    ref = accepted(home)
    proposal = _propose(home, "2026-12-04T10:00:00Z", _lines(LINE_1))
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-04T11:00:00Z"), OWNER)
    assert home.open_items(WorkKind.AMENDMENT) == []
    assert home.render("A-SHIP", ref) == "Accepted by Kinward Freight. S1: awaiting carrier booking. Docs: quote ed. 2."


def test_a_line_that_returns_after_removal_starts_again_without_its_old_booking(home):
    ref = booked(home)
    removed = _propose(home, facts=_lines(LINE_1))
    home.decide_amendment(ref, removed.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    back = home.receive(edi_receipt("2026-12-08T15:00:00Z", "ISA-000000178", po_facts()))
    home.decide_amendment(ref, back.amendment_id, True, t("2026-12-08T16:00:00Z"), OWNER)
    assert home.store.get(ref).shipments["S2"].booking is BookingStatus.NONE
    assert "S2: awaiting carrier booking" in home.render("A-SHIP", ref)
    assert home.apply_evidence(evidence("load_s2", "2026-12-13T21:00:00Z")) == "unmatched"


@pytest.mark.parametrize(
    "prepare, change, words",
    [
        (lambda h, r: _deliver(h, r, "S2"), _lines(LINE_1), "cannot be removed"),
        (lambda h, r: h.apply_evidence(evidence("load_s1_a", "2026-12-10T13:00:00Z")), replace(po_facts(), origin="USHOU"), "origin cannot change"),
        (lambda h, r: h.apply_evidence(evidence("arri_s2", "2027-01-05T23:00:00Z")), replace(po_facts(), destination="DEHAM"), "destination cannot change"),
        (lambda h, r: [h.apply_evidence(evidence(n, "2026-12-10T13:00:00Z")) for n in ("load_s1_a", "load_s1_b")],
         _lines(replace(LINE_1, containers=1), LINE_2), "cannot drop below"),
        (lambda h, r: [h.apply_evidence(evidence(n, "2026-12-13T21:00:00Z")) for n in ("load_s2",)]
         + [h.apply_evidence(Evidence(CARRIER, "MODEL-EV-0204", EvidenceKind.DEPARTURE, Classifier.ACTUAL, t("2026-12-13T23:00:00Z"),
                                      t("2026-12-13T23:00:00Z"), t("2026-12-13T23:10:00Z"), "CBR-MODEL-02", "DEHAM"))],
         _lines(LINE_1, replace(LINE_2, containers=2)), "cannot add containers"),
    ],
    ids=["remove-delivered-line", "origin-after-loading", "destination-after-arrival", "below-reported-containers", "add-after-departure"],
)
def test_a_change_cannot_rewrite_what_the_carrier_or_destination_already_reported(home, prepare, change, words):
    ref = booked(home)
    prepare(home, ref)
    before = home.render("A-SHIP", ref)
    proposal = _propose(home, "2026-12-14T15:00:00Z", change)
    with pytest.raises(ValueError, match=words):
        home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-14T16:00:00Z"), OWNER)
    assert home.store.get(ref).pending_amendment().amendment_id == proposal.amendment_id
    home.decide_amendment(ref, proposal.amendment_id, False, t("2026-12-14T16:05:00Z"), OWNER, "goods already moved")
    assert home.render("A-SHIP", ref) == before


def _home_with_new_york() -> OrderHome:
    base = build_home()
    config = replace(
        base.config,
        approved_locations=frozenset({"DEHAM", "USHOU", "USNYC"}),
        place_names={"DEHAM": "Hamburg", "USHOU": "Houston", "USNYC": "New York"},
    )
    home = OrderHome(config, base.directory, base.quotes, base.routing)
    home.add_feed(FeedScope(FEED, CARRIER, failure_window=timedelta(hours=4)))
    return home


def _arrival(event_id, place):
    when = t("2027-01-04T18:40:00Z")
    return Evidence(CARRIER, event_id, EvidenceKind.ARRIVAL, Classifier.ACTUAL, when, when, when, "CBR-MODEL-01", place)


def test_an_accepted_destination_change_moves_the_arrival_port_and_withdraws_the_old_eta():
    home = _home_with_new_york()
    ref = booked(home)
    for name in ("load_s1_a", "load_s1_b", "eta_s1_jan2"):
        home.apply_evidence(evidence(name, "2026-12-10T13:00:00Z"))
    assert "ETA Jan. 2" in home.render("A-SHIP", ref)
    proposal = _propose(home, "2026-12-11T15:00:00Z", replace(po_facts(), destination="USNYC"))
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-11T16:00:00Z"), OWNER)
    assert home.render("A-SHIP", ref) == (
        "In transit. S1: loaded, change awaiting carrier confirmation. S2: change awaiting carrier confirmation. Docs: quote ed. 2."
    )
    assert home.apply_evidence(evidence("eta_s1_jan4", "2026-12-12T13:00:00Z")) == "conflict"  # an estimate for Houston
    assert home.apply_evidence(_arrival("MODEL-EV-0205", "USHOU")) == "conflict"
    assert "Houston" not in home.render("A-SHIP", ref)
    assert home.apply_evidence(_arrival("MODEL-EV-0206", "USNYC")) == "applied"
    assert "S1: arrived at New York, change awaiting carrier confirmation." in home.render("A-SHIP", ref)


def test_a_change_after_loading_keeps_the_loaded_status_and_shows_the_pending_change(home):
    ref = booked(home)
    home.apply_evidence(evidence("load_s2", "2026-12-13T21:00:00Z"))
    proposal = _propose(home, "2026-12-14T15:00:00Z")
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-14T16:00:00Z"), OWNER)
    assert "S2: loaded, change awaiting carrier confirmation." in home.render("A-SHIP", ref)
    assert home.apply_evidence(_confirmation("MODEL-EV-0207", "2026-12-14T15:30:00Z", "2026-12-14T16:10:00Z")) == "stale_confirmation"
    assert "S2: loaded, change awaiting carrier confirmation." in home.render("A-SHIP", ref)
    assert home.apply_evidence(_confirmation("MODEL-EV-0208", "2026-12-15T09:00:00Z", "2026-12-15T09:05:00Z")) == "applied"
    assert "S2: loaded." in home.render("A-SHIP", ref)
    assert home.notices_for("A-SHIP")[-1].kinds == ("booked",)


def test_more_containers_after_loading_withdraw_loaded_until_every_container_is_loaded(home):
    ref = booked(home)
    for name in ("load_s1_a", "load_s1_b"):
        home.apply_evidence(evidence(name, "2026-12-10T13:00:00Z"))
    proposal = _propose(home, "2026-12-10T14:00:00Z", _lines(replace(LINE_1, containers=3), LINE_2))
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-10T15:00:00Z"), OWNER)
    assert "S1: change awaiting carrier confirmation (2 of 3 containers loaded)." in home.render("A-SHIP", ref)
    fresh = Evidence(CARRIER, "MODEL-EV-0209", EvidenceKind.BOOKING_CONFIRMED, Classifier.ACTUAL, t("2026-12-10T16:00:00Z"),
                     t("2026-12-10T16:00:00Z"), t("2026-12-10T16:05:00Z"), "CBR-MODEL-01")
    assert home.apply_evidence(fresh) == "applied"
    assert "S1: booked (2 of 3 containers loaded)." in home.render("A-SHIP", ref)
    third = Evidence(CARRIER, "MODEL-EV-0210", EvidenceKind.LOADED, Classifier.ACTUAL, t("2026-12-10T18:00:00Z"),
                     t("2026-12-10T18:05:00Z"), t("2026-12-10T18:10:00Z"), "CBR-MODEL-01", "DEHAM", ("MDLU1000040",))
    assert home.apply_evidence(third) == "applied"
    assert "S1: loaded." in home.render("A-SHIP", ref)


def test_fewer_containers_can_complete_a_container_milestone_and_close_the_gap(home):
    ref = booked(home)
    home.apply_evidence(evidence("load_s1_a", "2026-12-10T13:00:00Z"))
    home.poll(FEED, t("2026-12-11T10:00:00Z"), True, [])
    gap = home.check_expected(FEED, t("2026-12-11T10:00:00Z"))
    assert [home.item(i).refs[1] for i in gap] == ["S1"]
    proposal = _propose(home, "2026-12-11T11:00:00Z", _lines(replace(LINE_1, containers=1), LINE_2))
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-11T12:00:00Z"), OWNER)
    assert "S1: loaded, change awaiting carrier confirmation." in home.render("A-SHIP", ref)
    assert home.item(gap[0]).status == "closed" and "accepted" in home.item(gap[0]).closure
