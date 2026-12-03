"""Properties that must hold for any order of events, not just for the model order."""

from __future__ import annotations

from datetime import timedelta

from conftest import booked
from hypothesis import given, settings
from hypothesis import strategies as st

from eoh.model import Channel, Classifier, Evidence, EvidenceKind, Receipt
from eoh.scenario import CARRIER, build_home, evidence, po_facts, t

S1_EVENTS = ("load_s1_a", "load_s1_b", "eta_s1_jan2", "eta_s1_jan4", "eta_s1_late", "arri_s1", "disc_s1_a", "disc_s1_b", "gtot_s1_a", "gtot_s1_b")


def _effective_state(order_of_events: list[str], duplicate: str | None = None):
    home = build_home()
    ref = booked(home)
    for name in order_of_events:
        home.apply_evidence(evidence(name, "2027-01-06T00:00:00Z"))
        if duplicate == name:
            home.apply_evidence(evidence(name, "2027-01-06T00:00:00Z"))
    shipment = home.store.get(ref).shipments["S1"]
    return (
        shipment.latest_milestone(),
        shipment.eta.event_id if shipment.eta else None,
        tuple(sorted((m.value, f.at) for m, f in shipment.milestones.items())),
        home.render("A-SHIP", ref),
    )


@settings(max_examples=60, deadline=None)
@given(st.permutations(S1_EVENTS))
def test_the_effective_state_does_not_depend_on_arrival_order(order_of_events):
    assert _effective_state(list(order_of_events)) == _effective_state(list(S1_EVENTS))


@settings(max_examples=40, deadline=None)
@given(st.permutations(S1_EVENTS), st.sampled_from(S1_EVENTS))
def test_applying_any_event_twice_changes_nothing(order_of_events, duplicate):
    assert _effective_state(list(order_of_events), duplicate) == _effective_state(list(order_of_events))


@settings(max_examples=60, deadline=None)
@given(st.lists(st.sampled_from([Channel.EDI, Channel.EMAIL, Channel.PORTAL]), min_size=1, max_size=6))
def test_any_mix_of_equivalent_receipts_is_one_order_and_one_receipt_notice(channels):
    home = build_home()
    senders = {Channel.EDI: "ZZ:ALDERREACH", Channel.EMAIL: "orders@alder-reach.example", Channel.PORTAL: "A-SHIP"}
    ref = None
    for index, channel in enumerate(channels):
        receipt = Receipt(channel, f"KEY-{index}", t("2026-12-03T14:03:00Z") + timedelta(minutes=index), senders[channel], "PO-MODEL-4711", po_facts())
        outcome = home.receive(receipt)
        ref = ref or outcome.order_ref
        home.confirm_readback(ref, t("2026-12-03T14:30:00Z"))
    assert len(home.store.all()) == 1
    assert len([n for n in home.notices if "received" in n.kinds]) == 1


@settings(max_examples=80, deadline=None)
@given(st.lists(st.tuples(st.integers(0, 400), st.integers(0, 600)), min_size=1, max_size=8, unique_by=lambda x: x[0]))
def test_the_effective_estimate_is_always_the_latest_created(estimates):
    home = build_home()
    ref = booked(home)
    base = t("2026-12-10T00:00:00Z")
    for index, (created_offset, eta_offset) in enumerate(estimates):
        home.apply_evidence(
            Evidence(
                CARRIER,
                f"P-{index}",
                EvidenceKind.ARRIVAL,
                Classifier.ESTIMATED,
                base + timedelta(days=20, hours=eta_offset),
                base + timedelta(minutes=created_offset),
                base + timedelta(days=5),
                "CBR-MODEL-01",
                "USHOU",
            )
        )
    latest = max(estimates, key=lambda x: x[0])
    assert home.store.get(ref).shipments["S1"].eta.created_time == base + timedelta(minutes=latest[0])


@settings(max_examples=60, deadline=None)
@given(st.permutations(S1_EVENTS))
def test_the_order_never_reads_delivered_without_destination_evidence(order_of_events):
    home = build_home()
    ref = booked(home)
    for name in order_of_events:
        home.apply_evidence(evidence(name, "2027-01-06T00:00:00Z"))
        assert "delivered" not in home.render("A-SHIP", ref).lower()


LEG_EVENTS = ("load_s1_a", "load_s1_b", "departure", "eta_s1_jan2", "arri_s1")


def _leg_event(name: str) -> Evidence:
    if name == "departure":
        when = t("2026-12-10T21:00:00Z")
        return Evidence(CARRIER, "MODEL-EV-0990", EvidenceKind.DEPARTURE, Classifier.ACTUAL, when, when, when, "CBR-MODEL-01", "DEHAM")
    return evidence(name, "2027-01-06T00:00:00Z")


@settings(max_examples=80, deadline=None)
@given(st.lists(st.sampled_from(LEG_EVENTS), unique=True, min_size=1))
def test_a_vessel_event_never_moves_a_leg_past_a_container_that_has_not_loaded(chosen):
    home = build_home()
    ref = booked(home)
    for name in chosen:
        home.apply_evidence(_leg_event(name))
    shipment = home.store.get(ref).shipments["S1"]
    fully_loaded = {"load_s1_a", "load_s1_b"} <= set(chosen)
    reached = shipment.latest_milestone()
    assert (reached is not None) == fully_loaded
    if not fully_loaded:
        assert "departed" not in home.render("A-SHIP", ref) and "arrived" not in home.render("A-SHIP", ref)
