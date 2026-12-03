"""Shipments, legs, partner evidence and feed health.

A partner event is an observation until it matches the shipment, the leg, the
equipment, the place and the time. Only a verified event writes a milestone,
and only a verified milestone becomes a customer fact. A late shipment on a
working feed is Operations work; a dead feed is an IT incident that names the
affected shipments.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import canon
from .timefmt import parse_utc


@dataclass(frozen=True)
class Leg:
    id: str
    mode: str
    origin: str
    destination: str
    partner: str
    cutoff: datetime | None


@dataclass
class Milestone:
    name: str
    actual: datetime
    evidence: str
    source: str
    published: bool


@dataclass(frozen=True)
class PartnerEvent:
    source: str
    kind: str
    refs: dict
    container: str
    leg: str | None
    location: str
    actual: datetime
    received: datetime
    channel: str

    @property
    def evidence_id(self) -> str:
        return "|".join([self.source, self.kind, self.container,
                         self.actual.strftime("%Y%m%dT%H%MZ")])


@dataclass(frozen=True)
class Verdict:
    status: str
    reasons: tuple
    milestone: str | None


@dataclass
class Shipment:
    id: str
    order_id: str
    customer: str
    container: str
    booking: str
    legs: dict
    desk: str
    owner: str
    deputy: str | None
    order_accepted: bool = True
    interim: bool = False
    milestones: dict = field(default_factory=dict)
    history: list = field(default_factory=list)
    pod_state: str = "NONE"
    customs_state: str = "NONE"
    booked: bool = False

    def __post_init__(self):
        self.history.append(("OWNER", self.owner, self.desk))
        if self.deputy:
            self.history.append(("DEPUTY", self.deputy, self.desk))

    def set_owner(self, owner: str, deputy: str | None, desk: str, interim: bool = False) -> None:
        """Move the Shipment Owner mandate; the trail keeps every holder."""
        self.owner, self.deputy, self.desk, self.interim = owner, deputy, desk, interim
        self.history.append(("INTERIM" if interim else "OWNER", owner, desk))
        if deputy:
            self.history.append(("DEPUTY", deputy, desk))

    def operators(self) -> set:
        """Everyone who has held the file as owner, interim owner or deputy."""
        return {person for _, person, _ in self.history}

    def verified_fact(self) -> str:
        """What the customer may be told as fact: the latest verified milestone and any customs state."""
        name, _ = self.last_verified()
        if self.customs_state != "NONE":
            return f"{name}|CUSTOMS_{self.customs_state}"
        return name

    def last_verified(self) -> tuple:
        """The latest verified milestone as (name, actual), or the booking state."""
        if self.milestones:
            latest = max(self.milestones.values(), key=lambda m: m.actual)
            return latest.name, latest.actual
        return ("BOOKED" if self.booked else "ACCEPTED"), None


def shipment_from_canon(owner: str, deputy: str | None, desk: str) -> Shipment:
    """Open the MODEL shipment with its three legs."""
    case = canon.load("case")
    legs = {}
    for raw in case["legs"]:
        legs[raw["id"]] = Leg(raw["id"], raw["mode"], raw["from"], raw["to"], raw["partner"],
                              parse_utc(raw["cutoff"]) if raw.get("cutoff") else None)
    return Shipment(case["shipment_id"], case["order_id"], case["customer"]["id"],
                    case["container"], case["booking"], legs, desk, owner, deputy)


def event_from_canon(step_id: str) -> PartnerEvent:
    raw = canon.load("events")["events"][step_id]
    return PartnerEvent(raw["source"], raw["kind"], dict(raw["refs"]), raw["container"], raw["leg"],
                        raw["location"], parse_utc(raw["actual"]), parse_utc(raw["received"]),
                        raw["channel"])


def rules_from_canon() -> dict:
    return canon.load("events")["event_rules"]


def verify(shipment: Shipment, event: PartnerEvent, rules: dict) -> Verdict:
    """Match a partner event to the shipment, or say why it does not match."""
    if event.kind not in rules["leg_by_kind"]:
        return Verdict("QUARANTINED", ("UNKNOWN_KIND",), None)
    reasons = []
    named_shipment, named_booking = event.refs.get("shipment"), event.refs.get("booking")
    if named_shipment is None and named_booking is None:
        reasons.append("SHIPMENT_REF_MISMATCH")
    elif named_shipment is not None and named_shipment != shipment.id:
        reasons.append("SHIPMENT_REF_MISMATCH")
    if named_booking is not None and named_booking != shipment.booking:
        reasons.append("BOOKING_MISMATCH")
    if event.container != shipment.container:
        reasons.append("CONTAINER_MISMATCH")
    leg = shipment.legs[rules["leg_by_kind"][event.kind]]
    if event.leg is not None and event.leg != leg.id:
        reasons.append("LEG_MISMATCH")
    expected_source = rules["source_by_kind"][event.kind]
    if event.source != (leg.partner if expected_source == "leg_partner" else expected_source):
        reasons.append("SOURCE_NOT_ASSIGNED")
    side = rules["location_by_kind"][event.kind]
    if event.location != (leg.origin if side == "from" else leg.destination):
        reasons.append("LOCATION_MISMATCH")
    if event.actual > event.received:
        reasons.append("ACTUAL_AFTER_RECEIPT")
    milestone = rules["milestone_by_kind"][event.kind]
    required = rules["requires"][event.kind]
    if required:
        before = shipment.milestones.get(rules["milestone_by_kind"][required])
        if before is None or event.actual < before.actual:
            reasons.append("OUT_OF_ORDER")
    existing = shipment.milestones.get(milestone)
    if existing is not None and not reasons:
        if existing.actual == event.actual and existing.source == event.source:
            return Verdict("DUPLICATE", (), milestone)
        reasons.append("CONFLICTS_WITH_VERIFIED")
    if reasons:
        return Verdict("QUARANTINED", tuple(reasons), None)
    return Verdict("VERIFIED", (), milestone)


def apply(shipment: Shipment, event: PartnerEvent, verdict: Verdict) -> Milestone | None:
    """Write a verified milestone. Anything else changes nothing on the shipment."""
    if verdict.status != "VERIFIED":
        return None
    milestone = Milestone(verdict.milestone, event.actual, event.evidence_id, event.source, True)
    shipment.milestones[verdict.milestone] = milestone
    return milestone


@dataclass
class Feed:
    id: str
    last_heartbeat: datetime
    in_error: bool = False

    def healthy(self, now: datetime, silence_minutes: int) -> bool:
        return not self.in_error and now - self.last_heartbeat <= timedelta(minutes=silence_minutes)


def route_overdue(feed: Feed, now: datetime, silence_minutes: int) -> str:
    """Overdue milestone on a working feed: OPERATIONS. On a dead feed: IT."""
    return "OPERATIONS" if feed.healthy(now, silence_minutes) else "IT"


@dataclass
class Incident:
    id: str
    feed: str
    opened: datetime
    shipments: list
    informed: str = "Operations"


class IncidentLog:
    """One open IT incident per failing feed, naming every affected shipment."""

    def __init__(self):
        self.incidents: dict = {}

    def report(self, feed: Feed, shipment_id: str, at: datetime) -> tuple:
        incident = self.incidents.get(feed.id)
        if incident is None:
            incident = Incident(f"INC-{feed.id}-{len(self.incidents) + 1}", feed.id, at, [shipment_id])
            self.incidents[feed.id] = incident
            return incident, "OPENED"
        if shipment_id not in incident.shipments:
            incident.shipments.append(shipment_id)
            return incident, "EXTENDED"
        return incident, "UNCHANGED"
