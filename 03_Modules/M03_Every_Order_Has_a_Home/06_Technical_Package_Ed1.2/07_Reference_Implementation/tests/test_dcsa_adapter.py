"""DCSA Track & Trace 2.2.0 events map to evidence, or are refused with a reason (A0-2.1, A0-2.4)."""

from __future__ import annotations

import json

import pytest
from conftest import HERE

from eoh.adapters.dcsa_tnt_220 import parse_time, to_evidence
from eoh.model import Classifier, EvidenceKind
from eoh.scenario import CARRIER, model_events, t

RECEIVED = t("2026-12-10T13:00:00Z")


@pytest.mark.parametrize(
    "name, kind, classifier, location, booking",
    [
        ("conf_s1", EvidenceKind.BOOKING_CONFIRMED, Classifier.ACTUAL, None, "CBR-MODEL-01"),
        ("load_s1_a", EvidenceKind.LOADED, Classifier.ACTUAL, "DEHAM", "CBR-MODEL-01"),
        ("eta_s1_jan2", EvidenceKind.ARRIVAL, Classifier.ESTIMATED, "USHOU", "CBR-MODEL-01"),
        ("arri_s2", EvidenceKind.ARRIVAL, Classifier.ACTUAL, "USHOU", "CBR-MODEL-02"),
        ("disc_s1_a", EvidenceKind.DISCHARGED, Classifier.ACTUAL, "USHOU", "CBR-MODEL-01"),
        ("gtot_s1_b", EvidenceKind.GATED_OUT, Classifier.ACTUAL, "USHOU", "CBR-MODEL-01"),
    ],
)
def test_model_events_map_to_the_expected_evidence(name, kind, classifier, location, booking):
    mapped = to_evidence(model_events()[name], CARRIER, RECEIVED)
    assert mapped.reason == "mapped"
    ev = mapped.evidence
    assert (ev.kind, ev.classifier, ev.location, ev.carrier_booking_ref) == (kind, classifier, location, booking)
    assert ev.received_at == RECEIVED and ev.source_format == "DCSA-TNT-2.2.0"


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"eventID": None}, "no eventID"),
        ({"eventClassifierCode": "XYZ"}, "unknown eventClassifierCode"),
        ({"equipmentEventTypeCode": "GTIN"}, "not a customer milestone"),
        ({"emptyIndicatorCode": "EMPTY"}, "not a customer milestone"),
        ({"documentReferences": []}, "no booking reference"),
    ],
)
def test_events_outside_the_pilot_profile_are_refused_with_a_reason(change, reason):
    event = dict(model_events()["load_s1_a"])
    event.update(change)
    mapped = to_evidence(event, CARRIER, RECEIVED)
    assert mapped.evidence is None and reason in mapped.reason


def test_a_shipment_event_other_than_a_booking_confirmation_is_not_a_milestone():
    event = dict(model_events()["conf_s1"], shipmentEventTypeCode="RECE")
    assert to_evidence(event, CARRIER, RECEIVED).evidence is None


def test_a_location_inside_the_location_object_is_read():
    event = dict(model_events()["arri_s1"])
    event["transportCall"] = {"location": {"UNLocationCode": "ushou"}}
    assert to_evidence(event, CARRIER, RECEIVED).evidence.location == "USHOU"


@pytest.mark.parametrize(
    "call, place, expected",
    [
        ({"transportCallID": "MODEL-TC-0001", "modeOfTransport": "VESSEL"}, {"UNLocationCode": "deham"}, "DEHAM"),
        ({"transportCallID": "MODEL-TC-0001", "modeOfTransport": "VESSEL", "UNLocationCode": "DEHAM"}, {"UNLocationCode": "DEHAM"}, "DEHAM"),
        ({"transportCallID": "MODEL-TC-0001", "modeOfTransport": "VESSEL", "UNLocationCode": "DEHAM"}, None, "DEHAM"),
    ],
    ids=["event-location-only", "both-agree", "transport-call-only"],
)
def test_the_locode_is_read_from_the_transport_call_or_the_event_location(call, place, expected):
    event = dict(model_events()["load_s1_a"], transportCall=call)
    if place is not None:
        event["eventLocation"] = place
    assert to_evidence(event, CARRIER, RECEIVED).evidence.location == expected


def test_a_transport_call_and_an_event_location_that_name_different_places_are_refused():
    event = dict(model_events()["gtot_s1_a"], eventLocation={"UNLocationCode": "USDAL"})
    mapped = to_evidence(event, CARRIER, RECEIVED)
    assert mapped.evidence is None and "different places" in mapped.reason


def test_times_need_an_offset_and_are_stored_in_utc():
    assert parse_time("2026-12-10T05:45:00-06:00", "x") == t("2026-12-10T11:45:00Z")
    with pytest.raises(ValueError):
        parse_time("2026-12-10T11:45:00", "x")
    with pytest.raises(ValueError):
        parse_time(None, "x")


def test_a_missing_creation_time_is_kept_as_missing_not_invented():
    event = dict(model_events()["eta_s1_jan2"])
    del event["eventCreatedDateTime"]
    assert to_evidence(event, CARRIER, RECEIVED).evidence.created_time is None


def test_the_published_fixture_file_matches_the_model_events():
    path = HERE.parent / "fixtures" / "dcsa_tnt_220_model_events.json"
    assert json.loads(path.read_text(encoding="utf-8")) == model_events()


def test_the_booking_reference_is_found_among_other_document_references():
    event = dict(model_events()["eta_s1_jan2"])
    event["documentReferences"] = [
        {"documentReferenceType": "TRD", "documentReferenceValue": "MODEL-BL-0001"},
        {"documentReferenceType": "BKG", "documentReferenceValue": "CBR-MODEL-01"},
    ]
    assert to_evidence(event, CARRIER, RECEIVED).evidence.carrier_booking_ref == "CBR-MODEL-01"


def test_an_event_type_outside_track_and_trace_2_2_0_is_refused():
    event = dict(model_events()["load_s1_a"], eventType="IOT")
    mapped = to_evidence(event, CARRIER, RECEIVED)
    assert mapped.evidence is None and "not a customer milestone" in mapped.reason
