"""Counting notices (Design 1.4): in the pilot CargoWise is the only emitter; V2 creates no notice rows and counts
afterwards from the read model.

- A repeated read-model row with the same fact identity increments the sent count by zero.
- A new ETA is a new fact and counts as a new notice.
- A row without a job or a trigger cannot name its fact: it is counted as unknown, never as sent.
- A notice whose dispatch failed is counted apart.
- The job is read without surrounding spaces, and a time written with `-00:00` is read in the branch zone (U16), so one
  instant written two ways is one fact (EM14 G-F28).
- Without a reported time, a second notice for the same job and trigger is a repeat. That is the point of counting:
  CargoWise sending the same news twice. A real second event on the same trigger needs the trigger's own time in the
  export, which is a question for the export definition (EM14 G-F29, not adopted).

`check_matrix` refuses a matrix with two emitters for one event, V2 as an emitter, or a critical event that a digest
could swallow (Design 1.3). Events, emitters and timings are compared without case or surrounding spaces (G-F27).
"""

import datetime as dt
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from emh.domain import timestamps
from emh.domain.errors import DomainError

FAILED = frozenset({"failed", "bounced", "rejected"})
CRITICAL = frozenset({"customs_hold", "demurrage_risk", "cutoff_missed"})
PILOT_EMITTER = "cargowise"


@dataclass(frozen=True, slots=True)
class NoticeCount:
    sent: int
    repeats: int
    failed: int
    unknown: int
    by_topic: Mapping[str, int]
    by_channel: Mapping[str, int]


def fact_identity(notice: Mapping[str, Any], zone: dt.tzinfo | None = None) -> str | None:
    """`job:{job}|{trigger}:{instant}`: the job, the triggering milestone and the reported time in UTC when it parses."""
    job, trigger = str(notice.get("job") or "").strip(), str(notice.get("trigger_milestone") or "").strip()
    if not job or not trigger:
        return None
    eta = notice.get("reported_eta")
    value = "none"
    if isinstance(eta, str):
        try:
            value = timestamps.parse_date_time(eta, local_zone=zone).astimezone(dt.UTC).isoformat()
        except (ValueError, DomainError):
            value = eta  # an unreadable time still separates facts by its text
    return f"job:{job}|{trigger}:{value}"


def count(readmodel: Mapping[str, Any]) -> NoticeCount:
    zone = _branch_zone(readmodel)
    seen: set[str] = set()
    repeats = failed = unknown = 0
    topics: Counter[str] = Counter()
    channels: Counter[str] = Counter()
    for job in readmodel.get("jobs", []):
        for notice in job.get("recent_proactive_notifications") or []:
            if notice.get("dispatch_result") in FAILED:
                failed += 1
                continue
            identity = fact_identity(notice, zone)
            if identity is None:
                unknown += 1
                continue
            if identity in seen:
                repeats += 1
                continue
            seen.add(identity)
            topics[str(notice.get("topic") or "unknown")] += 1
            channels[str(notice.get("channel") or "unknown")] += 1
    return NoticeCount(len(seen), repeats, failed, unknown, dict(topics), dict(channels))


def check_matrix(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    errors: list[str] = []
    emitters: dict[str, set[str]] = {}
    for row in rows:
        event, emitter, timing = (_word(row.get(k)) for k in ("event", "emitter", "timing"))
        emitters.setdefault(event, set()).add(emitter)
        if emitter != PILOT_EMITTER:
            errors.append(f"{event}: the emitter in the pilot is CargoWise, not {emitter}")
        if event in CRITICAL and timing != "immediate":
            errors.append(f"{event}: a critical event is sent at once; no digest may swallow it")
    errors += [f"{event}: two emitters" for event, found in sorted(emitters.items()) if len(found) > 1]
    return errors


def _word(value: object) -> str:
    return "" if value is None else str(value).strip().casefold()


def _branch_zone(readmodel: Mapping[str, Any]) -> dt.tzinfo | None:
    """The branch zone for times written with `-00:00` (U16); none when the read model names no valid zone."""
    name = (readmodel.get("branch") or {}).get("time_zone")
    try:
        return ZoneInfo(name) if isinstance(name, str) else None
    except (ZoneInfoNotFoundError, ValueError):
        return None
