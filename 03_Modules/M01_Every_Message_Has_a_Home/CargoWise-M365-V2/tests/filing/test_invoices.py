"""Supplier invoice versions (EM03 F04): only a filed version is promoted, only a promotion is withdrawn."""

import pytest
from filing_support import AT, sha, wid

from emh.domain.errors import DomainError
from emh.filing import invoices
from emh.ports.journal import EntryKind, JournalEntry

W = wid("invoice")
KEY, V1 = sha("IVM-1"), sha("MODEL version 1")
FILED = [
    (1, JournalEntry(EntryKind.APPROVAL, "ap_invoice_key", AT, workitem_id=W, job="S900000035", ref_hash=KEY)),
    (2, JournalEntry(EntryKind.APPROVAL, "ap_register", AT, workitem_id=W, job="S900000035", ref_hash=V1)),
    (3, JournalEntry(EntryKind.APPROVAL, "ap_register", AT, workitem_id=wid("other"), job="S900000035", ref_hash=sha("x"))),
]


def test_only_a_filed_version_is_promoted_and_only_a_promotion_withdrawn() -> None:
    assert invoices.versions(FILED, KEY) == (V1,) and invoices.current(FILED, KEY) == V1
    assert invoices.current(FILED, sha("unknown key")) is None
    with pytest.raises(DomainError, match="filed under this invoice key"):
        invoices.promote(FILED, KEY, sha("x"), job="S900000035", workitem_id=W, at=AT)  # filed under no key of its own
    with pytest.raises(DomainError, match="only a promotion"):
        invoices.withdraw(2, FILED[1][1], at=AT)
    promotion = invoices.promote(FILED, KEY, V1, job="S900000035", workitem_id=W, at=AT)
    back = invoices.withdraw(4, promotion, at=AT)
    assert (back.kind, back.code, back.supersedes, back.ref_hash) == (EntryKind.CORRECTION, "ap_promotion_withdrawn", 4, V1)
