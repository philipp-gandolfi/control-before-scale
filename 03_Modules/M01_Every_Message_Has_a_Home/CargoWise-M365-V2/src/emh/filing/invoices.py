"""Supplier invoice versions in the AP register (EM03 F03, F04): every version is kept, AP makes one current.

V2 proposes every version of a supplier invoice to AP and journals its hash under the invoice's key (`ap_register`,
`ap_invoice_key`). AP decides which version is current: a promotion is a journal decision, and withdrawing it is a
correction that supersedes the promotion, so the version before it is current again. No version is ever removed or
overwritten, and V2 disposes of nothing, so a legal hold is kept by construction; it governs disposition, which is
Records Management's, not the promotion, which is AP's (EM03 F04).

Versions are found per job, because the journal is read by work item or by job.
"""

import datetime as dt
from collections.abc import Sequence

from emh.domain.errors import DomainError
from emh.ports.journal import EntryKind, JournalEntry

Entries = Sequence[tuple[int, JournalEntry]]


def versions(entries: Entries, key_hash: str) -> tuple[str, ...]:
    """The document hashes filed under one supplier invoice key, in the order they were journaled."""
    items = {e.workitem_id for _, e in entries if e.code == "ap_invoice_key" and e.ref_hash == key_hash}
    found = (e.ref_hash for _, e in entries if e.code == "ap_register" and e.workitem_id in items and e.ref_hash)
    return tuple(dict.fromkeys(found))


def promote(entries: Entries, key_hash: str, revision: str, *, job: str, workitem_id: str, at: dt.datetime) -> JournalEntry:
    """AP's decision that `revision` is the current version; the others stay, superseded by nothing."""
    if revision not in versions(entries, key_hash):
        raise DomainError("ap.promote", "only a version filed under this invoice key can be made current")
    return JournalEntry(
        EntryKind.DECISION, "ap_promoted", at, workitem_id=workitem_id, job=job, data_type="supplier_invoices", ref_hash=revision
    )


def withdraw(promotion: int, entry: JournalEntry, *, at: dt.datetime) -> JournalEntry:
    """The correction that withdraws a promotion: the version current before it is current again."""
    if (entry.kind, entry.code) != (EntryKind.DECISION, "ap_promoted"):
        raise DomainError("ap.withdraw", "only a promotion is withdrawn")
    return JournalEntry(
        EntryKind.CORRECTION,
        "ap_promotion_withdrawn",
        at,
        workitem_id=entry.workitem_id,
        job=entry.job,
        data_type=entry.data_type,
        ref_hash=entry.ref_hash,
        supersedes=promotion,
    )


def current(entries: Entries, key_hash: str) -> str | None:
    """The current version: the last promotion still in force, else the first version filed. Pass `current` entries."""
    filed = versions(entries, key_hash)
    promoted = [e.ref_hash for _, e in entries if (e.kind, e.code) == (EntryKind.DECISION, "ap_promoted") and e.ref_hash in filed]
    if promoted:
        return promoted[-1]
    return filed[0] if filed else None
