"""The two timer sweeps of C6 v1 over the SQL store (Design 2A.10, 6.4; O30): deadlines and the Monday Scorecard.

- `deadline_sweep`: the waits whose time has come, by the store's index, earliest first and at most `batch` per run.
  One transaction per mailbox, which reads each work item again under its lock, so a reply that the page worker
  committed after the index was read decides, never the older copy: a wait on them that passed its deadline is
  escalated (its document changes); a client
  wait that passed its deadline gets OD as a proposal, and after twice its deadline, in business time, the desk lead
  (Design 2B.4, EM09 U1). The proposals are shadow rows with an empty payload: which message the category is set on
  and where the escalation goes are the locator of the target adapters (O18, O19). Their keys make a repeated or late
  run idempotent, and the store moves a client wait on to the desk lead's time, then off the sweep, so the oldest
  waits never hold the batch. More than `batch` due raises `deadline.backlog`. The same run records the review
  list's length and age per mailbox (`emh.review.length`, `emh.review.age_s`).
- `scorecard_sweep`: every week from the charter's first week whose Monday 08:00 in the branch has come and that has
  no report yet, oldest first, for every audience of the charter, at most eight weeks per run; the rest wait for the
  next run and none falls away (EM22 G-F83). Stale data raises `scorecard.stale` for each pilot mailbox that is not
  fresh (or for the run, when the read model or the backlog fails) and records nothing, so a later run with fresh
  data catches the week up; a week is never recorded twice (its action key). A week recorded in shadow is promoted,
  with the document it was recorded with, once its writer is admitted (G-F82). A comparison mailbox that is also a
  pilot mailbox stops the run with `charter.invalid` (G-F91).
"""

import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from emh.adapters.sql.state import WorkItemTable
from emh.adapters.sql.store import SqlStore
from emh.app import wake as wakes
from emh.app.handlers import Mailboxes
from emh.app.worker import Configuration
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import Effect, State
from emh.domain.keys import ActionKey
from emh.domain.model import WorkItem
from emh.effects import outbox
from emh.effects.outbox import Admission
from emh.inbound import deadlines
from emh.inbound.ports import DeltaRuns
from emh.measure import publish, render, scorecard, weeks
from emh.measure.charter import Measurement
from emh.obs import logs
from emh.obs.metrics import Metrics
from emh.ports.effects import Alarms
from emh.ports.queue import WakeReason

SWEEP_BATCH = 500
CONFIG_MISSING = "config.missing"  # raised by the functions when a sweep has no configuration or database setting
CHARTER_INVALID = "charter.invalid"  # the charter or catalog is missing, broken, or does not fit the configuration
WEEKS_PER_RUN = 8  # weeks built per scorecard run; the others wait for the next run (EM22 G-F83)


@dataclass(slots=True)
class DeadlineReport:
    looked_at: int = 0
    escalated: int = 0
    proposed: dict[str, int] = field(default_factory=dict)  # status after recording -> rows
    backlog: bool = False


def _by_mailbox(items: Sequence[WorkItem]) -> dict[str, list[WorkItem]]:
    groups: dict[str, list[WorkItem]] = {}
    for item in items:
        groups.setdefault(item.deliveries[0].mailbox_code, []).append(item)
    return groups


def review_gauges(items: Sequence[WorkItem], mailboxes: Sequence[str], metrics: Metrics, at: dt.datetime) -> None:
    """The review list per mailbox: how many items, and how long the oldest has been waiting since it arrived."""
    for code in mailboxes:
        mine = [i for i in items if i.state is State.REVIEW and any(d.mailbox_code == code for d in i.deliveries)]
        metrics.record("emh.review.length", len(mine), mailbox=code)
        oldest = min((scorecard.arrived(i) for i in mine), default=at)
        metrics.record("emh.review.age_s", max(0.0, (at - oldest).total_seconds()), mailbox=code)


def deadline_sweep(
    *,
    store: SqlStore,
    conf: Configuration,
    admission: Admission,
    alarms: Alarms,
    metrics: Metrics,
    at: dt.datetime,
    batch: int = SWEEP_BATCH,
) -> DeadlineReport:
    report = DeadlineReport()
    run_id = wakes.message_id("DEADLINES", WakeReason.TIMER, wakes.stamp(at))
    calendar = BranchCalendar.from_contract(conf.config["calendar"])
    table = WorkItemTable(store)
    with logs.correlation(run_id):
        due = table.due(at, batch + 1)
        report.backlog = len(due) > batch
        due = due[:batch]
        report.looked_at = len(due)
        for code, found in sorted(_by_mailbox(due).items()):
            with store.transaction():
                items = [table[i.workitem_id] for i in found]  # read again under the lock: a reply committed meanwhile wins
                result = deadlines.sweep(items, at, calendar, mailbox_code=code, rule_version=conf.rule_version, batch=batch)
                for workitem_id, moved in result.items.items():
                    table[workitem_id] = moved
                copies = {i.workitem_id: i.deliveries[0].immutable_id_hash for i in items}
                for row in result.proposals.values():
                    workitem_id = str(row["key"]["business_id"]).split("|", 1)[0].removeprefix("workitem:")
                    where = {"mailbox_code": code, "immutable_id_hash": copies[workitem_id]}  # which copy (EM22)
                    status = outbox.record(store, row, where, admission, at=at)
                    report.proposed[status] = report.proposed.get(status, 0) + 1
                for item in items:
                    if item.workitem_id not in result.items:
                        table.reschedule(item.workitem_id, deadlines.next_sweep(item, at, calendar))
                report.escalated += len(result.items)
        metrics.record("emh.sweep.due", report.looked_at)
        if report.backlog:
            alarms.alarm("deadline.backlog", run_id)
        review_gauges(table.in_review(SWEEP_BATCH), [str(m["code"]) for m in conf.config["mailboxes"]], metrics, at)
    return report


def _promote(
    store: SqlStore, page_key: ActionKey, draft_key: ActionKey, page_status: str, *, admission: Admission, at: dt.datetime
) -> dict[str, str]:
    """A recorded week's rows that were kept in shadow and are admitted now, each with the payload it was recorded
    with (EM22 G-F82). The mail follows its page. Nothing to promote opens no transaction."""
    page_now = publish.promotable(page_status, Effect.SCORECARD_PUBLISH, admission)
    mail = publish.mail_admission("intended" if page_now else page_status, admission)
    draft_now = publish.promotable(store.status_of(draft_key.key_hash()), Effect.SCORECARD_MAIL_DRAFT, mail)
    done: dict[str, str] = {}
    if page_now or draft_now:
        with store.transaction():
            if page_now:
                done[Effect.SCORECARD_PUBLISH.value] = publish.promote(store, page_key, admission, at=at)
            if draft_now:
                done[Effect.SCORECARD_MAIL_DRAFT.value] = publish.promote(store, draft_key, mail, at=at)
    return done


@dataclass(slots=True)
class ScorecardReport:
    due: list[tuple[str, str]] = field(default_factory=list)  # (week, audience) without a report when the run began
    recorded: dict[tuple[str, str], dict[str, str]] = field(default_factory=dict)  # -> effect: status
    promoted: dict[tuple[str, str], dict[str, str]] = field(default_factory=dict)  # shadow rows intended now
    remaining: int = 0  # due weeks and audiences left for the next run
    stale: bool = False
    refused: bool = False  # the charter does not fit the receiving configuration


def scorecard_sweep(
    *,
    store: SqlStore,
    conf: Configuration,
    measurement: Measurement,
    readmodel: Mapping[str, Any],
    exported_at: dt.datetime | None,
    runs: DeltaRuns,
    mailboxes: Mailboxes,
    admission: Admission,
    alarms: Alarms,
    metrics: Metrics,
    at: dt.datetime,
) -> ScorecardReport:
    report = ScorecardReport()
    charter = measurement.charter
    zone_name = BranchCalendar.from_contract(conf.config["calendar"]).zone_name
    run_id = wakes.message_id("SCORECARD", WakeReason.TIMER, wakes.stamp(at))
    with logs.correlation(run_id):
        pilot = [str(m["code"]) for m in conf.config["mailboxes"]]
        if charter.comparison_mailbox in pilot:  # its mail would fall out of its own team's counts (G-F91)
            report.refused = True
            alarms.alarm(CHARTER_INVALID, run_id)
            return report
        for week in weeks.reportable(at, zone_name, charter.first_week):
            for aud in charter.audiences:
                page_key, draft_key = publish.keys(charter, week, aud, zone_name)
                page_status = store.status_of(page_key.key_hash())
                if page_status is None:
                    report.due.append((week, aud))
                    continue
                done = _promote(store, page_key, draft_key, page_status, admission=admission, at=at)
                if done:
                    report.promoted[(week, aud)] = done
        cap = WEEKS_PER_RUN * len(charter.audiences)
        todo, report.remaining = report.due[:cap], max(0, len(report.due) - cap)
        if not todo:
            return report
        q = scorecard.quality(
            at=at,
            last_rounds={code: runs.last(code, mailboxes.folders) for code in pilot},
            exported_at=exported_at,
            max_readmodel_minutes=int(conf.config["readmodel"]["max_age_minutes"]),
            delta_window=mailboxes.delta_window,
            charter=charter,
        )
        if q.stale:
            report.stale = True
            # the mailboxes outside the delta window or past the charter's backlog, and the run when the export fails or
            # no mailbox is named (EM23 G-F101, EM24 G-F110)
            named = list(dict.fromkeys([*q.not_fresh, *q.late_backlog]))
            export_failed = exported_at is None or q.readmodel_age_minutes > int(conf.config["readmodel"]["max_age_minutes"])
            for key in [*named, *([run_id] if export_failed or not named else [])]:
                alarms.alarm("scorecard.stale", key)
            return report
        items = list(WorkItemTable(store).pages())
        teams = {str(m["code"]): str(m["team_code"]) for m in conf.config["mailboxes"]}.get
        for week, audience in todo:
            earlier = {
                w: doc
                for w in (weeks.shift(week, -1), *charter.baseline_weeks)
                if (doc := publish.published(store, charter, w, audience, zone_name)) is not None
            }
            doc = scorecard.build(
                week=week,
                audience=audience,
                zone_name=zone_name,
                items=items,
                team_of=teams,
                readmodel=readmodel,
                catalog=measurement.catalog,
                charter=charter,
                q=q,
                at=at,
                earlier=earlier,
            )
            page = render.page(doc, branch=str(readmodel["branch"]["code"]), catalog=measurement.catalog, signed=charter.signed)
            with store.transaction():
                report.recorded[(week, audience)] = publish.record(
                    publish.plan(doc, page, charter, at=at), store, admission, at=at
                )
        metrics.record("emh.scorecard.recorded", len(report.recorded))
    return report
