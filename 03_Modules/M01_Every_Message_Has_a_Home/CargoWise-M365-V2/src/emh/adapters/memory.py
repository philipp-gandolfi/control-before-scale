"""In-memory journal and cursor store for capture: the offline twin of the SQL store (Azure SQL in C3, SQLite for the
demo). The journal is append-only: an entry is recorded once per item and change, and only marked finished."""

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass, field

from emh.inbound.ports import Item


@dataclass(slots=True)
class MemoryJournal:
    entries: dict[tuple[str, str, str], bool] = field(default_factory=dict)  # (mailbox, id, change key) -> finished
    dead_letters: list[tuple[str, str, str, str, str]] = field(default_factory=list)  # mailbox, folder, id, received, why

    def done(self, mailbox: str, item: Item) -> bool:
        return self.entries.get((mailbox, item.immutable_id, item.change_key), False)

    def begin(self, mailbox: str, item: Item) -> bool:
        key = (mailbox, item.immutable_id, item.change_key)
        if key not in self.entries:
            self.entries[key] = False
        return not self.entries[key]

    def finish(self, mailbox: str, item: Item) -> None:
        self.entries[(mailbox, item.immutable_id, item.change_key)] = True

    def dead_letter(self, mailbox: str, folder: str, item: Item, reason: str) -> None:
        self.dead_letters.append((mailbox, folder, item.immutable_id, item.received_at, reason))


@dataclass(slots=True)
class MemoryCursors:
    links: dict[tuple[str, str], str | None] = field(default_factory=dict)
    crash_counts: dict[tuple[str, str, str | None], int] = field(default_factory=dict)

    def get(self, mailbox: str, folder: str) -> str | None:
        return self.links.get((mailbox, folder))

    def set(self, mailbox: str, folder: str, link: str | None) -> None:
        self.links[(mailbox, folder)] = link

    def crashes(self, mailbox: str, folder: str, key: str | None) -> int:
        return self.crash_counts.get((mailbox, folder, key), 0)

    def crash(self, mailbox: str, folder: str, key: str | None) -> None:
        counted = (mailbox, folder, key)
        self.crash_counts[counted] = self.crash_counts.get(counted, 0) + 1


class MemoryEpisodes:
    """Fail-open episodes in memory, for one process and the tests (the SQL store shares them between processes)."""

    def __init__(self) -> None:
        self.log: list[tuple[str, dt.datetime, dt.datetime | None]] = []

    def open_episode(self, mailbox: str, at: dt.datetime) -> bool:
        if any(m == mailbox and closed is None for m, _o, closed in self.log):
            return False
        self.log.append((mailbox, at, None))
        return True

    def close_episode(self, mailbox: str, at: dt.datetime) -> bool:
        for i, (m, opened, closed) in enumerate(self.log):
            if m == mailbox and closed is None:
                self.log[i] = (m, opened, at)
                return True
        return False


@dataclass(slots=True)
class MemoryDeltaRuns:
    """The `DeltaRuns` port in memory (C5)."""

    rounds: dict[tuple[str, str], dt.datetime] = field(default_factory=dict)

    def completed(self, mailbox: str, folder: str, at: dt.datetime) -> None:
        before = self.rounds.get((mailbox, folder))
        self.rounds[(mailbox, folder)] = at if before is None else max(before, at)

    def last(self, mailbox: str, folders: Sequence[str]) -> dt.datetime | None:
        found = [self.rounds.get((mailbox, f)) for f in folders]
        if not found or any(f is None for f in found):
            return None
        return min(f for f in found if f is not None)
