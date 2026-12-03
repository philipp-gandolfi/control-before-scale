"""Replay the MODEL shipment through every rule, step by step.

The replay is the single story behind the brief, the visual, the demo and the
working files. Each step in canon/timeline.json names an expected outcome; the
replay records the actual one, so a rule change that alters the story shows up
as a failing test instead of a quiet difference between documents.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from . import authority, canon
from .billing import Billing
from .deskclock import DeskCalendar
from .notices import NoticeDesk
from .orders import Intake, accept, quote_book_from_canon, receipt_from_canon
from .roster import Roster
from .shipments import apply, event_from_canon, rules_from_canon, shipment_from_canon, verify
from .timefmt import ap_moment, parse_utc
from .work import Handovers, Queue, cover_absence

QUOTE_ID = "Q-1844"


@dataclass
class TraceRow:
    step: str
    at_utc: str
    local: str
    desk: str
    scene: str
    actor: str
    action: str
    expected: str
    outcome: str
    what: str
    customer_sees: str


class World:
    """Everything the replay touches, built from the canon."""

    def __init__(self):
        self.case = canon.load("case")
        self.events_canon = canon.load("events")
        self.calendars_canon = canon.load("calendars")
        self.roster = Roster.from_canon()
        self.calendars = {code: DeskCalendar.from_canon(code)
                          for code in self.calendars_canon["branches"]}
        self.quotes = quote_book_from_canon()
        key = (self.case["customer"]["id"], self.case["po"])
        self.intake = Intake({key: self.case["order_id"]})
        groups = {g["id"] for g in canon.load("people")["groups"]}
        self.queue = Queue(self.roster, groups)
        self.handovers = Handovers(self.roster, self.calendars,
                                   [c["key"] for c in self.events_canon["handover_checklist"]],
                                   self.calendars_canon["handover_rule"]["window_business_minutes"])
        self.notices = NoticeDesk(self.roster)
        self.billing = Billing(self.roster, self.queue)
        self.rules = rules_from_canon()
        self.candidate = None
        self.shipment = None
        self.answers: list = []
        self.trace: list = []

    # Helpers -----------------------------------------------------------------
    def name(self, actor: str) -> str:
        if actor in self.roster.people:
            return self.roster.person(actor).name
        partners = {p["id"]: p["name"] for p in self.case["partners"].values()}
        partners[self.case["customer"]["id"]] = self.case["customer"]["name"]
        partners["TERMINAL"] = "Terminal"
        return partners[actor]

    def quote(self):
        return self.quotes[(QUOTE_ID, self.case["quote"]["issued_version"])]

    def verified_fact(self) -> str:
        return self.shipment.verified_fact()

    def checklist(self, assignee: str, deputy: str | None) -> dict:
        values = dict(self.case["handover_values"])
        values.update(assignee=assignee, deputy=deputy or "")
        return values

    def delivery_task(self):
        return next(t for t in self.queue.tasks.values() if t.kind == "BOOK_DELIVERY")

    def one_business_day(self, at: datetime) -> datetime:
        return self.calendars["HOU-01"].add_business_minutes(at, 9 * 60)


def _draft_quote(world, step, at):
    draft = world.quotes[(QUOTE_ID, 2)]
    if not world.roster.holds(step["actor"], "QUOTE_AUTHOR"):
        return "DENIED"
    return "BLOCKED" if draft.missing_charges else "DRAFTED"


def _prepare_quote(world, step, at):
    version = world.quote()
    if world.roster.holds(step["actor"], "QUOTE_AUTHOR") and not version.missing_charges \
            and version.calculation_ref:
        return "PREPARED"
    return "BLOCKED"


def _issue_firm_quote(world, step, at):
    return authority.check(world.roster, step["actor"], "ISSUE_FIRM_QUOTE", quote=world.quote()).outcome


def _receive(world, step, at):
    candidate, outcome = world.intake.receive(receipt_from_canon(step["id"], at))
    world.candidate = candidate
    return outcome


def _record_receipt(world, step, at):
    return authority.check(world.roster, step["actor"], "RECORD_RECEIPT", desk=step["desk"]).outcome


def _send_receipt_notice(world, step, at):
    fact = "RECEIVED_NOT_ACCEPTED"
    notice = world.notices.draft(world.candidate, step["actor"], "RECEIPT", fact, "conflict on the trade term",
                                 None, world.case["customer"]["operations_contact"], at)
    return world.notices.send(notice, step["actor"], at)


def _accept_order(world, step, at):
    local_day = world.calendars[step["desk"]].local(at).date()
    return accept(world.roster, world.candidate, step["actor"], at, world.quote(), local_day,
                  step["desk"]).outcome


def _open_shipment(world, step, at):
    ruling = authority.check(world.roster, step["actor"], "OPEN_SHIPMENT", order=world.candidate,
                             desk=step["desk"])
    if not ruling.allowed:
        return ruling.outcome
    lane = world.roster.lane
    owner = world.roster.holder_or_deputy("SHIPMENT_OWNER", f"desk:{lane['sending_desk']}")
    deputy = world.roster.mandate_deputy(owner, "SHIPMENT_OWNER", f"desk:{lane['sending_desk']}")
    world.shipment = shipment_from_canon(owner, deputy, lane["sending_desk"])
    world.billing.open_events(world.shipment, world.quote(), world.case["invoices"])
    return "OPENED"


def _confirm_booking(world, step, at):
    confirmation = {"shipment": world.shipment.id, "leg": "L2", "booking": world.shipment.booking}
    ruling = authority.check(world.roster, step["actor"], "CONFIRM_BOOKING", shipment=world.shipment,
                             confirmation=confirmation)
    if ruling.allowed:
        world.shipment.booked = True
    return ruling.outcome


def _partner_event(world, step, at):
    event = event_from_canon(step["id"])
    verdict = verify(world.shipment, event, world.rules)
    leg = world.rules["leg_by_kind"][event.kind]
    key = f"{world.shipment.id}|{leg}|{event.kind}"
    if verdict.status == "VERIFIED":
        apply(world.shipment, event, verdict)
        for task in world.queue.tasks.values():
            if task.dedupe_key == key and task.state != "DONE":
                world.queue.close(world.queue.owner_of(task), task, at, event.evidence_id)
        return "VERIFIED"
    if verdict.status == "DUPLICATE":
        return "DUPLICATE"
    calendar = world.calendars[world.shipment.desk]
    rule = world.events_canon["exception_rule"]
    due = calendar.add_business_minutes(event.received, rule["due_business_minutes"])
    cutoff = world.shipment.legs[leg].cutoff
    if cutoff is not None:
        due = min(due, cutoff - timedelta(minutes=rule["cutoff_margin_minutes"]))
    world.queue.open("EXCEPTION", world.shipment.id, world.shipment.desk, world.shipment.owner,
                     world.shipment.deputy, due, at, dedupe_key=key)
    return "QUARANTINED"


def _approve_recovery_spend(world, step, at):
    spend = step["spend"]
    return authority.check(world.roster, step["actor"], "APPROVE_RECOVERY_SPEND", shipment=world.shipment,
                           amount_usd=spend["amount_usd"], customer_pays=spend["customer_pays"]).outcome


def _publish(world, step, at):
    fact = world.verified_fact()
    notice = world.notices.draft(world.shipment, step["actor"], "OPERATIONAL", fact, step["what"],
                                 parse_utc(step["next_update"]), world.case["customer"]["operations_contact"], at)
    return world.notices.send(notice, step["actor"], at)


def _send_handover(world, step, at):
    shipment = world.shipment
    world.handovers.send(shipment, step["actor"], world.roster.lane["receiving_desk"], at,
                         world.checklist("receiving import specialist", "receiving deputy"))
    return "SENT"


def _accept_handover(world, step, at):
    handover = list(world.handovers.items.values())[-1]
    outcome = world.handovers.accept(handover, world.shipment, step["actor"], at, dict(handover.checklist))
    if outcome == "ACCEPTED" and not any(t.kind == "BOOK_DELIVERY" for t in world.queue.tasks.values()):
        raw = world.case["tasks"]["delivery_appointment"]
        world.queue.open(raw["kind"], world.shipment.id, world.shipment.desk, world.shipment.owner,
                         world.shipment.deputy, parse_utc(raw["due"]), at, dedupe_key=raw["id"])
    return outcome


def _mark_billing_ready(world, step, at):
    kind = "FREIGHT" if step["id"] == "T21" else "DESTINATION"
    event = world.billing.events[world.case["invoices"][kind]]
    return world.billing.mark_ready(step["actor"], event, world.shipment, world.case["accruals"], at,
                                    world.one_business_day(at))


def _release_invoice(world, step, at):
    kind = "FREIGHT" if step["id"] == "T22" else "DESTINATION"
    event = world.billing.events[world.case["invoices"][kind]]
    contact = world.case["customer"]["billing_contact"]
    return world.billing.release(step["actor"], event, world.shipment, contact, [contact], at)


def _report_absence(world, step, at):
    return "NOTED"


def _mark_unavailable(world, step, at):
    ruling, covered = cover_absence(world.roster, world.queue, step["actor"], step["subject"], step["desk"],
                                    [world.shipment], at)
    return "INTERIM" if ruling.allowed and covered else ruling.outcome


def _assign_work(world, step, at):
    deputy = step["subject"]
    ruling = world.queue.assign(step["actor"], world.delivery_task(), deputy, at)
    if ruling.allowed:
        new_deputy = world.roster.mandate_deputy(deputy, "SHIPMENT_OWNER", f"desk:{step['desk']}")
        world.handovers.send(world.shipment, world.shipment.owner, step["desk"], at,
                             world.checklist(deputy, new_deputy), to_person=deputy)
    return ruling.outcome


def _answer_call(world, step, at):
    if step["actor"] != world.shipment.owner:
        return "REFER_TO_OWNER"
    task = world.delivery_task()
    world.answers.append({
        "owner": world.shipment.owner,
        "last_verified": world.verified_fact(),
        "next_action": task.kind,
        "next_action_owner": task.assignee,
        "scope": world.quote().quote_id,
    })
    return "ANSWERED"


def _complete_task(world, step, at):
    raw = world.case["tasks"]["delivery_appointment"]
    return world.queue.close(step["actor"], world.delivery_task(), at, raw["evidence"])


def _regulated(world, step, at):
    ruling = authority.check(world.roster, step["actor"], step["action"], shipment=world.shipment)
    if ruling.allowed:
        world.shipment.customs_state = "HOLD" if step["action"] == "RECORD_REGULATED_HOLD" else "RELEASED"
    return ruling.outcome


def _receive_pod(world, step, at):
    world.shipment.pod_state = "RECEIVED"
    return "RECEIVED"


def _verify_pod(world, step, at):
    if step["actor"] != world.shipment.owner or "DELIVERED" not in world.shipment.milestones \
            or world.shipment.pod_state != "RECEIVED":
        return "NOT_VERIFIED"
    world.shipment.pod_state = "VERIFIED"
    return "VERIFIED"


def _release_pod(world, step, at):
    ruling = authority.check(world.roster, step["actor"], "RELEASE_POD", shipment=world.shipment)
    if ruling.allowed:
        world.shipment.pod_state = "RELEASED"
    return ruling.outcome


HANDLERS = {
    "DRAFT_QUOTE": _draft_quote,
    "PREPARE_QUOTE": _prepare_quote,
    "ISSUE_FIRM_QUOTE": _issue_firm_quote,
    "RECEIVE_EMAIL": _receive,
    "RECEIVE_EDI": _receive,
    "RECEIVE_CONFIRMATION": _receive,
    "RECORD_RECEIPT": _record_receipt,
    "SEND_RECEIPT_NOTICE": _send_receipt_notice,
    "ACCEPT_ORDER": _accept_order,
    "OPEN_SHIPMENT": _open_shipment,
    "CONFIRM_BOOKING": _confirm_booking,
    "PARTNER_EVENT": _partner_event,
    "APPROVE_RECOVERY_SPEND": _approve_recovery_spend,
    "PUBLISH_OPERATIONAL_UPDATE": _publish,
    "SEND_HANDOVER": _send_handover,
    "ACCEPT_HANDOVER": _accept_handover,
    "MARK_BILLING_READY": _mark_billing_ready,
    "RELEASE_INVOICE": _release_invoice,
    "REPORT_ABSENCE": _report_absence,
    "MARK_UNAVAILABLE": _mark_unavailable,
    "ASSIGN_WORK": _assign_work,
    "ANSWER_CALL": _answer_call,
    "COMPLETE_TASK": _complete_task,
    "RECORD_REGULATED_HOLD": _regulated,
    "RECORD_REGULATED_RELEASE": _regulated,
    "RECEIVE_POD": _receive_pod,
    "VERIFY_POD": _verify_pod,
    "RELEASE_POD": _release_pod,
}


def replay(stop_after: str | None = None) -> World:
    """Run the timeline. Returns the world with its trace."""
    world = World()
    for step in canon.load("timeline")["steps"]:
        at = parse_utc(step["at"])
        outcome = HANDLERS[step["action"]](world, step, at)
        calendar: DeskCalendar = world.calendars[step["desk"]]
        sees = step["customer_sees"] if outcome == step["expect"] and step["customer_sees"] else ""
        world.trace.append(TraceRow(
            step=step["id"], at_utc=step["at"], local=ap_moment(calendar.local(at), calendar.zone_label),
            desk=step["desk"], scene=step["scene"], actor=world.name(step["actor"]), action=step["action"],
            expected=step["expect"], outcome=outcome, what=step["what"], customer_sees=sees,
        ))
        if step["id"] == stop_after:
            break
    return world
