"""The Monday Scorecard as data: one `scorecard.v1` document per ISO week and audience (Design 6.4 and 6.5; C6 v1).

What it counts, per team; the primary metric also per mode (ocean, air, road) and for all modes together:
- `status_inquiries_per_shipment`, the primary metric: status inquiries that arrived in the week, against the branch's
  shipments that the CargoWise export in force shows open. A ratio, so it may exceed one. A mode counts only the
  inquiries linked to a job of that mode; "all" counts every inquiry, linked or not. The export assigns no job to a
  desk, so every team of the branch has the branch's denominator (O34).
- `share_linked_to_job`: business mail of the week that V2 linked to a job by itself, of all business mail.
- `client_waits_closed_by_phone`: client waits closed in the week with the reason "by phone" (ENT25), of all client
  waits closed in the week, shown on its own so a list is not emptied with a button.
- `client_waits_overdue`, `requests_escalated` and `review_items_overdue`: the state when the report is made.
Those three, and the primary metric, whose denominator is the CargoWise export in force when the report is made,
appear only in a report made within a day of its time: the state and the export of that Monday are not kept, so a
week caught up later leaves them out and says so (EM22 G-F84).

The comparisons come from the scorecards published before, never from a count made again: last week's document and
the baseline weeks' documents (the `report` and `shadow` weeks of the charter, pooled as the sum of their numerators
over the sum of their denominators). Each was counted against the read model of its own Monday, and a snapshot metric
holds the state of its own Monday; a count made again today would use today's export and today's states. A week that
was not published, or a cell it suppressed, gives no comparison. The comparison mailbox is counted for the same week.

A message counts in the week it arrived, by its first delivery, and for the team of every pilot mailbox it was
delivered to; the comparison mailbox (charter) is counted on its own and shown only as a comparison. Every row shows
its numerator and denominator. A team with fewer people than the charter's smallest group is never shown, and neither
is a team the charter does not list; a cell below its minimum is suppressed with null counts and no comparison
(`scorecard.v1`). When a mode's cell is suppressed, the team's row for all modes is suppressed with it, so the hidden
cell cannot be had as a difference (EM22 G-F90, O38).

Quality comes first: the share of pilot mailboxes with a fresh delta round, the age of the read model and the
capture backlog. A mailbox without any round counts as not fresh, nothing more (EM22 G-F85). When any of them fails
the charter, the document is stale: every rate is suppressed, no causal claim
is allowed, and the caller raises an alarm instead of publishing (Design 6.4). A causal claim ("reduced") needs the
charter's pre-registered bar in both comparisons; C6 v1 evaluates no bar, so it allows none.

Nothing here names a person: the document has no field for one, and the counts come from work items, which hold codes
and hashes only (ADR-019).
"""

import datetime as dt
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from emh import contracts
from emh.domain.enums import ClosureMethod, JobResolution, MessageClass, State
from emh.domain.model import WorkItem
from emh.measure import weeks
from emh.measure.charter import Charter

MODES = ("ocean", "air", "road")
NOISE = frozenset(
    {MessageClass.NOISE_AUTO_REPLY, MessageClass.NOISE_NDR, MessageClass.NOISE_NEWSLETTER, MessageClass.NOISE_SPAM_PHISH}
)
PRIMARY = "status_inquiries_per_shipment"
WEEKLY = (PRIMARY, "share_linked_to_job", "client_waits_closed_by_phone")
SNAPSHOT = ("client_waits_overdue", "requests_escalated", "review_items_overdue")
COMPUTED = WEEKLY + SNAPSHOT
AT_REPORT = frozenset({PRIMARY, *SNAPSHOT})  # counted against the export or the states when the report is made
AUDIENCE_METRICS: Mapping[str, tuple[str, ...]] = {
    "branch_manager": (PRIMARY, "share_linked_to_job", "client_waits_closed_by_phone", "client_waits_overdue"),
    "operations": COMPUTED,
    "it": ("share_linked_to_job", "review_items_overdue"),
}
ON_TIME = dt.timedelta(days=1)  # a snapshot belongs to its Monday only when the report is made within a day of it
NOT_MEASURED = (
    "handling actions per work item: sent replies and forwards, once Sent Items are captured",
    "time to owner and time to first answer: durations, which scorecard.v1 has no field for",
    "the share of correct folder targets: a sample a person checks (Design 2B)",
    "quote measures, until CargoWise quotes are readable with status and validity (W22)",
    "work that moved from mail to chat or the phone: not measured automatically",
)
LATE = "open shipments, waits and the review list: made more than a day late, so that Monday's state is not kept"


class ScorecardError(ValueError):
    """A scorecard that breaks its contract, or a catalog without a metric the scorecard computes."""


@dataclass(frozen=True, slots=True)
class Quality:
    capture_coverage: float
    readmodel_age_minutes: int
    backlog_minutes: int
    stale: bool
    not_fresh: tuple[str, ...] = ()  # the pilot mailboxes without a round within the delta window, for the alarm
    late_backlog: tuple[str, ...] = ()  # the mailboxes whose round is older than the charter's backlog (EM24 G-F110)


def quality(
    *,
    at: dt.datetime,
    last_rounds: Mapping[str, dt.datetime | None],  # pilot mailbox -> its last completed delta round
    exported_at: dt.datetime | None,  # the snapshot in force
    max_readmodel_minutes: int,
    delta_window: dt.timedelta,
    charter: Charter,
) -> Quality:
    """The numbers' own quality. A mailbox without a round is not fresh and counts against the coverage the charter
    asks for; no mailbox or no snapshot at all is stale, never a zero."""
    fresh = [code for code, last in last_rounds.items() if last is not None and at - last <= delta_window]
    coverage = len(fresh) / len(last_rounds) if last_rounds else 0.0
    ages = [at - last for last in last_rounds.values() if last is not None]
    backlog = max(0, int(max(ages, default=dt.timedelta(0)).total_seconds() // 60))
    age = max(0, int((at - exported_at).total_seconds() // 60)) if exported_at is not None else 0
    stale = (
        not last_rounds
        or exported_at is None
        or coverage < charter.min_coverage
        or age > max_readmodel_minutes
        or backlog > charter.max_backlog_minutes
    )
    late = tuple(
        sorted(
            c
            for c, last in last_rounds.items()
            if last is not None and int((at - last).total_seconds() // 60) > charter.max_backlog_minutes
        )
    )
    return Quality(round(coverage, 4), age, backlog, stale, tuple(sorted(set(last_rounds) - set(fresh))), late)


@dataclass(frozen=True, slots=True)
class Count:
    numerator: int
    denominator: int


def arrived(item: WorkItem) -> dt.datetime:
    """When a message arrived: its first delivery, not the moment V2 handled it."""
    return min(d.received_at for d in item.deliveries)


def _within(at: dt.datetime | None, span: tuple[dt.datetime, dt.datetime]) -> bool:
    return at is not None and span[0] <= at < span[1]


def _client_wait(item: WorkItem) -> bool:
    return any(h.to is State.WAITING_ON_US for h in item.history or [])


class Counter:
    """The counts of one metric for one set of work items, against the read model in force at the report."""

    def __init__(self, items: Sequence[WorkItem], readmodel: Mapping[str, Any], at: dt.datetime) -> None:
        self.items = items
        self.at = at
        branch = readmodel["branch"]["code"]
        jobs = [j for j in readmodel["jobs"] if j["branch_code"] == branch]
        self.mode_of = {str(j["job_number"]): str(j["mode"]) for j in jobs}
        shipments = [j for j in jobs if j["status"] == "open"]
        self.shipments = {m: sum(1 for j in shipments if j["mode"] == m) for m in MODES} | {"all": len(shipments)}

    def modes(self) -> tuple[str, ...]:
        """The modes this set of items has a linked job in, in the catalog's order."""
        seen = {self.mode_of.get(i.job) for i in self.items if i.job}
        return tuple(m for m in MODES if m in seen)

    def count(self, metric: str, mode: str, span: tuple[dt.datetime, dt.datetime]) -> Count:
        week = [i for i in self.items if _within(arrived(i), span)]
        if metric == PRIMARY:
            asked = [i for i in week if i.class_ is MessageClass.STATUS_INQUIRY]
            if mode != "all":
                asked = [i for i in asked if i.job is not None and self.mode_of.get(i.job) == mode]
            return Count(len(asked), self.shipments[mode])
        if metric == "share_linked_to_job":
            business = [i for i in week if i.class_ not in NOISE]
            return Count(sum(1 for i in business if i.job_resolution is JobResolution.RESOLVED), len(business))
        if metric == "client_waits_closed_by_phone":
            closed = [i for i in self.items if i.closure is not None and _within(i.closure.at, span) and _client_wait(i)]
            phone = ClosureMethod.PERSON_ANSWERED_BY_PHONE
            return Count(sum(1 for i in closed if i.closure is not None and i.closure.method is phone), len(closed))
        known = [i for i in self.items if arrived(i) < span[1]]
        if metric == "client_waits_overdue":
            waits = [i for i in known if i.state is State.WAITING_ON_US]
            return Count(sum(1 for i in waits if i.due_at is not None and i.due_at < self.at), len(waits))
        if metric == "requests_escalated":
            ours = [i for i in known if i.state in (State.WAITING_ON_THEM, State.ESCALATED)]
            return Count(sum(1 for i in ours if i.state is State.ESCALATED), len(ours))
        if metric == "review_items_overdue":
            review = [i for i in known if i.state is State.REVIEW and i.review is not None]
            return Count(sum(1 for i in review if i.review is not None and i.review.due_at < self.at), len(review))
        raise ScorecardError(f"the scorecard does not compute {metric}")


def _rate(c: Count | None, floor: int) -> float | None:
    if c is None or c.denominator < floor:
        return None
    return round(c.numerator / c.denominator, 6)


def _cells(doc: Mapping[str, Any] | None) -> dict[tuple[str, str, str], Count]:
    """The shown cells of a published scorecard, by metric, team and mode."""
    if doc is None:
        return {}
    return {
        (r["metric"], r["team_code"], r["mode"]): Count(int(r["numerator"]), int(r["denominator"]))
        for r in doc["rows"]
        if not r["suppressed"]
    }


def _pooled(cells: Sequence[Mapping[tuple[str, str, str], Count]], key: tuple[str, str, str]) -> Count | None:
    found = [c[key] for c in cells if key in c]
    return Count(sum(c.numerator for c in found), sum(c.denominator for c in found)) if found else None


def build(
    *,
    week: str,
    audience: str,
    zone_name: str,
    items: Iterable[WorkItem],
    team_of: Callable[[str], str | None],  # a mailbox code to its team, from config.v1 `mailboxes`
    readmodel: Mapping[str, Any],
    catalog: Mapping[str, Any],
    charter: Charter,
    q: Quality,
    at: dt.datetime,
    earlier: Mapping[str, Mapping[str, Any]] | None = None,  # week -> the scorecard published for it, this audience
) -> dict[str, Any]:
    """The week's scorecard for one audience, checked against `scorecard.v1` and the metric catalog."""
    minimum = {m["name"]: int(m["min_group"]) for m in catalog["metrics"]}
    missing = [m for m in COMPUTED if m not in minimum]
    if missing:
        raise ScorecardError(f"the metric catalog lacks {', '.join(missing)}")
    if audience not in charter.audiences:
        raise ScorecardError(f"the charter has no audience {audience}")
    on_time = at < weeks.due(week, zone_name) + ON_TIME
    metrics = [m for m in AUDIENCE_METRICS[audience] if on_time or m not in AT_REPORT]
    by_team: dict[str, list[WorkItem]] = {}
    comparison: list[WorkItem] = []
    for item in items:
        boxes = {d.mailbox_code for d in item.deliveries}
        if charter.comparison_mailbox in boxes:
            comparison.append(item)
        for team in sorted({t for t in map(team_of, boxes - {charter.comparison_mailbox}) if t is not None}):
            by_team.setdefault(team, []).append(item)
    span = weeks.bounds(week, zone_name)
    published = earlier or {}
    previous = _cells(published.get(weeks.shift(week, -1)))
    baseline = [_cells(published.get(w)) for w in charter.baseline_weeks if w < week]
    other = Counter(comparison, readmodel, at) if comparison else None
    rows: list[dict[str, Any]] = []
    for metric in metrics:
        floor = max(minimum[metric], charter.min_shipments) if metric == PRIMARY else minimum[metric]
        for team in sorted(by_team):
            counter = Counter(by_team[team], readmodel, at)
            hidden = q.stale or charter.teams.get(team, 0) < charter.min_group
            withheld = False  # a mode's cell of this team was suppressed: then its all-modes row is too (G-F90)
            for mode in (*counter.modes(), "all") if metric == PRIMARY else ("all",):
                c = counter.count(metric, mode, span)
                suppressed = hidden or c.denominator < floor or (mode == "all" and withheld)
                withheld = withheld or suppressed
                compared: dict[str, float | None] = {"shadow_weeks": None, "previous_week": None, "comparison_mailbox": None}
                if not suppressed:
                    key = (metric, team, mode)
                    compared["shadow_weeks"] = _rate(_pooled(baseline, key), floor)
                    compared["previous_week"] = _rate(previous.get(key), floor)
                    if other is not None:
                        compared["comparison_mailbox"] = _rate(other.count(metric, mode, span), floor)
                rows.append(
                    {
                        "metric": metric,
                        "team_code": team,
                        "mode": mode,
                        "numerator": None if suppressed else c.numerator,
                        "denominator": None if suppressed else c.denominator,
                        "suppressed": suppressed,
                        "comparison": compared,
                    }
                )
    doc: dict[str, Any] = {
        "schema_version": "scorecard.v1",
        "week": week,
        "window_id": f"{week}@{zone_name}",
        "audience": audience,
        "generated_at": at.isoformat(),
        "quality": {
            "capture_coverage": q.capture_coverage,
            "readmodel_age_minutes": q.readmodel_age_minutes,
            "backlog_minutes": q.backlog_minutes,
            "stale": q.stale,
        },
        "rows": rows,
        "claims": {"causal_claim_allowed": False, "charter_version": charter.charter_version},
        "not_measured": [*NOT_MEASURED, *(() if on_time else (LATE,))],
    }
    errors = contracts.check("scorecard.v1", doc, catalog)
    if errors:
        raise ScorecardError("; ".join(errors))
    return doc
