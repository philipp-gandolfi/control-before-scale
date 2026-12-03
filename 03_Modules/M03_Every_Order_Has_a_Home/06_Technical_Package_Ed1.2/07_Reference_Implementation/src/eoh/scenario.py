"""MODEL world and the model order EO-MODEL-0241, step by step.

Every company, person, reference, container and time here is invented. Domains use the
reserved .example suffix. The steps match 05_Working_Files/MODEL_Order_Trace.csv row for row;
tests/test_model_trace.py replays them and compares every customer view with that file.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from .adapters.dcsa_tnt_220 import to_evidence
from .model import (
    Channel,
    Evidence,
    Facts,
    FeedScope,
    OrderLine,
    Principal,
    QuoteEdition,
    Receipt,
    Role,
    WorkKind,
)
from .quotes import QuoteBook
from .service import Assignee, Directory, HomeConfig, OrderHome, Routing

ORDER = "EO-MODEL-0241"
CARRIER = "MODEL-CARRIER"
FEED = "MODEL-CARRIER-TNT"
OWNER = "HOU-OCN-01 (MODEL)"
DEPUTY = "HOU-OCN-02 (MODEL)"
FINANCE = "FIN-AR-01 (MODEL)"
CONTAINERS = {"S1": ("MDLU1000014", "MDLU1000020"), "S2": ("MDLU1000035",)}

OPERATIONAL = frozenset(
    {
        "received",
        "in_clarification",
        "clarification_resolved",
        "accepted",
        "change_decided",
        "booked",
        "loaded",
        "eta_changed",
        "update_promised",
        "arrived",
        "delivered",
        "pod",
    }
)


def t(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def principals() -> dict[str, Principal]:
    return {
        "A-SHIP": Principal("A-SHIP", "MODEL-ORG-A", frozenset({Role.SHIPPING}), OPERATIONAL),
        "A-BILL": Principal("A-BILL", "MODEL-ORG-A", frozenset({Role.BILLING}), frozenset({"invoice"})),
        "B-SHIP": Principal("B-SHIP", "MODEL-ORG-B", frozenset({Role.SHIPPING}), OPERATIONAL),
    }


def routing() -> Routing:
    return Routing(
        intake=Assignee("branch intake lead", "HOU-INT-01 (MODEL)", "HOU-INT-02 (MODEL)"),
        data_steward=Assignee("data steward", "MDM-01 (MODEL)", "MDM-02 (MODEL)"),
        integration=Assignee("IT integration owner", "IT-INT-01 (MODEL)", "IT-INT-02 (MODEL)"),
        finance=Assignee("Finance release owner", FINANCE, "FIN-AR-02 (MODEL)"),
        pilot=Assignee("pilot owner", "PILOT-01 (MODEL)", "PILOT-02 (MODEL)"),
        due={
            WorkKind.INTAKE: timedelta(hours=2),
            WorkKind.MASTER_DATA: timedelta(hours=8),
            WorkKind.AMENDMENT: timedelta(hours=4),
            WorkKind.MISSING_MILESTONE: timedelta(hours=4),
            WorkKind.EVIDENCE_REVIEW: timedelta(hours=4),
            WorkKind.FEED_INCIDENT: timedelta(hours=2),
            WorkKind.INVOICE: timedelta(hours=8),
            WorkKind.PUBLICATION_HOLD: timedelta(hours=2),
        },
    )


def quote_book() -> QuoteBook:
    return QuoteBook(
        [
            QuoteEdition("Q-MODEL-1044", 1, "MODEL-ORG-A", "superseded", date(2026, 12, 31)),
            QuoteEdition("Q-MODEL-1044", 2, "MODEL-ORG-A", "accepted", date(2026, 12, 31)),
            QuoteEdition("Q-MODEL-2001", 1, "MODEL-ORG-B", "accepted", date(2026, 12, 31)),
            QuoteEdition("Q-MODEL-0990", 1, "MODEL-ORG-A", "accepted", date(2026, 11, 30)),
        ]
    )


def build_home() -> OrderHome:
    home = OrderHome(
        HomeConfig(),
        Directory(
            principals=principals(),
            edi_partners={"ZZ:ALDERREACH": "MODEL-ORG-A", "ZZ:BIRCHLANE": "MODEL-ORG-B"},
            email_senders={"orders@alder-reach.example": "MODEL-ORG-A", "orders@birch-lane.example": "MODEL-ORG-B"},
        ),
        quote_book(),
        routing(),
    )
    home.add_feed(FeedScope(FEED, CARRIER, failure_window=timedelta(hours=4)))
    return home


def po_facts(line2_ready: date = date(2026, 12, 9), edition: int = 2) -> Facts:
    """PO-MODEL-4711: three 40-foot high cubes, Hamburg to a door in Houston, in two pickup lines."""
    return Facts(
        quote_id="Q-MODEL-1044",
        quote_edition=edition,
        origin="DEHAM",
        destination="USHOU",
        delivery_to="MODEL-DOOR-HOU-77",
        lines=(
            OrderLine(1, 2, "40HC", date(2026, 12, 7), "MODEL-PICKUP-DE-1"),
            OrderLine(2, 1, "40HC", line2_ready, "MODEL-PICKUP-DE-2"),
        ),
    )


def edi_receipt(at: str, key: str = "ISA-000000101", facts: Facts | None = None) -> Receipt:
    return Receipt(Channel.EDI, key, t(at), "ZZ:ALDERREACH", "PO-MODEL-4711", facts or po_facts())


def email_receipt(at: str, key: str = "<po-4711.20261203.0811@alder-reach.example>", facts: Facts | None = None) -> Receipt:
    return Receipt(Channel.EMAIL, key, t(at), "orders@alder-reach.example", "po-model-4711", facts or po_facts())


# ---------------------------------------------------------------------- DCSA-shaped MODEL events


def _shipment_event(event_id: str, booking: str, when: str, created: str) -> dict[str, Any]:
    return {
        "eventID": event_id,
        "eventType": "SHIPMENT",
        "eventClassifierCode": "ACT",
        "eventDateTime": when,
        "eventCreatedDateTime": created,
        "shipmentEventTypeCode": "CONF",
        "documentTypeCode": "BKG",
        "documentID": booking,
    }


def _transport_event(event_id: str, code: str, classifier: str, booking: str, place: str, when: str, created: str) -> dict[str, Any]:
    return {
        "eventID": event_id,
        "eventType": "TRANSPORT",
        "eventClassifierCode": classifier,
        "eventDateTime": when,
        "eventCreatedDateTime": created,
        "transportEventTypeCode": code,
        "transportCall": {"UNLocationCode": place, "facilityTypeCode": "POTE", "modeOfTransport": "VESSEL"},
        "documentReferences": [{"documentReferenceType": "BKG", "documentReferenceValue": booking}],
    }


def _equipment_event(event_id: str, code: str, booking: str, container: str, place: str, when: str, created: str) -> dict[str, Any]:
    return {
        "eventID": event_id,
        "eventType": "EQUIPMENT",
        "eventClassifierCode": "ACT",
        "eventDateTime": when,
        "eventCreatedDateTime": created,
        "equipmentEventTypeCode": code,
        "equipmentReference": container,
        "emptyIndicatorCode": "LADEN",
        "transportCall": {"UNLocationCode": place, "facilityTypeCode": "POTE", "modeOfTransport": "VESSEL"},
        "documentReferences": [{"documentReferenceType": "BKG", "documentReferenceValue": booking}],
    }


def model_events() -> dict[str, dict[str, Any]]:
    s1, s2 = CONTAINERS["S1"], CONTAINERS["S2"]
    return {
        "conf_s1": _shipment_event("MODEL-EV-0001", "CBR-MODEL-01", "2026-12-03T21:39:00Z", "2026-12-03T21:39:00Z"),
        "conf_s2": _shipment_event("MODEL-EV-0002", "CBR-MODEL-02", "2026-12-04T16:14:00Z", "2026-12-04T16:14:00Z"),
        "load_s1_a": _equipment_event("MODEL-EV-0003", "LOAD", "CBR-MODEL-01", s1[0], "DEHAM", "2026-12-10T11:30:00Z", "2026-12-10T11:45:00Z"),
        "load_s1_b": _equipment_event("MODEL-EV-0004", "LOAD", "CBR-MODEL-01", s1[1], "DEHAM", "2026-12-10T11:38:00Z", "2026-12-10T11:45:00Z"),
        "eta_s1_jan2": _transport_event("MODEL-EV-0005", "ARRI", "EST", "CBR-MODEL-01", "USHOU", "2027-01-02T14:00:00Z", "2026-12-10T11:45:00Z"),
        "eta_s1_jan4": _transport_event("MODEL-EV-0006", "ARRI", "EST", "CBR-MODEL-01", "USHOU", "2027-01-04T14:00:00Z", "2026-12-12T12:50:00Z"),
        "eta_s1_late": _transport_event("MODEL-EV-0007", "ARRI", "EST", "CBR-MODEL-01", "USHOU", "2027-01-02T14:00:00Z", "2026-12-11T18:30:00Z"),
        "load_s2": _equipment_event("MODEL-EV-0008", "LOAD", "CBR-MODEL-02", s2[0], "DEHAM", "2026-12-13T19:40:00Z", "2026-12-13T20:05:00Z"),
        "eta_s2": _transport_event("MODEL-EV-0009", "ARRI", "EST", "CBR-MODEL-02", "USHOU", "2027-01-05T16:00:00Z", "2026-12-13T20:05:00Z"),
        "arri_s1": _transport_event("MODEL-EV-0010", "ARRI", "ACT", "CBR-MODEL-01", "USHOU", "2027-01-04T18:40:00Z", "2027-01-04T18:45:00Z"),
        "disc_s1_a": _equipment_event("MODEL-EV-0011", "DISC", "CBR-MODEL-01", s1[0], "USHOU", "2027-01-05T14:10:00Z", "2027-01-05T14:15:00Z"),
        "disc_s1_b": _equipment_event("MODEL-EV-0012", "DISC", "CBR-MODEL-01", s1[1], "USHOU", "2027-01-05T14:25:00Z", "2027-01-05T14:30:00Z"),
        "gtot_s1_a": _equipment_event("MODEL-EV-0013", "GTOT", "CBR-MODEL-01", s1[0], "USHOU", "2027-01-05T16:20:00Z", "2027-01-05T16:25:00Z"),
        "gtot_s1_b": _equipment_event("MODEL-EV-0014", "GTOT", "CBR-MODEL-01", s1[1], "USHOU", "2027-01-05T16:35:00Z", "2027-01-05T16:40:00Z"),
        "arri_s2": _transport_event("MODEL-EV-0015", "ARRI", "ACT", "CBR-MODEL-02", "USHOU", "2027-01-05T21:30:00Z", "2027-01-05T21:35:00Z"),
    }


def evidence(name: str, received: str) -> Evidence:
    mapped = to_evidence(model_events()[name], CARRIER, t(received))
    assert mapped.evidence is not None, mapped.reason
    return mapped.evidence


# ---------------------------------------------------------------------- the steps


@dataclass(frozen=True)
class Step:
    step_id: str
    at: str
    scope: str
    event: str
    kinward: str
    case: str
    run: Callable[[OrderHome], Any]
    opened: tuple[str, ...] = ()
    closed: tuple[str, ...] = ()
    extra: dict[str, Any] = field(default_factory=dict)


def _decision(accept: bool) -> Callable[[OrderHome], Any]:
    def run(home: OrderHome) -> None:
        amendment = home.store.get(ORDER).amendments[-1].amendment_id
        home.decide_amendment(
            ORDER, amendment, accept, t("2026-12-07T19:00:00Z"), OWNER, "new ready date misses the S2 vessel cutoff of Dec. 11"
        )

    return run


STEPS: tuple[Step, ...] = (
    Step(
        "M01",
        "2026-12-03T14:03:00Z",
        "Order",
        "Purchase order PO-MODEL-4711 arrives by EDI against quote Q-MODEL-1044, edition 2: three containers, Hamburg to a Houston door, in two pickup lines",
        "Saved as EO-MODEL-0241 with channel, interchange control number ISA-000000101 and receipt time. Provisional owner: branch intake lead HOU-INT-01",
        "A0-1.1",
        lambda home: home.receive(edi_receipt("2026-12-03T14:03:00Z")),
    ),
    Step(
        "M02",
        "2026-12-03T14:08:00Z",
        "Order",
        "The approved view reads the saved order back for the Org A shipping contact",
        "Reference, account and receipt time read back before any carrier confirmation. Time to visible receipt: 5 minutes. One receipt notice",
        "A0-1.2",
        lambda home: home.confirm_readback(ORDER, t("2026-12-03T14:08:00Z")),
    ),
    Step(
        "M03",
        "2026-12-03T14:11:00Z",
        "Order",
        "A colleague emails the same order",
        "Second receipt attached to EO-MODEL-0241 under the same organization and order ID. No second order and no second receipt notice",
        "A0-1.3; R01",
        lambda home: home.receive(email_receipt("2026-12-03T14:11:00Z")),
    ),
    Step(
        "M04",
        "2026-12-03T15:10:00Z",
        "Order",
        "The desk accepts the order against the accepted quote edition",
        "HOU-OCN-01 accepts against Q-MODEL-1044 edition 2 and owns the order, deputy HOU-OCN-02. S1 carries line 1 (two containers), S2 line 2 (one container)",
        "A0-1.4; A0-1.5",
        lambda home: home.accept(ORDER, t("2026-12-03T15:10:00Z"), OWNER, OWNER, DEPUTY),
    ),
    Step(
        "M05",
        "2026-12-03T15:40:00Z",
        "S1, S2",
        "The desk requests carrier bookings: S1 on vessel A (planned departure Dec. 10), S2 on vessel B (planned departure Dec. 12)",
        "CBR-MODEL-01 bound to S1 and CBR-MODEL-02 bound to S2, each to its Hamburg-Houston leg",
        "A0-2.2",
        lambda home: (
            home.request_booking(ORDER, "S1", CARRIER, "CBR-MODEL-01", t("2026-12-10T20:00:00Z"), t("2026-12-03T15:40:00Z"), OWNER),
            home.request_booking(ORDER, "S2", CARRIER, "CBR-MODEL-02", t("2026-12-12T18:00:00Z"), t("2026-12-03T15:40:00Z"), OWNER),
        ),
    ),
    Step(
        "M06",
        "2026-12-03T21:40:00Z",
        "S1",
        "The carrier confirms booking CBR-MODEL-01 (DCSA shipment event CONF, document type BKG)",
        "Confirmation applied to S1 only, with source event ID, event time and receipt time",
        "A0-2.3",
        lambda home: home.apply_evidence(evidence("conf_s1", "2026-12-03T21:40:00Z")),
    ),
    Step(
        "M07",
        "2026-12-04T16:15:00Z",
        "S2",
        "The carrier confirms booking CBR-MODEL-02",
        "Confirmation applied to S2. Both bookings stay at the shipment level under the same order",
        "A0-2.3",
        lambda home: home.apply_evidence(evidence("conf_s2", "2026-12-04T16:15:00Z")),
    ),
    Step(
        "M08",
        "2026-12-07T15:00:00Z",
        "Order",
        "The customer's EDI change message moves the S2 ready date from Dec. 9 to Dec. 13",
        "Change EO-MODEL-0241-A1 recorded on the same order. Edition 2 terms stay in effect. One work item to HOU-OCN-01",
        "R01",
        lambda home: home.receive(edi_receipt("2026-12-07T15:00:00Z", "ISA-000000177", po_facts(date(2026, 12, 13)))),
        opened=("amendment",),
    ),
    Step(
        "M09",
        "2026-12-07T19:00:00Z",
        "Order",
        "The desk declines the change: the new date misses the S2 vessel cutoff of Dec. 11",
        "Decision and reason recorded on the order; work item closed. The accepted ready date holds. One notice to the customer",
        "R01",
        _decision(False),
        closed=("amendment",),
    ),
    Step(
        "M10",
        "2026-12-10T13:00:00Z",
        "S1",
        "A scheduled poll returns two load events for S1 at Hamburg and an arrival estimate of Jan. 2",
        "Two equipment events (one per container) and one estimate applied to S1, each with source, event time, creation time and receipt time",
        "A0-2.4",
        lambda home: home.poll(
            FEED,
            t("2026-12-10T13:00:00Z"),
            True,
            [evidence(n, "2026-12-10T13:00:00Z") for n in ("load_s1_a", "load_s1_b", "eta_s1_jan2")],
        ),
    ),
    Step(
        "M11",
        "2026-12-11T15:00:00Z",
        "Carrier feed",
        "Reconciliation (9 a.m. CT): the carrier answers with a valid response and no new events",
        "Successful retrieval recorded for the scope. Nothing else changes. S2 loading is not due yet",
        "A0-2.5; R03",
        lambda home: home.reconcile(FEED, t("2026-12-11T15:00:00Z"), True, []),
    ),
    Step(
        "M12",
        "2026-12-11T17:00:00Z",
        "Carrier feed",
        "A scheduled poll fails (HTTP 503)",
        "Failed attempt and reason recorded; retry under the agreed policy. The 4-hour failure window (MODEL) starts",
        "A0-2.6; R03",
        lambda home: home.poll(FEED, t("2026-12-11T17:00:00Z"), False, reason="HTTP 503"),
    ),
    Step(
        "M13",
        "2026-12-11T19:00:00Z",
        "Carrier feed",
        "The next poll fails",
        "Second failure inside the window. No incident",
        "A0-2.6",
        lambda home: home.poll(FEED, t("2026-12-11T19:00:00Z"), False, reason="HTTP 503"),
    ),
    Step(
        "M14",
        "2026-12-11T21:00:00Z",
        "Carrier feed",
        "The poll fails again; the failure window is reached",
        "One IT incident to IT-INT-01, backup IT-INT-02, listing EO-MODEL-0241/S1 CBR-MODEL-01 and EO-MODEL-0241/S2 CBR-MODEL-02",
        "A0-2.6; R03",
        lambda home: home.poll(FEED, t("2026-12-11T21:00:00Z"), False, reason="timeout"),
        opened=("feed_incident",),
    ),
    Step(
        "M15",
        "2026-12-11T22:00:00Z",
        "Carrier feed",
        "Reconciliation (4 p.m. CT) fails",
        "The same incident is updated. No second incident. The shipment owner keeps any promised customer update",
        "A0-2.6; R03",
        lambda home: home.reconcile(FEED, t("2026-12-11T22:00:00Z"), False, reason="timeout"),
    ),
    Step(
        "M16",
        "2026-12-12T13:00:00Z",
        "S1",
        "Retrieval is restored; the read from the saved checkpoint returns a revised S1 estimate of Jan. 4",
        "Revised estimate applied once. Incident closed with the restore time and the checkpoint read. One ETA notice",
        "R04",
        lambda home: home.poll(FEED, t("2026-12-12T13:00:00Z"), True, [evidence("eta_s1_jan4", "2026-12-12T13:00:00Z")]),
        closed=("feed_incident",),
    ),
    Step(
        "M17",
        "2026-12-12T15:00:00Z",
        "S1",
        "Reconciliation (9 a.m. CT): the overlap read returns a Jan. 2 estimate the carrier created on Dec. 11 and published late",
        "Older estimate kept in the history by its creation time. Jan. 4 stays in effect. No notice",
        "R04",
        lambda home: home.reconcile(FEED, t("2026-12-12T15:00:00Z"), True, [evidence("eta_s1_late", "2026-12-12T15:00:00Z")]),
    ),
    Step(
        "M18",
        "2026-12-13T15:00:00Z",
        "S2",
        "Reconciliation (9 a.m. CT): the feed answers, but S2 loading is overdue (expected by planned departure plus 12 hours)",
        "One Operations item to HOU-OCN-01, deputy HOU-OCN-02, due in 4 hours (MODEL). No IT incident. The customer keeps the last verified status",
        "A0-2.7; R03",
        lambda home: home.reconcile(FEED, t("2026-12-13T15:00:00Z"), True, []),
        opened=("missing_milestone",),
    ),
    Step(
        "M19",
        "2026-12-13T16:30:00Z",
        "S2",
        "The owner checks with the carrier: vessel B is delayed",
        "Disposition recorded on the item. Next customer update set for Dec. 14, 10 a.m. CT. One notice",
        "A0-2.7",
        lambda home: home.set_next_update(ORDER, "S2", t("2026-12-14T16:00:00Z"), t("2026-12-13T16:30:00Z"), OWNER),
    ),
    Step(
        "M20",
        "2026-12-13T21:00:00Z",
        "S2",
        "A poll returns the S2 load event and an arrival estimate of Jan. 5",
        "Evidence applied; the Operations item closes with the event as closure evidence; the promised update is fulfilled",
        "R03",
        lambda home: home.poll(
            FEED, t("2026-12-13T21:00:00Z"), True, [evidence(n, "2026-12-13T21:00:00Z") for n in ("load_s2", "eta_s2")]
        ),
        closed=("missing_milestone",),
    ),
    Step(
        "M21",
        "2027-01-04T19:00:00Z",
        "S1",
        "A poll returns the actual arrival of vessel A at Houston for S1",
        "Actual arrival applied to the S1 leg. Delivery stays open",
        "R06",
        lambda home: home.poll(FEED, t("2027-01-04T19:00:00Z"), True, [evidence("arri_s1", "2027-01-04T19:00:00Z")]),
    ),
    Step(
        "M22",
        "2027-01-05T17:00:00Z",
        "S1",
        "A poll returns discharge and full gate-out at Houston for both S1 containers",
        "Equipment events applied per container. Discharge and gate-out never count as delivery",
        "R06",
        lambda home: home.poll(
            FEED,
            t("2027-01-05T17:00:00Z"),
            True,
            [evidence(n, "2027-01-05T17:00:00Z") for n in ("disc_s1_a", "disc_s1_b", "gtot_s1_a", "gtot_s1_b")],
        ),
    ),
    Step(
        "M23",
        "2027-01-05T23:00:00Z",
        "S2",
        "A poll returns the actual arrival of vessel B at Houston for S2",
        "Actual arrival applied to the S2 leg",
        "R06",
        lambda home: home.poll(FEED, t("2027-01-05T23:00:00Z"), True, [evidence("arri_s2", "2027-01-05T23:00:00Z")]),
    ),
    Step(
        "M24",
        "2027-01-06T18:00:00Z",
        "S1",
        "Destination Operations confirms the S1 delivery at the customer's door",
        "Authorized last-mile confirmation changes S1 to delivered. The proof of delivery is on file and not yet released",
        "A0-1.8; R06",
        lambda home: home.confirm_delivery(
            ORDER, "S1", t("2027-01-06T18:00:00Z"), "destination_operations", "HOU-DEL-01 (MODEL)", "POD-MODEL-0241-S1"
        ),
    ),
    Step(
        "M25",
        "2027-01-07T16:00:00Z",
        "S1",
        "The S1 proof of delivery is released",
        "Release and access check logged",
        "R06",
        lambda home: home.release_pod(ORDER, "S1", t("2027-01-07T16:00:00Z"), "HOU-DEL-01 (MODEL)"),
    ),
    Step(
        "M26",
        "2027-01-08T14:00:00Z",
        "S2",
        "Destination Operations confirms the S2 delivery and releases its proof of delivery",
        "The order shows delivered only after both shipments have their own confirmation",
        "R06",
        lambda home: home.confirm_delivery(
            ORDER,
            "S2",
            t("2027-01-08T14:00:00Z"),
            "destination_operations",
            "HOU-DEL-01 (MODEL)",
            "POD-MODEL-0241-S2",
            release_pod=True,
        ),
    ),
    Step(
        "M27",
        "2027-01-08T15:00:00Z",
        "Billing",
        "Finance drafts invoice INV-MODEL-0241-1",
        "Draft stays internal. No customer role sees it",
        "A0-1.7; R05",
        lambda home: home.draft_invoice(ORDER, "INV-MODEL-0241-1", t("2027-01-08T15:00:00Z"), FINANCE),
    ),
    Step(
        "M28",
        "2027-01-08T16:00:00Z",
        "Billing",
        "Finance releases the invoice",
        "Version and order relationship confirmed. Only the billing contact sees it and gets a notice; the shipping contact does not; Org B receives nothing",
        "A0-1.7; R05",
        lambda home: home.release_invoice(ORDER, "INV-MODEL-0241-1", t("2027-01-08T16:00:00Z"), FINANCE),
    ),
)


@dataclass(frozen=True)
class StepResult:
    step: Step
    views: dict[str, str]
    notices: tuple[str, ...]
    opened: tuple[str, ...]
    closed: tuple[str, ...]


def _view_text(home: OrderHome, principal_id: str) -> str:
    rendered = home.render(principal_id, ORDER)
    if rendered is not None:
        return rendered
    principal = home.directory.principals[principal_id]
    order = home.store.maybe(ORDER)
    if order is not None and order.org_id == principal.org_id:
        return "Not yet visible"
    return "No view"


NOTICE_LABELS = {
    "received": "received",
    "in_clarification": "in clarification",
    "clarification_resolved": "clarification resolved",
    "accepted": "accepted",
    "change_decided": "change decided",
    "booked": "booked",
    "loaded": "loaded",
    "eta_changed": "ETA changed",
    "update_promised": "next update promised",
    "arrived": "arrived",
    "delivered": "delivered",
    "pod": "POD available",
    "invoice": "invoice available",
}


def notice_label(notice: Any) -> str:
    subject = "" if notice.subject == "order" else f" ({notice.subject})"
    kinds = ", ".join(NOTICE_LABELS[k] for k in notice.kinds)
    return f"{notice.principal_id}: {kinds}{subject}"


def replay(home: OrderHome | None = None) -> list[StepResult]:
    home = home or build_home()
    results = []
    for step in STEPS:
        before_notices = len(home.notices)
        before = {i.item_id: i.status for i in home.items}
        step.run(home)
        opened = tuple(i.kind.value for i in home.items if i.item_id not in before)
        closed = tuple(
            i.kind.value for i in home.items if before.get(i.item_id) == "open" and i.status == "closed"
        )
        results.append(
            StepResult(
                step=step,
                views={p: _view_text(home, p) for p in ("A-SHIP", "A-BILL", "B-SHIP")},
                notices=tuple(notice_label(n) for n in home.notices[before_notices:]),
                opened=opened,
                closed=closed,
            )
        )
    return results
