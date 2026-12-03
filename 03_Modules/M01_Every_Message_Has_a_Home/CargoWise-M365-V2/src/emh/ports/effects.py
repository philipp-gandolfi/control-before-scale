"""Ports of the effect side (Design 3.4, 5.6): what the dispatcher needs from a target and from the alarm channel.

A target makes at most one mutating call per request and reads its own state for reconcile. Its errors are typed, so
the dispatcher decides by kind, never by message text. Every target has a lost-response fake that applies the effect
and then drops the response (`emh.adapters.fakes`); the two-process tests run against those fakes.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol


class ReadKind(StrEnum):
    """What a reconcile read found at the target (the values of `action.v1` `reconcile.last_result`)."""

    PRESENT = "present"  # the effect is visible at the target
    ABSENT = "absent"  # decisively absent: the read was complete and found nothing
    UNREADABLE = "unreadable"  # the target cannot tell, or the read failed; never a reason to call again
    SEVERAL = "several"  # more than one match: an incident, never a repair (Design 3.4)


@dataclass(frozen=True, slots=True)
class ReadResult:
    kind: ReadKind
    native_id: str | None = None  # only for PRESENT; stored as its SHA-256, never in clear

    def __post_init__(self) -> None:
        if (self.kind is ReadKind.PRESENT) != (self.native_id is not None):
            raise ValueError("a present read names the native ID, and only a present read")


class CallError(Exception):
    """A typed failure of one mutating call."""


class CallUncertainError(CallError):
    """A timeout, a 5xx error or an abort: the effect may or may not have happened (rule 6 of Design 3.4)."""


class CallRejectedError(CallError):
    """A definite refusal, such as 400, 403, 409 or 412: the target says it applied nothing."""


class CallSupersededError(CallRejectedError):
    """A refusal without a write because a person acted first (C4): a move whose message a person filed elsewhere, a
    reversal whose message a person moved on (Design 2A.12, EM07 G-M07). Nothing took effect and nothing will; the row
    ends, and the alarm `effect.superseded` tells a person without calling it a fault."""


class CallThrottledError(CallError):
    """429 with `Retry-After` (Design 3.6): the target applied nothing and asks the caller to wait (EM14 G-F20)."""

    def __init__(self, retry_after_seconds: float) -> None:
        if not retry_after_seconds >= 0:
            raise ValueError("a wait is never negative")
        super().__init__(f"throttled for {retry_after_seconds:g} s")
        self.retry_after_seconds = float(retry_after_seconds)


class EffectTarget(Protocol):
    """One adapter per target.

    - `safe_to_repeat`: a second identical call is safe by nature (Design 3.4, rule 7).
    - `visibility_seconds`: how long after a call its effect may still be invisible to `read`.
    - `absence_is_decisive`: once that window has passed, an absent read proves the call did not take effect. Only
      then may rule 6 call a second time (EM14 G-F19); a target that cannot promise it says False.
    - `call_timeout_seconds`: the adapter aborts a call after this time, so a call never outlives the lease it
      started under (EM14 G-F18).
    """

    @property
    def safe_to_repeat(self) -> bool: ...

    @property
    def visibility_seconds(self) -> float: ...

    @property
    def absence_is_decisive(self) -> bool: ...

    @property
    def call_timeout_seconds(self) -> float: ...

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> str:
        """Make one mutating call; return the target's native ID. Raises CallUncertainError, CallRejectedError or
        CallThrottledError."""
        ...

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> ReadResult:
        """Read the target for this action. Never mutates."""
        ...


class Alarms(Protocol):
    def alarm(self, code: str, key_hash: str) -> None:
        """Raise an alarm for a person. The code is a fixed name; no message text, no address, no body."""
        ...
