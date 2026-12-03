"""The filing journal (Design 4.1 «Evidence»; EM03 F08): metadata only, appended and never changed.

An entry names a work item or a job, what was proposed, kept or decided, and the hash of the document, message or
locator it is about. It holds no content, no address and no person. A correction is a new entry that names the one
it supersedes; an entry is superseded at most once, so the current state is a chain, never a rewrite.
"""

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class EntryKind(StrEnum):
    PROPOSAL = "proposal"  # a record or a move was proposed
    KEPT = "kept"  # a copy stays where it is, with the reason
    REVIEW = "review"  # held for a person, with the candidates
    DECISION = "decision"  # a person decided
    APPROVAL = "approval"  # an owner must approve before the record is current (AP, document control)
    RECEIPT = "receipt"  # one more delivery or receipt of a document already filed
    LOCATOR = "locator"  # a verified locator of an item V2 cannot read, such as the in-place archive
    CORRECTION = "correction"  # supersedes an earlier entry


@dataclass(frozen=True, slots=True)
class JournalEntry:
    kind: EntryKind
    code: str  # a reason or record code from a closed list, never free text
    at: dt.datetime
    workitem_id: str | None = None
    job: str | None = None
    mailbox_code: str | None = None  # the copy an entry is about
    data_type: str | None = None
    key_label: str | None = None  # the action the entry is about
    ref_hash: str | None = None  # SHA-256 of the document, message, reference or locator
    supersedes: int | None = None


class FilingJournal(Protocol):
    def append(self, entry: JournalEntry) -> int:
        """Append one entry and return its number. A correction must name an entry that nothing superseded yet."""
        ...

    def entries(self, *, workitem_id: str | None = None, job: str | None = None) -> list[tuple[int, JournalEntry]]:
        """Entries in the order they were appended, for one work item or one job."""
        ...

    def current(self, *, workitem_id: str | None = None, job: str | None = None) -> list[tuple[int, JournalEntry]]:
        """The entries that no correction superseded."""
        ...


class Episodes(Protocol):
    """Fail-open episodes per mailbox (M25, EM16 G-F51), shared by every process through the store.

    An episode opens once while the review list of a mailbox is overdue and closes when it is back within its deadline;
    an episode is closed, never removed, so the list of episodes is the record of every fail-open.
    """

    def open_episode(self, mailbox: str, at: dt.datetime) -> bool:
        """Open an episode for the mailbox; True only for the call that opened it, False while one is open."""
        ...

    def close_episode(self, mailbox: str, at: dt.datetime) -> bool:
        """Close the open episode of the mailbox; True only for the call that closed it."""
        ...
