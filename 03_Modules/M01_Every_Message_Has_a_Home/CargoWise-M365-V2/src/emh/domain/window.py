"""Window IDs (Design 3.3): one function, ISO week or calendar day in the branch zone, closed-open.

`2026-W49@America/Chicago` is the ISO week; `2026-12-01@America/Chicago` is a day; `none` has no window.
Instants must be timezone-aware. The zone must be a canonical IANA name from `CANONICAL_ZONES` and exist in the
system's time-zone database. An alias such as `US/Central` is refused: it is the same clock as `America/Chicago`
under a second name, so it would give one week a second window ID and one fact a second action key (EM09 G-C07).
"""

import datetime as dt
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from emh.domain.errors import DomainError

NONE = "none"
# ASCII digits and a full match only: `\d` took any decimal digit and `$` a final line break (C-04).
_WEEK = re.compile(r"([0-9]{4})-W(0[1-9]|[1-4][0-9]|5[0-3])@(.+)")
_DAY = re.compile(r"([0-9]{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01]))@(.+)")


# Branch zones as data: canonical names only. A new branch zone is a new entry here, never an alias.
CANONICAL_ZONES: frozenset[str] = frozenset(
    {
        "America/Chicago", "America/New_York", "America/Denver", "America/Phoenix", "America/Los_Angeles",
        "America/Anchorage", "Pacific/Honolulu", "America/Puerto_Rico", "America/Toronto", "America/Vancouver",
        "America/Edmonton", "America/Winnipeg", "America/Regina", "America/Halifax", "America/St_Johns",
        "America/Mexico_City", "America/Monterrey", "America/Tijuana", "America/Cancun", "America/Merida",
        "America/Chihuahua", "America/Hermosillo", "America/Mazatlan", "America/Sao_Paulo", "America/Bogota",
        "America/Lima", "America/Santiago", "America/Panama", "Europe/Zurich", "Europe/London", "Europe/Berlin",
        "Europe/Paris", "Europe/Madrid", "Europe/Amsterdam", "Europe/Rome", "Asia/Shanghai", "Asia/Hong_Kong",
        "Asia/Singapore", "Asia/Kolkata", "Asia/Dubai", "Asia/Tokyo", "Australia/Sydney", "Africa/Johannesburg",
    }
)  # fmt: skip


@lru_cache(maxsize=1)
def _zones() -> frozenset[str]:
    return CANONICAL_ZONES & frozenset(available_timezones())


def zone(name: str) -> ZoneInfo:
    if name not in _zones():
        raise DomainError("window.zone", f"not a canonical branch zone: {name!r}")
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:  # pragma: no cover - guarded by the set above
        raise DomainError("window.zone", f"unknown time zone {name!r}") from exc


def _aware(at: dt.datetime) -> dt.datetime:
    if at.tzinfo is None or at.utcoffset() is None:
        raise DomainError("window.naive", "instant must be timezone-aware")
    return at


def window_id(at: dt.datetime, zone_name: str, granularity: Literal["week", "day"]) -> str:
    local = _aware(at).astimezone(zone(zone_name))
    if granularity == "week":
        year, week, _ = local.isocalendar()
        return f"{year:04d}-W{week:02d}@{zone_name}"
    return f"{local.date().isoformat()}@{zone_name}"


@dataclass(frozen=True, slots=True)
class Window:
    kind: Literal["week", "day"]
    first_day: dt.date
    zone_name: str

    @property
    def days(self) -> int:
        return 7 if self.kind == "week" else 1

    def start(self) -> dt.datetime:
        return dt.datetime.combine(self.first_day, dt.time(0), tzinfo=zone(self.zone_name))

    def end(self) -> dt.datetime:
        last = self.first_day + dt.timedelta(days=self.days)
        return dt.datetime.combine(last, dt.time(0), tzinfo=zone(self.zone_name))

    def contains(self, at: dt.datetime) -> bool:
        """Closed-open: start <= at < end, compared as instants."""
        instant = _aware(at)
        return self.start() <= instant < self.end()

    def ident(self) -> str:
        if self.kind == "week":
            year, week, _ = self.first_day.isocalendar()
            return f"{year:04d}-W{week:02d}@{self.zone_name}"
        return f"{self.first_day.isoformat()}@{self.zone_name}"


def parse(window: str) -> Window | None:
    """Parse and check a window ID. `none` gives None. A week that does not exist in its year is refused."""
    if window == NONE:
        return None
    m = _WEEK.fullmatch(window)
    if m:
        year, week, zone_name = int(m.group(1)), int(m.group(2)), m.group(3)
        zone(zone_name)
        try:
            first = dt.date.fromisocalendar(year, week, 1)
        except ValueError as exc:
            raise DomainError("window.week", f"{year} has no ISO week {week}") from exc
        return Window("week", first, zone_name)
    m = _DAY.fullmatch(window)
    if m:
        zone(m.group(2))
        try:
            day = dt.date.fromisoformat(m.group(1))
        except ValueError as exc:
            raise DomainError("window.day", f"no such day {m.group(1)}") from exc
        return Window("day", day, m.group(2))
    raise DomainError("window.format", f"not a window ID: {window!r}")


def check(window: str) -> list[str]:
    """The domain check used by contracts: empty list if the window is real."""
    try:
        parse(window)
    except DomainError as exc:
        return [str(exc)]
    return []
