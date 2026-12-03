"""IN2 Capture (Design 2A.3, Engineering Standard 1.5, 4a): delta per folder and per page, a cursor that survives.

- The delta page is the unit of reading; the item is the unit of work. The cursor advances only after every item of
  the page is finished: handled, skipped as done, gone, or dead-lettered with what a person needs to find it.
- An item the pipeline fails on is read again with its page; when it fails a second time it is dead-lettered with its
  mailbox, folder, immutable ID and received time, finished, and the page goes on (C5 v4, EM20-17). Before C5 v4 the
  whole page was dead-lettered, and the cursor moved past items nobody had read. The failures count per message, not
  per change key (C5 v5, EM21 G-F80): a person who flags or categorizes it between two attempts does not reset them.
- A rejected delta token (`syncStateNotFound`, 410) starts a named full resynchronization; the journal dedupes.
- 429 returns the server's `Retry-After`; 503, a timeout or an abort mid-page leaves the cursor and reads the same
  page again, and the journal makes that re-probe harmless: no duplicate entry, no lost item.
- DeniedError permissions and any unknown error are alarms; the cursor stays where it is.
- The database unavailable (`StoreUnavailableError`: no connection, a deadlock victim, a lock wait past its limit, a
  refused sign-in) leaves the cursor too: it is never an item's fault, so it never counts as a crash and never
  dead-letters anything (EM20-14 to EM20-16). A commit whose reply was lost is safe: the journal skips the item if it
  did commit.
- A mailbox outside the registry is refused; a mailbox without a successful run within its window is an alarm,
  never a zero.
Items that left the folder (`@removed`) are skipped: V2 never deletes anything in return. An item whose message is gone
before its MIME is read (Graph `ErrorItemNotFound`) is finished and counted, and the worker raises `capture.gone`; any
other 404 is an unknown source error (EM19 G-F75).

One item, one transaction (C5 v3), and no Graph read inside it (C5 v4, EM19 G-F73): `prepare` reads the item's MIME and
the earlier texts of its thread first, with no transaction open, and returns the step that `atomic` then runs with the
item's journal entry, the pipeline's state and its proposals, so they commit together and no lock is held while Graph
answers. An item that crashes leaves nothing behind, not even its journal entry, and its retry meets the message as
new, never as another delivery of itself. `journal.done`, read before `prepare`, keeps a page read again from costing a
Graph read for what is finished.
"""

import datetime as dt
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from emh.inbound.ports import (
    ITEM_NOT_FOUND,
    CaptureError,
    CursorStore,
    DeniedError,
    GoneError,
    Item,
    Journal,
    MailReader,
    SyncStateNotFoundError,
    ThrottledError,
    TransientError,
)
from emh.ports.store import StoreUnavailableError

Step = Callable[[], None]


class RunStatus(StrEnum):
    ADVANCED = "advanced"  # a page done, more pages in this round
    COMPLETE = "complete"  # the round is done, the delta link is the cursor
    RETRY_AFTER = "retry_after"
    STAYED = "stayed"  # transient failure, the database unavailable or an item's first crash: the same page again later
    RESYNC = "resync"
    ALARM = "alarm"


@dataclass(frozen=True, slots=True)
class RunResult:
    status: RunStatus
    handled: int = 0
    skipped: int = 0  # duplicates the journal already finished, and removals
    retry_after: float | None = None
    reason: str | None = None
    oldest: str | None = None  # the receivedDateTime of the oldest item handled, for the lag metric (C5)
    dead: int = 0  # items dead-lettered on this page (each a row with what a person needs to find it)
    gone: int = 0  # items whose message was gone before its MIME was read


@dataclass(slots=True)
class _Tally:
    handled: int = 0
    skipped: int = 0
    dead: int = 0
    gone: int = 0
    oldest: str | None = None

    def result(self, status: RunStatus, *, reason: str | None = None, retry_after: float | None = None) -> RunResult:
        return RunResult(status, self.handled, self.skipped, retry_after, reason, self.oldest, self.dead, self.gone)


def crash_key(item: Item) -> str:
    """The key an item's crashes are counted under (the SQL store keeps its SHA-256): the message's immutable ID alone.

    A new change key is another attempt at the same message (EM21 G-F80). Keyed by the change key too, a poison message
    that someone flags or categorizes between two attempts started a new count each time, never reached its dead
    letter and held its page, with no alarm but the freshness of the round. A version that changes after its dead
    letter and fails again is dead-lettered at once, as that version, because its message already failed twice.
    """
    return f"item:{item.immutable_id}"


@dataclass(slots=True)
class Capture:
    reader: MailReader
    journal: Journal
    cursors: CursorStore
    registry: Mapping[str, str]  # mailbox business code -> the source's mailbox ID (GUID), from configuration
    handle: Callable[[str, Item], None] | None = None  # the pipeline in one step, inside the item's transaction
    atomic: Callable[[], AbstractContextManager[object]] = nullcontext  # the store's transaction, one per item
    prepare: Callable[[str, Item], Step] | None = None  # the Graph reads first, outside it; returns the step (G-F73)
    max_item_crashes: int = 2  # receiving.v1 `max_page_crashes`
    resyncs: int = 0

    def __post_init__(self) -> None:
        if (self.handle is None) == (self.prepare is None):
            raise TypeError("capture takes the pipeline as `handle` or as `prepare`, one of them")

    def run_page(self, mailbox_code: str, folder: str) -> RunResult:
        """Read and handle one delta page of one folder."""
        mailbox = self.registry.get(mailbox_code)
        tally = _Tally()
        if mailbox is None:
            return tally.result(RunStatus.ALARM, reason="mailbox_not_registered")
        try:
            link = self.cursors.get(mailbox_code, folder)
            page = self.reader.delta_page(mailbox, folder, link)
        except SyncStateNotFoundError:
            self.resyncs += 1
            try:
                self.cursors.set(mailbox_code, folder, None)
            except StoreUnavailableError:
                return tally.result(RunStatus.STAYED, reason="store_unavailable")
            return tally.result(RunStatus.RESYNC, reason=f"resync:{mailbox_code}/{folder}:{self.resyncs}")
        except (CaptureError, StoreUnavailableError) as exc:
            return _interrupted(exc, tally)
        for item in page.items:
            stop = self._item(mailbox_code, folder, item, tally)
            if stop is not None:
                return stop
        try:
            self.cursors.set(mailbox_code, folder, page.next_link or page.delta_link)
        except StoreUnavailableError:  # the items are finished; the page is read again and the journal skips them
            return tally.result(RunStatus.STAYED, reason="store_unavailable")
        return tally.result(RunStatus.ADVANCED if page.next_link is not None else RunStatus.COMPLETE)

    def _step(self, mailbox_code: str, item: Item) -> Step:
        if self.prepare is not None:
            return self.prepare(mailbox_code, item)
        handle = cast("Callable[[str, Item], None]", self.handle)  # __post_init__ holds that it is set
        return lambda: handle(mailbox_code, item)

    def _item(self, mailbox_code: str, folder: str, item: Item, tally: _Tally) -> RunResult | None:
        """One item; the result when the page stops here."""
        if item.removed:
            tally.skipped += 1
            return None
        try:
            if self.journal.done(mailbox_code, item):
                tally.skipped += 1
                return None
            step = self._step(mailbox_code, item)
            with self.atomic():  # the journal entry, the state and the proposals commit together, or nothing does
                fresh = self.journal.begin(mailbox_code, item)
                if fresh:
                    step()
                    self.journal.finish(mailbox_code, item)
        except GoneError as exc:
            if exc.code != ITEM_NOT_FOUND:
                return _interrupted(exc, tally)
            return self._gone(mailbox_code, item, tally)
        except (CaptureError, StoreUnavailableError) as exc:
            return _interrupted(exc, tally)
        except Exception:  # the pipeline failed on this item: counted, and dead-lettered the second time
            return self._crashed(mailbox_code, folder, item, tally)
        if not fresh:
            tally.skipped += 1
            return None
        tally.handled += 1
        if item.received_at and (tally.oldest is None or item.received_at < tally.oldest):
            tally.oldest = item.received_at
        return None

    def _gone(self, mailbox_code: str, item: Item, tally: _Tally) -> RunResult | None:
        """Deleted or moved out of the mailbox before its MIME was read: finished, counted, and an alarm for the run."""
        try:
            with self.atomic():
                if self.journal.begin(mailbox_code, item):
                    self.journal.finish(mailbox_code, item)
        except StoreUnavailableError:
            return tally.result(RunStatus.STAYED, reason="store_unavailable")
        tally.gone += 1
        return None

    def _crashed(self, mailbox_code: str, folder: str, item: Item, tally: _Tally) -> RunResult | None:
        key = crash_key(item)
        try:
            self.cursors.crash(mailbox_code, folder, key)
            if self.cursors.crashes(mailbox_code, folder, key) < self.max_item_crashes:
                return tally.result(RunStatus.STAYED, reason="item_crashed")
            with self.atomic():  # the dead letter and the finished entry together: the page goes on past this item
                written = self.journal.begin(mailbox_code, item)
                if written:  # another session may have finished it meanwhile: then it needs no dead letter
                    self.journal.dead_letter(mailbox_code, folder, item, "item_crashed_twice")
                    self.journal.finish(mailbox_code, item)
        except StoreUnavailableError:
            return tally.result(RunStatus.STAYED, reason="store_unavailable")
        if written:
            tally.dead += 1
        else:
            tally.skipped += 1
        return None

    def run_round(self, mailbox_code: str, folder: str, max_pages: int = 1000) -> list[RunResult]:
        """Pages until the round completes or a page does not advance."""
        results: list[RunResult] = []
        for _ in range(max_pages):
            result = self.run_page(mailbox_code, folder)
            results.append(result)
            if result.status is not RunStatus.ADVANCED:
                break
        return results


def _interrupted(exc: Exception, tally: _Tally) -> RunResult:
    """A failure of the source or the database: the cursor stays, nothing counts as a crash."""
    if isinstance(exc, ThrottledError):
        return tally.result(RunStatus.RETRY_AFTER, reason="throttled", retry_after=exc.retry_after)
    if isinstance(exc, TransientError):
        return tally.result(RunStatus.STAYED, reason="transient")
    if isinstance(exc, StoreUnavailableError):
        return tally.result(RunStatus.STAYED, reason="store_unavailable")
    if isinstance(exc, DeniedError):
        return tally.result(RunStatus.ALARM, reason="denied")
    return tally.result(RunStatus.ALARM, reason="unknown_source_error")


def freshness_alarms(
    last_success: Mapping[str, dt.datetime | None], registry: Mapping[str, str], now: dt.datetime, window: dt.timedelta
) -> list[str]:
    """Registered mailboxes without a successful delta run within the window: an alarm each, never a zero."""
    out = []
    for code in sorted(registry):
        last = last_success.get(code)
        if last is None or now - last > window:
            out.append(code)
    return out
