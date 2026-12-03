"""Split shipments and delivery evidence (A0-1.5, A0-1.8, R06)."""

from __future__ import annotations

import pytest
from conftest import booked

from eoh.model import Milestone
from eoh.scenario import FEED, FINANCE, evidence, t


def _arrived_and_out(home):
    ref = booked(home)
    home.poll(FEED, t("2026-12-10T13:00:00Z"), True, [evidence(n, "2026-12-10T13:00:00Z") for n in ("load_s1_a", "load_s1_b")])
    home.poll(
        FEED,
        t("2027-01-05T17:00:00Z"),
        True,
        [evidence(n, "2027-01-05T17:00:00Z") for n in ("arri_s1", "disc_s1_a", "disc_s1_b", "gtot_s1_a", "gtot_s1_b")],
    )
    return ref


def test_discharge_and_gate_out_never_count_as_delivery(home):
    ref = _arrived_and_out(home)
    shipment = home.store.get(ref).shipments["S1"]
    assert shipment.latest_milestone() is Milestone.GATED_OUT and not shipment.delivered
    assert "S1: out of terminal at Houston." in home.render("A-SHIP", ref)


def test_only_an_authorized_last_mile_source_changes_delivery(home):
    ref = _arrived_and_out(home)
    with pytest.raises(PermissionError):
        home.confirm_delivery(ref, "S1", t("2027-01-06T18:00:00Z"), "carrier_gate_out", "MODEL-CARRIER")
    home.confirm_delivery(ref, "S1", t("2027-01-06T18:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)", "POD-1")
    assert home.store.get(ref).shipments["S1"].delivered


def test_one_child_delivered_shows_one_of_two_and_the_pod_has_its_own_state(home):
    ref = _arrived_and_out(home)
    home.confirm_delivery(ref, "S1", t("2027-01-06T18:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)", "POD-1")
    assert home.render("A-SHIP", ref).startswith("Partly delivered (1 of 2). S1: delivered, POD pending. S2: booked.")
    home.release_pod(ref, "S1", t("2027-01-07T16:00:00Z"), "HOU-DEL-01 (MODEL)")
    assert "S1: delivered, POD available" in home.render("A-SHIP", ref)
    assert "POD S1" in home.render("A-BILL", ref)


def test_invoice_release_is_independent_of_delivery(home):
    ref = booked(home)
    home.draft_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T15:00:00Z"), FINANCE)
    home.release_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T16:00:00Z"), FINANCE)
    assert "invoice INV-MODEL-0241-1 v1" in home.render("A-BILL", ref)
    assert not any(s.delivered for s in home.store.get(ref).shipments.values())


def test_a_delivered_shipment_is_not_checked_for_overdue_milestones(home):
    ref = booked(home)
    home.confirm_delivery(ref, "S2", t("2026-12-20T18:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)")
    report = home.reconcile(FEED, t("2026-12-21T15:00:00Z"), True, [])
    flagged = [home.item(i).refs for i in report.opened]
    assert all("S2" not in refs for refs in flagged)
