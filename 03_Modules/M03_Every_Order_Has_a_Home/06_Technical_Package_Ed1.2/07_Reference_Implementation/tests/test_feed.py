"""A quiet feed, a failed feed and a missing milestone are three different things (A0-2.5 to A0-2.7, R03, R04)."""

from __future__ import annotations

import pytest
from conftest import booked

from eoh.model import WorkKind
from eoh.scenario import FEED, ORDER, OWNER, evidence, t
from eoh.service import PagingInterrupted


def _loaded(home):
    ref = booked(home)
    home.poll(FEED, t("2026-12-10T13:00:00Z"), True, [evidence(n, "2026-12-10T13:00:00Z") for n in ("load_s1_a", "load_s1_b", "eta_s1_jan2")])
    return ref


def test_a_valid_empty_answer_is_a_success_and_changes_nothing_else(home):
    ref = _loaded(home)
    view, notices = home.render("A-SHIP", ref), len(home.notices)
    report = home.reconcile(FEED, t("2026-12-11T15:00:00Z"), True, [])
    assert report.retrieval == "ok" and report.applied == 0 and report.opened == ()
    assert home.feeds[FEED].last_success_at == t("2026-12-11T15:00:00Z")
    assert home.render("A-SHIP", ref) == view and len(home.notices) == notices
    assert home.open_items() == []


def test_failures_inside_the_window_open_nothing_and_the_window_opens_one_incident(home):
    _loaded(home)
    home.reconcile(FEED, t("2026-12-11T15:00:00Z"), True, [])
    assert home.poll(FEED, t("2026-12-11T17:00:00Z"), False, reason="HTTP 503").incident is None
    assert home.poll(FEED, t("2026-12-11T20:59:00Z"), False, reason="HTTP 503").incident is None
    incident = home.poll(FEED, t("2026-12-11T21:00:00Z"), False, reason="timeout").incident
    assert incident is not None
    item = home.item(incident)
    assert item.kind is WorkKind.FEED_INCIDENT and item.owner == "IT-INT-01 (MODEL)" and item.backup == "IT-INT-02 (MODEL)"
    assert item.refs == ("EO-MODEL-0241/S1 CBR-MODEL-01", "EO-MODEL-0241/S2 CBR-MODEL-02")
    home.reconcile(FEED, t("2026-12-11T22:00:00Z"), False, reason="timeout")
    home.poll(FEED, t("2026-12-12T01:00:00Z"), False, reason="timeout")
    assert len(home.open_items(WorkKind.FEED_INCIDENT)) == 1
    assert len(item.updates) == 2


def test_the_customer_view_is_the_same_for_a_valid_empty_answer_and_a_failed_feed(home):
    ref = _loaded(home)
    home.reconcile(FEED, t("2026-12-11T15:00:00Z"), True, [])
    quiet = home.render("A-SHIP", ref)
    for hour in ("17", "19", "21"):
        home.poll(FEED, t(f"2026-12-11T{hour}:00:00Z"), False, reason="HTTP 503")
    assert home.render("A-SHIP", ref) == quiet


def test_restoring_the_feed_closes_the_incident_and_applies_the_catch_up_once(home):
    ref = _loaded(home)
    home.reconcile(FEED, t("2026-12-11T15:00:00Z"), True, [])
    for hour in ("17", "19", "21"):
        home.poll(FEED, t(f"2026-12-11T{hour}:00:00Z"), False, reason="HTTP 503")
    restored = home.poll(FEED, t("2026-12-12T13:00:00Z"), True, [evidence("eta_s1_jan4", "2026-12-12T13:00:00Z")])
    assert restored.restored is not None and restored.applied == 1
    assert "checkpoint 2026-12-11T15:00:00Z" in home.item(restored.restored).closure
    again = home.poll(FEED, t("2026-12-12T15:00:00Z"), True, [evidence("eta_s1_jan4", "2026-12-12T15:00:00Z")])
    assert again.applied == 0
    assert [n.kinds for n in home.notices_for("A-SHIP")].count(("eta_changed",)) == 1
    assert "ETA Jan. 4" in home.render("A-SHIP", ref)


def test_an_overdue_milestone_with_a_healthy_feed_is_an_operations_item_not_an_incident(home):
    _loaded(home)
    report = home.reconcile(FEED, t("2026-12-13T15:00:00Z"), True, [])
    assert len(report.opened) == 1
    item = home.item(report.opened[0])
    assert item.kind is WorkKind.MISSING_MILESTONE and item.owner == OWNER
    assert item.refs == (ORDER, "S2", "CBR-MODEL-02")
    assert home.open_items(WorkKind.FEED_INCIDENT) == []
    assert home.reconcile(FEED, t("2026-12-13T22:00:00Z"), True, []).opened == ()


def test_an_overdue_milestone_while_the_feed_fails_opens_no_operations_item(home):
    _loaded(home)
    home.reconcile(FEED, t("2026-12-13T05:00:00Z"), True, [])
    for hour in ("07", "09", "11"):
        home.poll(FEED, t(f"2026-12-13T{hour}:00:00Z"), False, reason="HTTP 503")
    report = home.reconcile(FEED, t("2026-12-13T15:00:00Z"), False, reason="HTTP 503")
    assert report.opened == ()
    assert home.open_items(WorkKind.MISSING_MILESTONE) == []
    assert len(home.open_items(WorkKind.FEED_INCIDENT)) == 1


def test_evidence_closes_the_operations_item_and_fulfils_the_promised_update(home):
    ref = _loaded(home)
    item_id = home.reconcile(FEED, t("2026-12-13T15:00:00Z"), True, []).opened[0]
    home.set_next_update(ref, "S2", t("2026-12-14T16:00:00Z"), t("2026-12-13T16:30:00Z"), OWNER)
    assert "next update by Dec. 14, 10 a.m. CT" in home.render("A-SHIP", ref)
    assert home.item(item_id).updates
    home.poll(FEED, t("2026-12-13T21:00:00Z"), True, [evidence(n, "2026-12-13T21:00:00Z") for n in ("load_s2", "eta_s2")])
    assert home.item(item_id).status == "closed" and "MODEL-EV-0008" in home.item(item_id).closure
    assert "next update" not in home.render("A-SHIP", ref)


def test_an_overdue_arrival_is_also_an_operations_item(home):
    _loaded(home)
    report = home.reconcile(FEED, t("2027-01-03T15:00:00Z"), True, [])
    reasons = [home.item(i).reason for i in report.opened]
    assert any(r.startswith("arrived expected by 2027-01-03T02:00:00Z") for r in reasons)


def test_paging_moves_the_checkpoint_only_after_every_page(home):
    ref = booked(home)
    pages = [
        [evidence("load_s1_a", "2026-12-10T13:00:00Z"), evidence("load_s1_b", "2026-12-10T13:00:00Z")],
        [evidence("eta_s1_jan2", "2026-12-10T13:00:00Z")],
    ]
    home.poll(FEED, t("2026-12-10T09:00:00Z"), True, [])
    with pytest.raises(PagingInterrupted):
        home.process_pages(FEED, pages, t("2026-12-10T13:00:00Z"), interrupt_after=1)
    assert home.feeds[FEED].checkpoint == t("2026-12-10T09:00:00Z")
    notices_after_page_one = len(home.notices)
    applied = home.process_pages(FEED, pages, t("2026-12-10T13:05:00Z"))
    assert applied == 1  # only the estimate was new; both loads were already applied once
    assert home.feeds[FEED].checkpoint == t("2026-12-10T13:05:00Z")
    shipment = home.store.get(ref).shipments["S1"]
    assert shipment.eta is not None and shipment.equipment_count(shipment.latest_milestone()) == 2
    assert len(home.notices) == notices_after_page_one  # the estimate arrived with "loaded": no extra notice


def test_reconciliation_republishes_a_drifted_customer_view(home):
    ref = _loaded(home)
    stale = home._published[ref]
    home.apply_evidence(evidence("eta_s1_jan4", "2026-12-12T13:00:00Z"))
    home._published[ref] = stale  # simulate a customer surface that missed an update
    report = home.reconcile(FEED, t("2026-12-12T15:00:00Z"), True, [])
    assert report.republished == 1
    assert "ETA Jan. 4" in home.render("A-SHIP", ref)


def test_a_restored_feed_starts_a_new_failure_window_for_the_next_outage(home):
    _loaded(home)
    for hour in ("17", "19", "21"):
        home.poll(FEED, t(f"2026-12-11T{hour}:00:00Z"), False, reason="HTTP 503")
    home.poll(FEED, t("2026-12-12T13:00:00Z"), True, [])
    assert home.feeds[FEED].first_failure_at is None
    assert home.poll(FEED, t("2026-12-12T15:00:00Z"), False, reason="HTTP 503").incident is None
    assert home.poll(FEED, t("2026-12-12T17:00:00Z"), False, reason="HTTP 503").incident is None
    assert home.open_items(WorkKind.FEED_INCIDENT) == []


def test_an_incident_lists_only_legs_that_are_still_open(home):
    ref = _loaded(home)
    home.confirm_delivery(ref, "S2", t("2026-12-11T10:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)")
    for hour in ("11", "13", "15"):
        home.poll(FEED, t(f"2026-12-11T{hour}:00:00Z"), False, reason="HTTP 503")
    incident = home.open_items(WorkKind.FEED_INCIDENT)[0]
    assert incident.refs == ("EO-MODEL-0241/S1 CBR-MODEL-01",)


def _outage(home):
    """Booked as in the model; the feed answered Dec. 10 at 13:00 UTC, then fails from 01:00 UTC on Dec. 11."""
    booked(home)
    home.poll(FEED, t("2026-12-10T13:00:00Z"), True, [])
    for hour in ("01", "03", "05"):
        home.poll(FEED, t(f"2026-12-11T{hour}:00:00Z"), False, reason="HTTP 503")
    return home.open_items(WorkKind.FEED_INCIDENT)[0]


def test_a_success_recorded_late_with_an_earlier_time_does_not_end_the_outage(home):
    incident = _outage(home)
    late = home.poll(FEED, t("2026-12-10T22:00:00Z"), True, [])
    assert late.restored is None and late.incident == incident.item_id
    assert incident.status == "open" and home.feeds[FEED].first_failure_at == t("2026-12-11T01:00:00Z")
    assert home.check_expected(FEED, t("2026-12-11T12:00:00Z")) == []  # IT owns the gap while the feed is down
    assert home.poll(FEED, t("2026-12-11T13:00:00Z"), True, []).restored == incident.item_id


def test_a_failure_recorded_late_with_an_earlier_time_does_not_backdate_the_window(home):
    _outage(home)
    home.poll(FEED, t("2026-12-11T12:00:00Z"), True, [])
    assert home.poll(FEED, t("2026-12-11T08:00:00Z"), False, reason="late report").incident is None
    assert home.feeds[FEED].first_failure_at is None
    assert home.poll(FEED, t("2026-12-11T12:10:00Z"), False, reason="HTTP 503").incident is None
    assert home.feeds[FEED].first_failure_at == t("2026-12-11T12:10:00Z")


def test_an_older_success_never_moves_the_last_success_back(home):
    booked(home)
    home.poll(FEED, t("2026-12-11T12:00:00Z"), True, [])
    home.poll(FEED, t("2026-12-11T09:00:00Z"), True, [evidence("eta_s1_jan2", "2026-12-11T09:00:00Z")])
    feed = home.feeds[FEED]
    assert feed.last_success_at == t("2026-12-11T12:00:00Z") and feed.checkpoint == t("2026-12-11T12:00:00Z")
    assert home.store.get(ORDER).shipments["S1"].eta is not None  # its events still apply, once


def test_a_failure_recorded_late_inside_an_outage_starts_the_window_at_its_own_time(home):
    booked(home)
    home.poll(FEED, t("2026-12-10T13:00:00Z"), True, [])
    assert home.poll(FEED, t("2026-12-11T03:00:00Z"), False, reason="HTTP 503").incident is None
    incident = home.poll(FEED, t("2026-12-10T23:00:00Z"), False, reason="reported late").incident
    assert incident is not None  # failing since Dec. 10, 23:00 UTC: four hours by the 03:00 failure


def test_paged_results_end_an_outage_like_a_poll(home):
    incident = _outage(home)
    home.process_pages(FEED, [[evidence("eta_s1_jan2", "2026-12-11T13:00:00Z")]], t("2026-12-11T13:00:00Z"))
    assert incident.status == "closed" and home.feeds[FEED].incident_id is None


def test_a_leg_removed_by_an_accepted_change_is_neither_in_an_incident_nor_checked(home):
    from dataclasses import replace

    from eoh.scenario import edi_receipt, po_facts

    ref = booked(home)
    facts = po_facts()
    proposal = home.receive(edi_receipt("2026-12-07T15:00:00Z", "ISA-000000190", replace(facts, lines=facts.lines[:1])))
    home.decide_amendment(ref, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    home.poll(FEED, t("2026-12-14T09:00:00Z"), True, [])
    assert [home.item(i).refs[1] for i in home.check_expected(FEED, t("2026-12-14T09:00:00Z"))] == ["S1"]
    for hour in ("11", "13", "15"):
        home.poll(FEED, t(f"2026-12-14T{hour}:00:00Z"), False, reason="HTTP 503")
    assert home.open_items(WorkKind.FEED_INCIDENT)[0].refs == ("EO-MODEL-0241/S1 CBR-MODEL-01",)


def test_a_shipment_without_a_booking_on_this_carrier_has_no_carrier_expectation(home):
    from conftest import accepted

    accepted(home)
    home.poll(FEED, t("2026-12-20T15:00:00Z"), True, [])
    assert home.check_expected(FEED, t("2026-12-20T15:00:00Z")) == []
