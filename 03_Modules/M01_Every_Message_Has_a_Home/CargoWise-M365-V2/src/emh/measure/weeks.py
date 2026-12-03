"""ISO weeks in the branch zone, and when a week's Monday Scorecard is due (Design 6.4; ENT19; F45, EM08-82).

A week's report is due at Monday 08:00 in the branch zone of the week after it: the first Monday morning on which the
week is complete. The timer runs in UTC, because Flex Consumption on Linux does not support `WEBSITE_TIME_ZONE`; this
module computes the local Monday morning, so a change of daylight-saving time moves the UTC time and never the local
one. A run that comes late, or after an outage, finds every week whose report is due, oldest first, and none falls
away however long the outage was (EM22 G-F83); the sweeper records a few per run and the rest in the next. A week is
never published twice, because its action key refuses a second row (`emh.measure.publish`).
"""

import datetime as dt

from emh.domain import window

DUE_LOCAL = dt.time(8, 0)  # Monday 08:00 in the branch zone (Design 6.4)


def monday(week: str) -> dt.date:
    """The Monday of an ISO week written `2026-W49`."""
    return dt.date.fromisocalendar(int(week[:4]), int(week[6:]), 1)


def name(day: dt.date) -> str:
    year, number, _ = day.isocalendar()
    return f"{year}-W{number:02d}"


def bounds(week: str, zone_name: str) -> tuple[dt.datetime, dt.datetime]:
    """The week as an instant range, closed-open, in UTC: Monday 00:00 to the next Monday 00:00 in the branch zone."""
    tz = window.zone(zone_name)
    first = monday(week)
    start = dt.datetime.combine(first, dt.time(0), tz)
    end = dt.datetime.combine(first + dt.timedelta(days=7), dt.time(0), tz)
    return start.astimezone(dt.UTC), end.astimezone(dt.UTC)


def due(week: str, zone_name: str) -> dt.datetime:
    """When the week's report is due: Monday 08:00 in the branch zone of the following week, in UTC."""
    return dt.datetime.combine(monday(week) + dt.timedelta(days=7), DUE_LOCAL, window.zone(zone_name)).astimezone(dt.UTC)


def week_of(at: dt.datetime, zone_name: str) -> str:
    return window.window_id(at, zone_name, "week").split("@")[0]


def shift(week: str, weeks: int) -> str:
    return name(monday(week) + dt.timedelta(days=7 * weeks))


def reportable(at: dt.datetime, zone_name: str, first_week: str) -> list[str]:
    """Every week from `first_week` whose report is due at `at`, oldest first."""
    weeks: list[str] = []
    week = first_week
    while due(week, zone_name) <= at:
        weeks.append(week)
        week = shift(week, 1)
    return weeks
