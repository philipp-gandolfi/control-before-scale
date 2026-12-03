"""Controlled documents for a SharePoint library (EM03 F02; filing matrix row `controlled_documents`).

A branch procedure under document control carries its number and version, such as `YARD-SOP-17 v3`. V2 finds the
number in the subject or in an attachment name, in memory, reads the library, and proposes. Document control
approves and publishes: after approval the new version is current and the old one stays in the version history.
V2 writes nothing to SharePoint in the pilot, so the outcome is a proposal and a journal line, never a row.

The number pattern is MODEL until Kinward Freight's document control confirms its scheme. Two different numbers in one
message are a question for a person, never a guess.
"""

import datetime as dt
import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from emh.ports.docs import LibraryReader
from emh.ports.journal import EntryKind, JournalEntry

PATTERN = re.compile(r"(?<![A-Za-z0-9-])([A-Z]{2,8}-SOP-[0-9]{1,4})\s+v(?:ersion\s*)?([0-9]{1,3})(?![A-Za-z0-9])", re.IGNORECASE)
Action = Literal["new_document", "new_version", "already_current", "older_than_current", "already_pending", "several_numbers"]


@dataclass(frozen=True, slots=True)
class ControlledKey:
    key: str
    version: int


@dataclass(frozen=True, slots=True)
class ControlledProposal:
    action: Action
    key: str | None
    version: int | None
    current: int | None  # the library's current version, if the document exists
    journal: tuple[JournalEntry, ...]
    approvals: tuple[str, ...] = ("document_control",)


def find(texts: Iterable[str], pattern: re.Pattern[str] = PATTERN) -> list[ControlledKey]:
    """Every distinct document-control number with its version, upper case, in order of first appearance."""
    found: list[ControlledKey] = []
    for text in texts:
        for m in pattern.finditer(text):
            key = ControlledKey(m.group(1).upper(), int(m.group(2)))
            if key not in found:
                found.append(key)
    return found


def propose(
    found: list[ControlledKey], library: LibraryReader, *, workitem_id: str, at: dt.datetime
) -> ControlledProposal | None:
    """What document control should do with the version this message carries; None if it carries no number."""
    if not found:
        return None

    def entry(code: str, key: str | None = None) -> JournalEntry:
        ref = None if key is None else hashlib.sha256(key.encode("utf-8")).hexdigest()
        return JournalEntry(EntryKind.APPROVAL, code, at, workitem_id=workitem_id, data_type="controlled_documents", ref_hash=ref)

    if len(found) > 1:  # two numbers, or one number with two versions
        return ControlledProposal("several_numbers", None, None, None, (entry("several_numbers"),))
    key = found[0]
    doc = library.find(key.key)
    action: Action
    if doc is None:
        action = "new_document"
    elif doc.pending is not None and doc.pending >= key.version:
        action = "already_pending"
    elif key.version > doc.current:
        action = "new_version"
    elif key.version == doc.current:
        action = "already_current"
    else:
        action = "older_than_current"
    current = None if doc is None else doc.current
    return ControlledProposal(action, key.key, key.version, current, (entry(action, f"{key.key}|v{key.version}"),))
