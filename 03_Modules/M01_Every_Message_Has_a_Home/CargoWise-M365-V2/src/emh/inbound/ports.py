"""Ports of the receiving end (Engineering Standard 1.1): what capture needs from a mail source and a store.

The Graph read adapter (`emh.adapters.graph`) and the in-memory store (`emh.adapters.memory`) implement them; the
SQL store follows with increment C3. Errors are typed, so capture decides by kind, never by message text.
"""

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Item:
    """One entry of a delta page: metadata only, read once."""

    immutable_id: str  # compared case-sensitively (EM08-12)
    change_key: str
    received_at: str
    removed: bool = False  # the item left the folder; V2 never deletes anything in return


@dataclass(frozen=True, slots=True)
class Page:
    items: tuple[Item, ...]
    next_link: str | None  # another page of this round
    delta_link: str | None  # the round is complete; the cursor for the next round


class CaptureError(Exception):
    """A typed failure of the mail source."""


class ThrottledError(CaptureError):
    def __init__(self, retry_after: float) -> None:
        super().__init__(f"throttled for {retry_after} s")
        self.retry_after = retry_after


class TransientError(CaptureError):
    """503, a timeout or an abort mid-page: the same page is read again later."""


class SyncStateNotFoundError(CaptureError):
    """A rejected delta token (410): a named full resynchronization follows (F13)."""


class DeniedError(CaptureError):
    """403: permissions changed; an alarm, the cursor stays."""


class UnknownSourceError(CaptureError):
    """Anything else: an alarm, the cursor stays."""


ITEM_NOT_FOUND = "ErrorItemNotFound"  # Graph's error code for a message that is not in the mailbox (any more)


class GoneError(UnknownSourceError):
    """404, with Graph's error code (only the code is read, R3). Re-reading an earlier text of a thread takes any 404 as
    unknown (ADR-019). For the item being captured, `ErrorItemNotFound` means it was deleted or moved out of the mailbox
    before its MIME was read: capture finishes it with the alarm `capture.gone` (EM19 G-F75). Every other 404 stays an
    unknown source error: an alarm, and the cursor stays."""

    def __init__(self, code: str) -> None:
        super().__init__(f"404 {code}")
        self.code = code


class ConflictError(CaptureError):
    """409: the target already holds a conflicting object, such as a subscription for the same resource and change type."""


class MailReader(Protocol):
    def delta_page(self, mailbox: str, folder: str, link: str | None) -> Page: ...

    def mime(self, mailbox: str, immutable_id: str, max_bytes: int) -> bytes | None: ...


class Journal(Protocol):
    def done(self, mailbox: str, item: Item) -> bool:
        """Whether the item is finished, read without a lock: capture asks before it reads anything from Graph, so a
        page read again costs no Graph read for what is done. `begin`, in the item's transaction, decides."""
        ...

    def begin(self, mailbox: str, item: Item) -> bool:
        """Record the item; True if it still needs handling (new, or recorded but not finished)."""
        ...

    def finish(self, mailbox: str, item: Item) -> None: ...

    def dead_letter(self, mailbox: str, folder: str, item: Item, reason: str) -> None:
        """Record an item the pipeline failed on twice, with what a person needs to find the message: the mailbox, the
        folder, its immutable ID and its received time (C5 v4, EM20-17). The item is then finished like any other."""
        ...


class CursorStore(Protocol):
    """A folder's cursor (its delta link), and the crashes of items by their key (`emh.inbound.capture.crash_key`)."""

    def get(self, mailbox: str, folder: str) -> str | None: ...

    def set(self, mailbox: str, folder: str, link: str | None) -> None: ...

    def crashes(self, mailbox: str, folder: str, key: str | None) -> int: ...

    def crash(self, mailbox: str, folder: str, key: str | None) -> None: ...


class DeltaRuns(Protocol):
    """When each folder's last delta round completed (C5): the source of `capture.no_delta` and of the delta age."""

    def completed(self, mailbox: str, folder: str, at: dt.datetime) -> None:
        """Record a completed round; a time earlier than the one stored is ignored."""
        ...

    def last(self, mailbox: str, folders: Sequence[str]) -> dt.datetime | None:
        """The oldest of the folders' last rounds, or None while one of them has never completed."""
        ...
