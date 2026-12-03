"""The wake-up queue (Design 0.4; ADR-004): Service Bus with one session per mailbox and duplicate detection.

A wake-up names a mailbox, a reason and a time; it carries no message, no address and no resource. The session is
the mailbox's business code, so one mailbox is never worked on twice at the same time (EM08-51). The message ID is a
hash of what caused the wake-up: the same cause twice inside the detection window is dropped by Service Bus, and a
later repeat starts at most one more delta run, which the journal makes harmless (Engineering Standard 5).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class WakeReason(StrEnum):
    NOTIFIED = "notified"  # a change notification: a delta run
    MISSED = "missed"  # Graph could not deliver some notifications: a delta run from the cursor catches up
    TIMER = "timer"  # the delta timer, for a mailbox that sent nothing: a delta run
    REAUTHORIZE = "reauthorize"  # reauthorizationRequired: reauthorize the subscription, then a delta run
    RECREATE = "recreate"  # subscriptionRemoved: a new subscription, then a delta run


@dataclass(frozen=True, slots=True)
class Wake:
    mailbox: str  # business code; the Service Bus session
    reason: WakeReason
    message_id: str  # SHA-256 hex of the cause; Service Bus drops a repeat inside its window
    at: str  # RFC 3339, UTC, when the cause arrived
    subscription: str | None = None  # for the lifecycle reasons


class QueueError(Exception):
    """The wake-ups could not be queued. The webhook answers 503, so Graph delivers them again."""


class WakeQueue(Protocol):
    def send(self, wakes: Sequence[Wake]) -> None:
        """Queue all wake-ups or raise QueueError."""
        ...
