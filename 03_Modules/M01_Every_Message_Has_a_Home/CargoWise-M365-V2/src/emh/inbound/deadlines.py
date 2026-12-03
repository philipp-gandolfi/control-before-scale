"""IN6 deadlines (Design 2A.10, 2B.4, ADR-003): per class and client tier, in the branch calendar, and the sweep.

- We wait: W1, W2 or W4 business days at the same local time; A and B clients one tier faster (template data).
- They wait for us (TW): A and B the same business day, C the next, D and E within two, at closing time.
- Review list: a deadline in business hours (MODEL 8).
- The sweep runs over `due_at <= now`, in stages. A passed wait on them escalates (a fact); a passed client wait stays
  `waiting_on_us` (EM09 U1): OD replaces the waiting category (a proposal), and after twice the deadline, counted in
  business time, the desk lead is told (an escalation proposal). Keys make a repeated or delayed run idempotent.
"""

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from emh.domain import facts, keys
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import CategoryCode, ClientTier, Effect, State, Tier
from emh.domain.facts import Fact, FactKind
from emh.domain.model import WorkItem
from emh.inbound.proposals import shadow_row

ORDER = (Tier.W1, Tier.W2, Tier.W4)
OFFSETS = {"same_business_day": 0, "next_business_day": 1, "two_business_days": 2}
WAITS = (State.WAITING_ON_US, State.WAITING_ON_THEM)


def we_wait_tier(base: Tier, client: ClientTier | None, template: Mapping[str, Any]) -> Tier:
    shift = int(template["waiting"]["tier_shift"].get(client.value, 0)) if client else 0
    return ORDER[max(0, min(len(ORDER) - 1, ORDER.index(base) + shift))]


def we_wait_due(start: dt.datetime, tier: Tier, template: Mapping[str, Any], calendar: BranchCalendar) -> dt.datetime:
    return calendar.add_business_days(start, int(template["waiting"]["we_wait"][tier.value]["business_days"]))


def they_wait_due(
    start: dt.datetime, client: ClientTier | None, template: Mapping[str, Any], calendar: BranchCalendar
) -> dt.datetime:
    target = template["waiting"]["they_wait"][(client or ClientTier.E).value]
    return calendar.close_of_business_day(start, OFFSETS[target])


def review_due(start: dt.datetime, hours: int, calendar: BranchCalendar) -> dt.datetime:
    return calendar.add_business_seconds(start, hours * 3600)


def _opened(item: WorkItem) -> dt.datetime | None:
    """When the current wait opened: the last history entry, which ends in the current state (domain validator)."""
    last = (item.history or [])[-1:]
    return last[0].at if last and last[0].to in WAITS else None


def wait_cycle(item: WorkItem) -> int:
    return sum(1 for h in item.history or [] if h.to in WAITS)


def desk_lead_at(item: WorkItem, calendar: BranchCalendar) -> dt.datetime | None:
    """When a passed client wait goes to the desk lead: after twice its deadline, counted in business time. A wait
    whose history does not show its opening counts from the work item's creation (EM22 G-F89), so its desk lead is
    never lost; it then comes later, never earlier, than it would from the real opening."""
    deadline = item.due_at
    if deadline is None:
        return None
    opened = min(_opened(item) or item.created_at, deadline)
    return calendar.add_business_seconds(deadline, calendar.business_seconds(opened, deadline))


def next_sweep(item: WorkItem, now: dt.datetime, calendar: BranchCalendar) -> dt.datetime | None:
    """When the sweep must look at a client wait again after a run at `now` (C6 v1): at the desk lead's time once OD
    is proposed, never once the escalation is. A wait on them leaves its state in the run, so its document says."""
    if item.state is not State.WAITING_ON_US or item.due_at is None or now < item.due_at:
        return item.due_at if item.state in WAITS else None
    lead = desk_lead_at(item, calendar)
    return lead if lead is not None and now < lead else None


@dataclass(slots=True)
class SweepResult:
    items: dict[str, WorkItem] = field(default_factory=dict)
    proposals: dict[str, dict[str, Any]] = field(default_factory=dict)  # by key hash: a second run adds nothing new
    remaining: int = 0


def sweep(
    items: Iterable[WorkItem],
    now: dt.datetime,
    calendar: BranchCalendar,
    *,
    mailbox_code: str,
    rule_version: str,
    batch: int = 500,
) -> SweepResult:
    due = sorted(
        (i for i in items if i.due_at is not None and i.due_at <= now and i.state in WAITS), key=lambda i: i.due_at or now
    )
    result = SweepResult(remaining=max(0, len(due) - batch))
    for item in due[:batch]:
        if item.state is State.WAITING_ON_THEM:
            moved, _ = facts.apply(item, Fact(FactKind.DEADLINE_PASSED), now)
            result.items[item.workitem_id] = moved
            continue
        od = shadow_row(
            Effect.CATEGORY_SET,
            keys.category_id(item.workitem_id, wait_cycle(item), CategoryCode.OD),
            mailbox_code,
            rule_id="deadline-sweep",
            rule_version=rule_version,
            at=now,
        )
        result.proposals[od["key_hash"]] = od
        lead = desk_lead_at(item, calendar)
        if lead is not None and now >= lead:
            esc = shadow_row(
                Effect.ESCALATE,
                keys.escalation_id(item.workitem_id, 1),
                f"desk-lead:{mailbox_code}",
                rule_id="deadline-sweep",
                rule_version=rule_version,
                at=now,
            )
            result.proposals[esc["key_hash"]] = esc
    return result
