"""The JSON Schema contracts accept what the model produces and reject what they must."""

from __future__ import annotations

import copy

import pytest
from jsonschema import Draft202012Validator

from eoh import contracts
from eoh.scenario import ORDER, build_home, edi_receipt, replay

CARRIER_PROFILE = {
    "contract": "carrier-profile.v1",
    "provider": "MODEL-CARRIER",
    "lane": "DEHAM-USHOU FCL",
    "enterprise": "MODEL-ENTERPRISE",
    "path": "direct-provider",
    "interface": {"name": "DCSA Track & Trace", "version": "2.2.0", "revision": "MODEL-profile-r1"},
    "booking_evidence": ["DCSA shipment event CONF/BKG"],
    "event_classes": ["shipment", "transport", "equipment"],
    "delivery_mode": "poll",
    "poll_minutes": 120,
    "overlap_minutes": 1440,
    "failure_window_minutes": 240,
    "reconciliation_times_local": ["09:00", "16:00"],
    "time_zone": "America/Chicago",
    "milestone_windows_hours": {"loaded": 12, "arrived": 12},
    "secret_reference": "vault:kinward/carriers/model-carrier",
    "approved_by": "PILOT-01 (MODEL)",
    "approved_at": "2026-12-01T15:00:00Z",
}


@pytest.fixture(scope="module")
def replayed():
    home = build_home()
    replay(home)
    return home


@pytest.mark.parametrize("name", contracts.NAMES)
def test_every_schema_is_a_valid_draft_2020_12_schema(name):
    Draft202012Validator.check_schema(contracts.load(name))


def test_the_model_order_record_satisfies_its_contract(replayed):
    assert contracts.errors("order.v1", contracts.order(replayed.store.get(ORDER))) == []


def test_every_receipt_satisfies_its_contract(replayed):
    for record in replayed.store.get(ORDER).receipts:
        assert contracts.errors("receipt.v1", contracts.receipt(record.receipt, record.disposition, ORDER)) == []


def test_every_piece_of_evidence_satisfies_its_contract(replayed):
    for ev, *_ in replayed.evidence_log:
        assert contracts.errors("carrier-evidence.v1", contracts.evidence(ev)) == []


def test_feed_health_and_work_items_satisfy_their_contracts(replayed):
    for feed in replayed.feeds.values():
        assert contracts.errors("feed-health.v1", contracts.feed(feed)) == []
    for item in replayed.items:
        assert contracts.errors("work-item.v1", contracts.work_item(item)) == []


@pytest.mark.parametrize("principal", ["A-SHIP", "A-BILL"])
def test_customer_views_satisfy_their_contract_and_carry_no_internal_fields(replayed, principal):
    view = replayed.view(principal, ORDER)
    data = contracts.customer_view(view, principal, replayed.render(principal, ORDER))
    assert contracts.errors("customer-view.v1", data) == []
    text = repr(data)
    for internal in ("HOU-OCN", "IT-INT", "FIN-AR", "draft", "WI-MODEL"):
        assert internal not in text


def test_a_removed_leg_a_pending_change_and_an_eta_in_review_satisfy_the_contracts():
    from dataclasses import replace

    from eoh.model import Classifier, Evidence, EvidenceKind
    from eoh.scenario import CARRIER, OWNER, STEPS, evidence, po_facts, t

    home = build_home()
    for step in STEPS[:7]:  # M01 to M07: received, visible, accepted, both legs booked
        step.run(home)
    facts = po_facts()
    one_line = replace(facts, lines=(replace(facts.lines[0], pickup="MODEL-PICKUP-DE-9"),))
    proposal = home.receive(edi_receipt("2026-12-07T15:00:00Z", "ISA-000000190", one_line))
    home.decide_amendment(ORDER, proposal.amendment_id, True, t("2026-12-07T19:00:00Z"), OWNER)
    home.apply_evidence(evidence("eta_s1_jan2", "2026-12-10T13:00:00Z"))
    home.apply_evidence(Evidence(CARRIER, "MODEL-EV-0960", EvidenceKind.ARRIVAL, Classifier.ESTIMATED, t("2027-01-03T10:00:00Z"),
                                 t("2026-12-10T11:45:00Z"), t("2026-12-10T13:30:00Z"), "CBR-MODEL-01", "USHOU"))
    record = contracts.order(home.store.get(ORDER))
    assert contracts.errors("order.v1", record) == []
    s1, s2 = record["shipments"]
    assert s1["booking"] == "change_pending" and s1["change_accepted_at"] == "2026-12-07T19:00:00Z" and s1["eta_in_review"]
    assert s2["cancelled_at"] == "2026-12-07T19:00:00Z"
    view = home.view("A-SHIP", ORDER)
    data = contracts.customer_view(view, "A-SHIP", home.render("A-SHIP", ORDER))
    assert contracts.errors("customer-view.v1", data) == []
    assert [s["ref"] for s in data["shipments"]] == ["S1"]
    assert data["shipments"][0]["change_pending"] is True


def test_an_unresolved_receipt_satisfies_its_contract():
    home = build_home()
    receipt = edi_receipt("2026-12-03T14:03:00Z")
    from dataclasses import replace

    unknown = replace(receipt, sender="ZZ:UNKNOWN")
    outcome = home.receive(unknown)
    assert contracts.errors("receipt.v1", contracts.receipt(unknown, outcome.disposition, None)) == []


def test_a_complete_carrier_profile_satisfies_its_contract():
    assert contracts.errors("carrier-profile.v1", dict(CARRIER_PROFILE)) == []


@pytest.mark.parametrize(
    "name, mutate",
    [
        ("work-item.v1", lambda d: d.update(opened_at="2026-12-11T21:00:00")),
        ("work-item.v1", lambda d: d.update(extra="not allowed")),
        ("work-item.v1", lambda d: d.update(kind="urgent")),
        ("work-item.v1", lambda d: d.update(refs=[])),
        ("carrier-evidence.v1", lambda d: d.update(location="Houston")),
        ("carrier-evidence.v1", lambda d: d.update(equipment_refs=["MDLU100001"])),
        ("carrier-evidence.v1", lambda d: d.update(classifier="ACTUAL")),
        ("feed-health.v1", lambda d: d.update(failure_window_minutes=0)),
    ],
)
def test_contracts_reject_what_they_must(replayed, name, mutate):
    source = {
        "work-item.v1": lambda: contracts.work_item(replayed.items[0]),
        "carrier-evidence.v1": lambda: contracts.evidence(replayed.evidence_log[2][0]),
        "feed-health.v1": lambda: contracts.feed(next(iter(replayed.feeds.values()))),
    }[name]()
    data = copy.deepcopy(source)
    mutate(data)
    assert contracts.errors(name, data) != []


@pytest.mark.parametrize(
    "record, valid",
    [
        ({"status": "OPEN"}, True),
        ({"status": "PASS", "actual_result": "ok", "environment": "Kinward Freight test Enterprise", "observed_at": "2026-12-15T16:00:00Z", "evidence_reference": "EV-1", "observer": "CW admin"}, True),
        ({"status": "PASS", "actual_result": "ok", "environment": "MODEL replay", "observed_at": "2026-12-15T16:00:00Z", "evidence_reference": "EV-1", "observer": "CW admin"}, False),
        ({"status": "PASS", "actual_result": "ok", "environment": "Kinward Freight test Enterprise", "observed_at": None, "evidence_reference": "EV-1", "observer": "CW admin"}, False),
        ({"status": "FAIL", "actual_result": "", "evidence_reference": "EV-2"}, False),
    ],
)
def test_an_acceptance_record_passes_only_with_a_dated_observation_outside_the_model(record, valid):
    base = {
        "contract": "acceptance-record.v1",
        "case": "A0-1.2",
        "gate": "A0",
        "must_pass": True,
        "status": "OPEN",
        "actual_result": "",
        "environment": "",
        "observed_at": None,
        "evidence_reference": "",
        "observer": "",
    }
    base.update(record)
    assert (contracts.errors("acceptance-record.v1", base) == []) is valid


def test_a_secret_value_cannot_take_the_place_of_a_secret_reference():
    data = dict(CARRIER_PROFILE)
    data["secret_reference"] = "sk_live_123"
    assert contracts.errors("carrier-profile.v1", data) != []
