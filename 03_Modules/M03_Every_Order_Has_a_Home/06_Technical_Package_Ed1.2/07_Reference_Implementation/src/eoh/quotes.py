"""The accepted quote edition: an order binds to the exact edition the customer accepted.

The rule is carried forward from Every Quote Has a Home. An order that names another edition,
an expired edition or no quote stays in clarification until the intake owner resolves it.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from .model import QuoteEdition

#: What the customer is asked for. Unknown and other-organization quotes read the same,
#: so the answer never reveals that a quote exists for someone else.
NEEDS: dict[str, str] = {
    "quote.missing": "the quote reference",
    "quote.unknown": "a valid quote reference",
    "quote.other_org": "a valid quote reference",
    "quote.not_accepted_edition": "the quote edition you accepted",
    "quote.expired": "a quote that is valid on the order date",
}


class QuoteBook:
    def __init__(self, editions: Iterable[QuoteEdition]) -> None:
        self._editions = {(e.quote_id, e.edition): e for e in editions}

    def check(self, quote_id: str | None, edition: int | None, org_id: str, on: date) -> str | None:
        """Return a reason code, or None when the order may bind to this edition."""
        if not quote_id or edition is None:
            return "quote.missing"
        found = self._editions.get((quote_id, edition))
        if found is None:
            return "quote.unknown"
        if found.org_id != org_id:
            return "quote.other_org"
        if found.state != "accepted":
            return "quote.not_accepted_edition"
        if on > found.valid_until:
            return "quote.expired"
        return None
