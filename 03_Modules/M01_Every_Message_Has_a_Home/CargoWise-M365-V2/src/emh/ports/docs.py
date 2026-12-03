"""Read ports for documents (Design 2A.12, 4.1): the documents of a CargoWise job in eDocs, and a SharePoint library.

Both only read. eDocs stays a `SIMULATION` until WiseTech confirms a supported interface for list, attach, hash,
token and reversal (ENT2, EM08-Q13): an implementation says so in `simulation`, and a test fails if the mark is
missing. A document reaches eDocs only through the effect `edocs.attach` and the outbox. SharePoint has no write
effect in the pilot, so a controlled document is only proposed to document control (EM03 F02).
"""

from dataclasses import dataclass
from typing import Protocol

SIMULATION = "SIMULATION"


@dataclass(frozen=True, slots=True)
class FiledDocument:
    """A document at a job, as eDocs lists it: its hash, its record type and the token of the action that filed it."""

    sha256: str
    record_type: str
    token: str | None  # the key label of V2's action; None for a document a person filed


class EdocsReader(Protocol):
    simulation: str  # SIMULATION until ENT2 and EM08-Q13 are settled

    def documents(self, job: str) -> tuple[FiledDocument, ...]:
        """Every document at the job, in the order eDocs lists them; nothing is written."""
        ...


@dataclass(frozen=True, slots=True)
class LibraryDocument:
    """A controlled document in a SharePoint library, found by its document-control number."""

    key: str  # the document-control number, such as YARD-SOP-17
    current: int  # the published version
    versions: tuple[int, ...]  # every version the history keeps, oldest first
    pending: int | None  # a version waiting for document control's approval, if any


class LibraryReader(Protocol):
    def find(self, key: str) -> LibraryDocument | None:
        """The document with this number, or None; more than one is the adapter's error, never a guess."""
        ...
