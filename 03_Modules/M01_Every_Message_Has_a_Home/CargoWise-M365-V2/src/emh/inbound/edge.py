"""IN1 Edge: the security verdict at the door (Design 2A.2, EM09 G-C03, O10).

Exchange Online Protection stamps `X-Forefront-Antispam-Report` with a category, `CAT:` (Microsoft's public
documentation of the anti-spam message headers). V2 reads only the topmost copy, the one the tenant adds last; which
copies survive and can be trusted is a tenant test (ACCEPTANCE.md, T28). Spam and phishing from this verdict are the
only source of the class `noise_spam_phish`: no rule can set it. Such a message stays in the inbox and goes to the
review list with `security_verdict`. Bulk is an automation signal, not irrelevance. V2's own code never deletes.
"""

import re
from collections.abc import Sequence
from enum import StrEnum


class EdgeVerdict(StrEnum):
    CLEAN = "clean"
    BULK = "bulk"
    SPAM = "spam"
    PHISH = "phish"


SPAM_CATEGORIES = frozenset({"SPM", "HSPM"})
PHISH_CATEGORIES = frozenset({"PHSH", "HPHSH", "SPOOF", "GIMP", "UIMP", "DIMP", "MALW"})
BULK_CATEGORIES = frozenset({"BULK"})
_CAT = re.compile(r"(?:^|;)\s*CAT\s*:\s*([A-Z]+)\s*(?:;|$)")  # spaces around the colon read too (EM12, section 4)


def verdict(antispam_headers: Sequence[str]) -> EdgeVerdict:
    """The verdict of the topmost `X-Forefront-Antispam-Report`; none, or no category, is clean."""
    if not antispam_headers:
        return EdgeVerdict.CLEAN
    m = _CAT.search(antispam_headers[0].upper())
    category = m.group(1) if m else ""
    if category in PHISH_CATEGORIES:
        return EdgeVerdict.PHISH
    if category in SPAM_CATEGORIES:
        return EdgeVerdict.SPAM
    if category in BULK_CATEGORIES:
        return EdgeVerdict.BULK
    return EdgeVerdict.CLEAN


def is_spam_or_phish(v: EdgeVerdict) -> bool:
    return v in (EdgeVerdict.SPAM, EdgeVerdict.PHISH)
