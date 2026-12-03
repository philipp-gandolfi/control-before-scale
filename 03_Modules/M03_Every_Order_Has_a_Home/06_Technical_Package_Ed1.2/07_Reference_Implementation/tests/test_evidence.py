"""Carrier evidence reaches the right leg once (A0-2.3, A0-2.4, R04)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from conftest import accepted, booked

from eoh.model import BookingStatus, Classifier, Evidence, EvidenceKind, Milestone, WorkKind
from eoh.scenario import CARRIER, CONTAINERS, FEED, OWNER, evidence, t


def _event(kind, classifier, booking="CBR-MODEL-01", location="DEHAM", when="2026-12-10T11:30:00Z", created="2026-12-10T11:45:00Z", event_id="MODEL-EV-0900", equipment=()):
    return Evidence(
        CARRIER, event_id, kind, classifier, t(when), t(created) if created else None, t("2026-12-10T13:00:00Z"), booking, location, tuple(equipment)
    )


def test_a_confirmation_applies_to_the_bound_leg_only(home):
    ref = accepted(home)
    home.request_booking(ref, "S1", CARRIER, "CBR-MODEL-01", t("2026-12-10T20:00:00Z"), t("2026-12-03T15:40:00Z"), OWNER)
    home.request_booking(ref, "S2", CARRIER, "CBR-MODEL-02", t("2026-12-12T18:00:00Z"), t("2026-12-03T15:40:00Z"), OWNER)
    assert home.apply_evidence(evidence("conf_s1", "2026-12-03T21:40:00Z")) == "applied"
    order = home.store.get(ref)
    assert order.shipments["S1"].booking is BookingStatus.CONFIRMED
    assert order.shipments["S2"].booking is BookingStatus.REQUESTED
    assert order.shipments["S1"].confirmation_event == "MODEL-CARRIER:MODEL-EV-0001"


def test_evidence_for_an_unbound_booking_goes_to_integration_not_to_a_shipment(home):
    booked(home)
    outcome = home.apply_evidence(_event(EvidenceKind.ARRIVAL, Classifier.ESTIMATED, booking="CBR-UNKNOWN", location="USHOU"))
    assert outcome == "unmatched"
    item = home.open_items(WorkKind.EVIDENCE_REVIEW)[0]
    assert item.owner == "IT-INT-01 (MODEL)"


def test_the_same_event_is_applied_once(home):
    ref = booked(home)
    load = evidence("load_s1_a", "2026-12-10T13:00:00Z")
    assert home.apply_evidence(load) == "partial"
    assert home.apply_evidence(load) == "duplicate"
    assert home.store.get(ref).shipments["S1"].equipment_count(Milestone.LOADED) == 1


def test_one_of_two_containers_loaded_is_shown_as_progress_never_as_loaded(home):
    ref = booked(home)
    home.apply_evidence(evidence("load_s1_a", "2026-12-10T13:00:00Z"))
    assert home.store.get(ref).shipments["S1"].latest_milestone() is None
    assert home.render("A-SHIP", ref) == "Booked. S1: booked (1 of 2 containers loaded). S2: booked. Docs: quote ed. 2."
    home.apply_evidence(evidence("load_s1_b", "2026-12-10T13:00:00Z"))
    assert home.store.get(ref).shipments["S1"].latest_milestone() is Milestone.LOADED


@pytest.mark.parametrize(
    "event, reason",
    [
        (lambda: _event(EvidenceKind.LOADED, Classifier.ACTUAL, location="USHOU", equipment=CONTAINERS["S1"][:1]), "expected port"),
        (lambda: _event(EvidenceKind.ARRIVAL, Classifier.ACTUAL, location="DEHAM"), "discharge port"),
        (lambda: _event(EvidenceKind.DEPARTURE, Classifier.ACTUAL, location="USHOU"), "load port"),
        (lambda: _event(EvidenceKind.LOADED, Classifier.ACTUAL, equipment=()), "equipment reference"),
        (lambda: _event(EvidenceKind.LOADED, Classifier.ACTUAL, equipment=("MDLU1000099", "MDLU1000100", "MDLU1000101")), "more containers"),
    ],
)
def test_evidence_that_does_not_fit_the_leg_goes_to_the_shipment_owner(home, event, reason):
    ref = booked(home)
    assert home.apply_evidence(event()) == "conflict"
    item = home.open_items(WorkKind.EVIDENCE_REVIEW)[0]
    assert item.owner == "HOU-OCN-01 (MODEL)" and reason in item.reason
    assert home.store.get(ref).shipments["S1"].milestones == {}


def test_estimates_are_ordered_by_creation_time_not_by_arrival(home):
    ref = booked(home)
    home.apply_evidence(evidence("eta_s1_jan4", "2026-12-12T13:00:00Z"))
    assert home.apply_evidence(evidence("eta_s1_jan2", "2026-12-12T14:00:00Z")) == "older"
    shipment = home.store.get(ref).shipments["S1"]
    assert shipment.eta.event_id == "MODEL-EV-0006"
    assert len(shipment.estimates) == 2


def test_an_estimate_without_creation_time_is_held_for_review(home):
    ref = booked(home)
    outcome = home.apply_evidence(_event(EvidenceKind.ARRIVAL, Classifier.ESTIMATED, location="USHOU", when="2027-01-03T10:00:00Z", created=None))
    assert outcome == "held"
    assert home.store.get(ref).shipments["S1"].eta is None
    assert "creation time" in home.open_items(WorkKind.EVIDENCE_REVIEW)[0].reason


def test_two_equally_new_estimates_that_disagree_withdraw_the_eta_until_a_newer_one_settles_it(home):
    ref = booked(home)
    home.apply_evidence(evidence("eta_s1_jan2", "2026-12-10T13:00:00Z"))
    assert "S1: booked, ETA Jan. 2 (carrier, Dec. 10)." in home.render("A-SHIP", ref)
    tie = _event(EvidenceKind.ARRIVAL, Classifier.ESTIMATED, location="USHOU", when="2027-01-03T10:00:00Z", created="2026-12-10T11:45:00Z", event_id="MODEL-EV-0950")
    assert home.apply_evidence(tie) == "held"
    shipment = home.store.get(ref).shipments["S1"]
    assert shipment.eta is None and shipment.eta_in_review
    assert "S1: booked, ETA under review." in home.render("A-SHIP", ref)
    review = home.open_items(WorkKind.EVIDENCE_REVIEW)[0]
    assert review.owner == OWNER and "same creation time" in review.reason
    assert home.notices_for("A-SHIP")[-1].kinds == ("eta_changed",)
    newer = _event(EvidenceKind.ARRIVAL, Classifier.ESTIMATED, location="USHOU", when="2027-01-04T10:00:00Z", created="2026-12-11T09:00:00Z", event_id="MODEL-EV-0951")
    assert home.apply_evidence(newer) == "applied"
    assert "S1: booked, ETA Jan. 4 (carrier, Dec. 11)." in home.render("A-SHIP", ref)
    assert home.item(review.item_id).status == "closed" and "MODEL-EV-0951" in home.item(review.item_id).closure
    assert home.notices_for("A-SHIP")[-1].kinds == ("eta_changed",)


def test_the_same_estimate_published_twice_under_two_event_ids_is_a_repeat(home):
    ref = booked(home)
    home.apply_evidence(evidence("eta_s1_jan2", "2026-12-10T13:00:00Z"))
    copy = replace(evidence("eta_s1_jan2", "2026-12-10T13:30:00Z"), event_id="MODEL-EV-0952")
    assert home.apply_evidence(copy) == "repeat"
    assert home.store.get(ref).shipments["S1"].eta.event_id == "MODEL-EV-0005"
    assert home.open_items(WorkKind.EVIDENCE_REVIEW) == []


def test_planned_departure_moves_the_loading_expectation(home):
    ref = booked(home)
    home.apply_evidence(_event(EvidenceKind.DEPARTURE, Classifier.PLANNED, booking="CBR-MODEL-02", when="2026-12-14T18:00:00Z", event_id="MODEL-EV-0960"))
    assert home.store.get(ref).shipments["S2"].planned_departure == t("2026-12-14T18:00:00Z")


@pytest.mark.parametrize(
    "kind, classifier, location",
    [
        (EvidenceKind.DEPARTURE, Classifier.ESTIMATED, "DEHAM"),
        (EvidenceKind.ARRIVAL, Classifier.PLANNED, "USHOU"),
        (EvidenceKind.LOADED, Classifier.ESTIMATED, "DEHAM"),
        (EvidenceKind.BOOKING_CONFIRMED, Classifier.PLANNED, None),
    ],
)
def test_classifiers_outside_the_profile_are_recorded_and_ignored(home, kind, classifier, location):
    ref = booked(home)
    before = home.render("A-SHIP", ref)
    assert home.apply_evidence(_event(kind, classifier, location=location)) == "ignored_classifier"
    assert home.render("A-SHIP", ref) == before


def _departure(event_id="MODEL-EV-0970", when="2026-12-10T21:00:00Z"):
    return _event(EvidenceKind.DEPARTURE, Classifier.ACTUAL, when=when, created=when, event_id=event_id)


def test_an_actual_departure_of_a_fully_loaded_leg_is_a_milestone(home):
    ref = booked(home)
    for name in ("load_s1_a", "load_s1_b"):
        home.apply_evidence(evidence(name, "2026-12-10T13:00:00Z"))
    home.apply_evidence(_departure())
    assert home.store.get(ref).shipments["S1"].latest_milestone() is Milestone.DEPARTED
    assert "S1: departed." in home.render("A-SHIP", ref)
    assert home.apply_evidence(_departure("MODEL-EV-0971")) == "repeat"


def test_a_departure_with_one_of_two_containers_loaded_leaves_the_leg_booked_and_operations_gets_the_gap(home):
    ref = booked(home)
    home.apply_evidence(evidence("load_s1_a", "2026-12-10T13:00:00Z"))
    assert home.apply_evidence(_departure()) == "applied"  # recorded, but it speaks only for the loaded container
    shipment = home.store.get(ref).shipments["S1"]
    assert shipment.latest_milestone() is None and not shipment.has_reached(Milestone.LOADED)
    assert "S1: booked (1 of 2 containers loaded)." in home.render("A-SHIP", ref)
    report = home.reconcile(FEED, t("2026-12-11T10:00:00Z"), True, [])  # loading was due Dec. 11, 08:00 UTC
    assert [home.item(i).refs[1] for i in report.opened] == ["S1"]
    assert home.item(report.opened[0]).kind is WorkKind.MISSING_MILESTONE
    assert home.open_items(WorkKind.FEED_INCIDENT) == []
    home.apply_evidence(evidence("load_s1_b", "2026-12-11T11:00:00Z"))
    assert "S1: departed." in home.render("A-SHIP", ref)
    assert home.item(report.opened[0]).status == "closed"


def test_a_container_loaded_after_its_vessel_left_does_not_make_the_leg_departed(home):
    ref = booked(home)
    home.apply_evidence(evidence("load_s1_a", "2026-12-10T13:00:00Z"))
    home.apply_evidence(_departure())
    late = _event(EvidenceKind.LOADED, Classifier.ACTUAL, when="2026-12-17T09:00:00Z", created="2026-12-17T09:10:00Z",
                  event_id="MODEL-EV-0972", equipment=CONTAINERS["S1"][1:])
    assert home.apply_evidence(late) == "applied"
    shipment = home.store.get(ref).shipments["S1"]
    assert shipment.latest_milestone() is Milestone.LOADED
    assert "S1: loaded." in home.render("A-SHIP", ref)


def test_a_second_confirmation_of_a_confirmed_booking_changes_nothing(home):
    ref = booked(home)
    again = replace(evidence("conf_s1", "2026-12-04T09:00:00Z"), event_id="MODEL-EV-0980")
    assert home.apply_evidence(again) == "repeat"
    assert home.store.get(ref).shipments["S1"].booking is BookingStatus.CONFIRMED
