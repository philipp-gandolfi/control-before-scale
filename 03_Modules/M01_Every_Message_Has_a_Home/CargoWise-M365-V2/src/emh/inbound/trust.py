"""Trust (Design 2A.9, RFC 8601, EM08-67): SPF, DKIM and DMARC from `Authentication-Results`, read only inside the
boundary Kinward Freight's tenant controls, plus the security verdict.

Only the topmost header counts, and only when its `authserv-id` is the tenant's own: a header further down, or one
that only claims the right name lower in the chain, is not proof. Which header Exchange Online adds, and whether
inbound copies survive, is the tenant test T28 (ACCEPTANCE.md). Without a passed DMARC result there is no link and no
draft; a passed result is necessary, not sufficient, because a compromised partner mailbox passes DMARC too.
"""

import re
from collections.abc import Sequence

from emh.domain.enums import Trust
from emh.inbound.edge import EdgeVerdict

_RESULT = re.compile(r"\b(spf|dkim|dmarc)\s*=\s*([a-z]+)")
_COMMENT = re.compile(r"\([^()]*\)")
FAILED_RESULTS = frozenset({"fail", "permerror", "temperror", "softfail"})


def _uncommented(value: str) -> str:
    """The header without its comments (RFC 8601 uses RFC 5322 comments), innermost first, so a `dmarc=` written
    inside parentheses is never read as a result (EM12, section 4)."""
    while True:  # every pass removes at least one comment, so this ends
        stripped = _COMMENT.sub(" ", value)
        if stripped == value:
            return value
        value = stripped


def evaluate(auth_results: Sequence[str], own_authserv_id: str, verdict: EdgeVerdict) -> Trust:
    if verdict is EdgeVerdict.PHISH:
        return Trust.FAILED
    if not auth_results:
        return Trust.NONE
    top = auth_results[0]
    authserv = top.split(";", 1)[0].strip().split(" ")[0].lower()
    if authserv != own_authserv_id.lower():
        return Trust.NONE
    dmarc = {m.group(2) for m in _RESULT.finditer(_uncommented(top.lower())) if m.group(1) == "dmarc"}
    if dmarc & FAILED_RESULTS:
        return Trust.FAILED  # with several results the worst one counts
    if dmarc == {"pass"}:
        return Trust.PASSED
    return Trust.NONE
