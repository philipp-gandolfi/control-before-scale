"""C6 v1: when the deadline sweep looks at a wait again (O30), and what the outcome tells IN8 about a delivery."""

import datetime as dt
from typing import Any

from mails import raw
from measure_support import client_wait, new, our_request, step
from receiving import BOX, receiver

from emh.domain.branch_calendar import BranchCalendar
from emh.domain.facts import FactKind
from emh.domain.model import WorkItem
from emh.inbound import deadlines

CALENDAR = BranchCalendar.from_contract(
    {"time_zone": "America/Chicago", "business_days": ["Mon", "Tue", "Wed", "Thu", "Fri"], "opens": "08:00", "closes": "17:00"}
)
MONDAY_9 = dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)
MONDAY_17 = dt.datetime(2026, 11, 30, 23, 0, tzinfo=dt.UTC)
TUESDAY_16 = dt.datetime(2026, 12, 1, 22, 0, tzinfo=dt.UTC)


def test_a_client_wait_is_looked_at_on_its_deadline_then_at_its_desk_lead_then_never() -> None:
    wait = client_wait("ns-1", received=MONDAY_9, due=MONDAY_17)
    assert deadlines.desk_lead_at(wait, CALENDAR) == TUESDAY_16  # twice the deadline, in business time
    assert deadlines.next_sweep(wait, MONDAY_9, CALENDAR) == MONDAY_17
    assert deadlines.next_sweep(wait, MONDAY_17, CALENDAR) == TUESDAY_16
    assert deadlines.next_sweep(wait, TUESDAY_16, CALENDAR) is None


def test_a_wait_on_them_keeps_its_deadline_and_any_other_state_leaves_the_sweep() -> None:
    theirs = our_request("ns-2", received=MONDAY_9, due=MONDAY_17)
    assert deadlines.next_sweep(theirs, MONDAY_17 + dt.timedelta(hours=1), CALENDAR) == MONDAY_17
    escalated = step(theirs, FactKind.DEADLINE_PASSED, MONDAY_17)
    assert deadlines.next_sweep(escalated, MONDAY_17, CALENDAR) is None
    assert deadlines.desk_lead_at(new("ns-3", received=MONDAY_9), CALENDAR) is None  # not a wait: no desk lead


def test_a_client_wait_without_its_opening_in_the_history_counts_from_its_creation() -> None:
    """EM22 G-F89: the desk lead is never lost; without the opening in the history, it counts from the creation."""
    obj: dict[str, Any] = client_wait("ns-4", received=MONDAY_9, due=MONDAY_17).to_obj()
    obj["history"] = []
    bare = WorkItem.from_obj(obj)
    assert deadlines.desk_lead_at(bare, CALENDAR) == TUESDAY_16  # created when it arrived, Monday 09:00
    assert deadlines.next_sweep(bare, MONDAY_17, CALENDAR) == TUESDAY_16
    obj["created_at"] = (MONDAY_17 + dt.timedelta(hours=1)).isoformat()  # created after its deadline: no span at all
    assert deadlines.desk_lead_at(WorkItem.from_obj(obj), CALENDAR) == dt.datetime(2026, 12, 1, 14, 0, tzinfo=dt.UTC)


def test_the_outcome_says_whether_the_sender_is_internal_and_whether_the_delivery_is_new() -> None:
    r = receiver()
    outside = r.receive(raw(message_id="<c6-1@kelmora.example.net>"), BOX, "AAMk-C6-1", MONDAY_9)
    inside = r.receive(raw(sender="ops@hou.kinward-model.example.org", message_id="<c6-2@kinward-model.example.org>"),
                       BOX, "AAMk-C6-2", MONDAY_9)  # fmt: skip
    assert (outside.internal, inside.internal) == (False, True)
    again = r.receive(raw(message_id="<c6-1@kelmora.example.net>"), BOX, "AAMk-C6-1", MONDAY_9)
    assert outside.delivered and not again.new_item and not again.delivered  # seen again in its mailbox
    nobody = r.receive(raw(sender="", message_id="<c6-3@kelmora.example.net>"), BOX, "AAMk-C6-3", MONDAY_9)
    assert nobody.internal is False  # no sender address: not internal


def test_a_second_mailbox_s_copy_carries_the_message_s_attachments_and_sender_for_in8() -> None:
    r = receiver(mailboxes=2)
    note = raw(sender="ops@hou.kinward-model.example.org", message_id="<c6-4@kinward-model.example.org>",
               attachments=[("BL_S900000010.pdf", "application/pdf", b"%PDF-MODEL")])  # fmt: skip
    first = r.receive(note, BOX, "AAMk-C6-4a", MONDAY_9)
    second = r.receive(note, r.config["mailboxes"][1]["code"], "AAMk-C6-4b", MONDAY_9)
    assert not second.new_item and second.delivered and second.internal and second.documents == first.documents != ()
