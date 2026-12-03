"""The queue, the handover clock and absence cover.

Every open action has an assignee, a deputy and a due time. Work sent to a
group is owned by the rostered Duty Lead until a person accepts it. A handover
keeps the sender in custody until the receiver accepts the checklist; when the
window runs out, the receiving Duty Lead takes interim custody and the record
says so. An out-of-office reply is not a handover.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import authority
from .deskclock import DeskCalendar
from .roster import Roster


class HandoverError(ValueError):
    """Raised when a handover is sent without its checklist or by the wrong person."""


@dataclass
class Task:
    id: str
    kind: str
    shipment_id: str
    desk: str
    assignee: str
    deputy: str | None
    due: datetime
    created: datetime
    state: str = "OPEN"
    evidence: str | None = None
    dedupe_key: str | None = None
    log: list = field(default_factory=list)


class Queue:
    """Desk queues with named owners, deputies and due times."""

    def __init__(self, roster: Roster, groups: set):
        self.roster = roster
        self.groups = set(groups)
        self.tasks: dict = {}

    def open(self, kind, shipment_id, desk, assignee, deputy, due, at, dedupe_key=None) -> tuple:
        """Open a task, or return the open one with the same dedupe key."""
        if dedupe_key:
            for task in self.tasks.values():
                if task.dedupe_key == dedupe_key and task.state != "DONE":
                    return task, False
        task = Task(f"TSK-{len(self.tasks) + 1:03d}", kind, shipment_id, desk, assignee, deputy,
                    due, at, dedupe_key=dedupe_key)
        task.log.append((at, "OPENED", assignee))
        self.tasks[task.id] = task
        return task, True

    def owner_of(self, task: Task) -> str | None:
        """Who owes the next action: the assignee, or the desk's interim custodian for a group or an absentee."""
        if task.assignee in self.groups or not self.roster.is_available(task.assignee):
            return self.roster.interim_custodian(task.desk)
        return task.assignee

    def assign(self, actor: str, task: Task, person: str, at: datetime) -> authority.Ruling:
        ruling = authority.check(self.roster, actor, "ASSIGN_WORK", desk=task.desk, assignee=person)
        if ruling.allowed:
            task.assignee = person
            task.deputy = self.roster.mandate_deputy(person, "SHIPMENT_OWNER", f"desk:{task.desk}")
            task.log.append((at, "ASSIGNED", person))
        return ruling

    def close(self, actor: str, task: Task, at: datetime, evidence: str | None) -> str:
        """Close with evidence, by the person who owes the action."""
        if task.state == "DONE":
            return "ALREADY_DONE"
        if actor != self.owner_of(task):
            return "NOT_OWNER"
        if not evidence:
            return "NO_EVIDENCE"
        task.state, task.evidence = "DONE", evidence
        task.log.append((at, "DONE", actor))
        return "DONE"

    def overdue(self, now: datetime) -> list:
        """Open tasks past due, each with the Duty Lead who must act."""
        return [(t, self.roster.interim_custodian(t.desk)) for t in self.tasks.values()
                if t.state != "DONE" and now > t.due]

    def reassign_all(self, from_person: str, to_person: str, at: datetime) -> list:
        """Move open tasks of an absent person to the Duty Lead's triage."""
        moved = []
        for task in self.tasks.values():
            if task.state != "DONE" and task.assignee == from_person:
                task.assignee, task.deputy = to_person, None
                task.log.append((at, "INTERIM", to_person))
                moved.append(task)
        return moved


@dataclass
class Handover:
    id: str
    shipment_id: str
    sender: str
    from_desk: str
    to_desk: str
    to_person: str | None
    sent_at: datetime
    window_end: datetime
    checklist: dict
    sender_items: tuple = ()
    state: str = "SENT"
    accepted_by: str | None = None
    accepted_at: datetime | None = None
    interim_owner: str | None = None
    log: list = field(default_factory=list)


class Handovers:
    """Sends, accepts and times out handovers on the receiving desk's clock."""

    def __init__(self, roster: Roster, calendars: dict, checklist_keys, window_minutes: int):
        self.roster = roster
        self.calendars = calendars
        self.checklist_keys = tuple(checklist_keys)
        self.window_minutes = window_minutes
        self.items: dict = {}

    def send(self, shipment, sender: str, to_desk: str, at: datetime, checklist: dict,
             to_person: str | None = None, sender_items: tuple = ()) -> Handover:
        if sender != shipment.owner:
            raise HandoverError("only the current owner sends the file")
        missing = [k for k in self.checklist_keys if not checklist.get(k)]
        if missing:
            raise HandoverError("checklist incomplete: " + ", ".join(missing))
        calendar: DeskCalendar = self.calendars[to_desk]
        handover = Handover(f"HND-{len(self.items) + 1:02d}", shipment.id, sender, shipment.desk,
                            to_desk, to_person, at, calendar.window_end(at, self.window_minutes),
                            dict(checklist), tuple(sender_items))
        handover.log.append((at, "SENT", sender))
        self.items[handover.id] = handover
        return handover

    def accept(self, handover: Handover, shipment, person: str, at: datetime, read_back: dict) -> str:
        """Accept inside the window with a read-back of the checklist."""
        self.expire(at, {shipment.id: shipment})
        if handover.state != "SENT":
            return handover.state
        if read_back != handover.checklist:
            handover.log.append((at, "READ_BACK_MISMATCH", person))
            return "READ_BACK_MISMATCH"
        ruling = authority.check(self.roster, person, "ACCEPT_HANDOVER", handover=handover)
        if not ruling.allowed:
            handover.log.append((at, "REFUSED", person))
            return "REFUSED"
        deputy = self.roster.mandate_deputy(person, "SHIPMENT_OWNER", f"desk:{handover.to_desk}")
        shipment.set_owner(person, deputy, handover.to_desk)
        handover.state, handover.accepted_by, handover.accepted_at = "ACCEPTED", person, at
        handover.log.append((at, "ACCEPTED", person))
        return "ACCEPTED"

    def expire(self, now: datetime, shipments: dict) -> list:
        """At the end of the window the receiving side takes interim custody.

        The receiving Duty Lead first, then the rest of the custody chain. If
        nobody on the receiving side is available, the sender keeps custody and
        the record says so once; the next check tries again.
        """
        expired = []
        for handover in self.items.values():
            if handover.state == "SENT" and now > handover.window_end:
                custodian = self.roster.interim_custodian(handover.to_desk)
                if custodian is None:
                    if "NO_RECEIVING_COVER" not in [entry[1] for entry in handover.log]:
                        handover.log.append((handover.window_end, "NO_RECEIVING_COVER", handover.sender))
                    continue
                handover.state, handover.interim_owner = "EXPIRED", custodian
                handover.log.append((handover.window_end, "EXPIRED", custodian))
                shipments[handover.shipment_id].set_owner(custodian, None, handover.to_desk, interim=True)
                expired.append(handover)
        return expired


def cover_absence(roster: Roster, queue: Queue, actor: str, person: str, desk: str,
                  shipments: list, at: datetime) -> tuple:
    """Record an absence: the Duty Lead takes interim custody of the person's files."""
    ruling = authority.check(roster, actor, "MARK_UNAVAILABLE", desk=desk)
    if not ruling.allowed:
        return ruling, []
    roster.mark_unavailable(person, at)
    interim = roster.interim_custodian(desk)
    if interim is None:
        return authority.Ruling(False, "nobody on the desk can take interim custody; escalate to the branch",
                                ()), []
    covered = []
    for shipment in shipments:
        if shipment.owner == person:
            shipment.set_owner(interim, None, desk, interim=True)
            covered.append(shipment.id)
    queue.reassign_all(person, interim, at)
    return ruling, covered
