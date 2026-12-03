"""The real allow-and-deny call of T3 (Design 0.6 and 5.10, Engineering Standard 3 "RBAC-Abnahme"). C5.

From the runtime identity itself: one read of each pilot mailbox's inbox folder, which must be allowed, and of each
control mailbox outside the pilot, which must be denied. RBAC for Applications takes up to two hours to apply, and it
adds to Entra grants, so a broad Mail.Read in Entra shows here as a control mailbox that is allowed. The read asks for
the folder's ID only; nothing of a message is read, and the answer names codes and verdicts, nothing else.

Without a control mailbox the probe cannot see a grant that is too broad, so it fails: the deny half is not optional
(EM17 G-F65).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from emh.inbound.ports import CaptureError, DeniedError

Verdict = Literal["allowed", "denied", "error"]


@dataclass(frozen=True, slots=True)
class ProbeResult:
    code: str
    expected: Verdict
    found: Verdict
    error: str | None = None

    @property
    def passed(self) -> bool:
        return self.expected == self.found


def rbac(
    get_json: Callable[[str, Mapping[str, str]], dict[str, Any]], pilot: Mapping[str, str], control: Mapping[str, str]
) -> list[ProbeResult]:
    """`get_json` is the Graph reader's GET; the maps are business code -> directory object ID."""
    results: list[ProbeResult] = []
    cases: tuple[tuple[Verdict, Mapping[str, str]], ...] = (("allowed", pilot), ("denied", control))
    for expected, mailboxes in cases:
        for code in sorted(mailboxes):
            try:
                get_json(f"/users/{mailboxes[code]}/mailFolders/inbox", {"$select": "id"})
                found: Verdict = "allowed"
                error = None
            except DeniedError:
                found, error = "denied", None
            except CaptureError as exc:
                found, error = "error", type(exc).__name__
            results.append(ProbeResult(code, expected, found, error))
    if not control:
        results.append(ProbeResult("-", "denied", "error", "control_set_empty"))
    return results
