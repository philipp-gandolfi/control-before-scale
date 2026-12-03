"""What stays for a person, and where duplicates and noise go (Design 2A.14; Engineering Standard 1.10).

- **The review list keeps the message in the inbox.** A work item in review, or with high risk, is never moved and
  never filed by a rule. Its candidate jobs are kept beside it, never linked (EM03 F05). A person's decision opens
  the next filing decision of the work item, with the next number in its keys, and only then is a record proposed.
- **The review folder** takes duplicates and noise (Engineering Standard 1.10): a second copy of the same message in
  the same mailbox, and noise the template routes there. Nothing in it is ever deleted; Kinward Freight's retention policies
  alone delete (Design 4.2). It is the managed child with the purpose `noise`; the MODEL template v4 names it
  `91 Duplicates and noise` under `90 Read later`.
- **Fail-open** (M25): when the oldest open review item of a mailbox has passed its deadline, new mail in that mailbox
  is neither categorized nor moved, and an alarm goes out once until the list is back within its deadline. The episode
  is kept in the store, so every process sees it and a restart does not alarm again (EM16 G-F51). Capture continues,
  and so do rows recorded before.
"""

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain.enums import Effect, MessageClass, Mode, State
from emh.domain.model import WorkItem
from emh.effects.outbox import Admission
from emh.filing.routing import Destination, child_folder
from emh.ports.effects import Alarms
from emh.ports.journal import Episodes

NOISE_PURPOSE = "noise"
STOPPED = frozenset({Effect.CATEGORY_SET, Effect.CATEGORY_REMOVE, Effect.FOLDER_MOVE})  # for new mail, while failing open


def review_folder(template: Mapping[str, Any]) -> Destination | None:
    """The template's folder for duplicates and noise, if it has exactly one."""
    return child_folder(template, NOISE_PURPOSE)


def held(item: WorkItem) -> bool:
    """A person decides this item: it is in review, or it carries high risk."""
    return item.state is State.REVIEW or item.risk.high_risk


def candidates(item: WorkItem) -> tuple[str, ...]:
    """The jobs a person may choose from: the suggestion and every job a reference matched, never a link."""
    found = {item.job_suggested} if item.job_suggested else set()
    for ref in item.references or []:
        found |= set(ref.matched_jobs or [])
        if ref.resolved_job:
            found.add(ref.resolved_job)
    return tuple(sorted(found))


@dataclass(frozen=True, slots=True)
class ReviewDecision:
    """A person's decision on a held item: which jobs it belongs to, what it is, and which client's folder takes it."""

    jobs: tuple[str, ...]  # one or more; two jobs make two records (EM03 F05)
    message_class: MessageClass
    client: str | None = None  # needed when the jobs belong to more than one client
    security_cleared: bool = False  # a person with that right cleared the security verdict at the door (EM16 G-F50)

    def __post_init__(self) -> None:
        if len(set(self.jobs)) != len(self.jobs):
            raise ValueError("a job is chosen once")


@dataclass(slots=True)
class FailOpen:
    """The fail-open gate per mailbox (M25), for the rows of new mail. The episode lives in the store, so two processes
    and a restart raise one alarm per episode (EM16 G-F51)."""

    alarms: Alarms
    episodes: Episodes
    enabled: bool = True  # config.v1 `review_list.fail_open`

    @staticmethod
    def overdue(items: Iterable[WorkItem], mailbox: str, now: dt.datetime) -> bool:
        """Whether the oldest open review item with a copy in this mailbox has passed its deadline."""
        due = [
            i.review.due_at
            for i in items
            if i.state is State.REVIEW and i.review is not None and any(d.mailbox_code == mailbox for d in i.deliveries)
        ]
        return bool(due) and min(due) < now

    def admission(self, base: Admission, mailbox: str, items: Iterable[WorkItem], now: dt.datetime) -> Admission:
        """The admission for new mail in this mailbox: without categories and moves while the list is overdue."""
        if not self.enabled or base.mode not in (Mode.LIMITED, Mode.WRITE):
            return base
        if not self.overdue(items, mailbox, now):
            self.episodes.close_episode(mailbox, now)
            return base
        if self.episodes.open_episode(mailbox, now):
            self.alarms.alarm("review.fail_open", mailbox)
        return Admission(base.mode, base.stages, base.dispatchable - STOPPED)
