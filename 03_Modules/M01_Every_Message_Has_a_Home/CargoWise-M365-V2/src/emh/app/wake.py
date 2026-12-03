"""Wake-ups: what causes them, their message IDs, and their body on the queue (Design 0.4; ADR-016).

The body is JSON with four fields and nothing else; the worker reads it back strictly, so a message that someone else
put on the queue is refused, never guessed at.
"""

import datetime as dt
import hashlib
import json
import re
from collections.abc import Mapping

from emh.ports.queue import Wake, WakeReason

MAILBOX = re.compile(r"[A-Z0-9][A-Z0-9-]{1,31}")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
FIELDS = frozenset({"mailbox", "reason", "at", "subscription"})


class WakeError(ValueError):
    pass


def stamp(at: dt.datetime) -> str:
    if at.tzinfo is None or at.utcoffset() != dt.timedelta(0):
        raise WakeError("a wake-up time is UTC")
    return at.isoformat(timespec="seconds").replace("+00:00", "Z")


def message_id(mailbox: str, reason: WakeReason, cause: str) -> str:
    """The same cause gives the same ID; the cause never leaves in clear."""
    return hashlib.sha256("\x1f".join((mailbox, reason.value, cause)).encode("utf-8")).hexdigest()


def notified(mailbox: str, change_type: str, resource: str, at: dt.datetime) -> Wake:
    """A change notification. Its ID ignores the subscription, so two subscriptions of one mailbox wake it once."""
    return Wake(
        mailbox, WakeReason.NOTIFIED, message_id(mailbox, WakeReason.NOTIFIED, f"{change_type}|{resource.lower()}"), stamp(at)
    )


def lifecycle(mailbox: str, reason: WakeReason, subscription: str, expires: str, at: dt.datetime) -> Wake:
    """A lifecycle event; repeated for the same subscription and expiry, it is one wake-up."""
    if reason not in (WakeReason.MISSED, WakeReason.REAUTHORIZE, WakeReason.RECREATE):
        raise WakeError("a lifecycle wake-up is missed, reauthorize or recreate")
    return Wake(mailbox, reason, message_id(mailbox, reason, f"{subscription}|{expires}"), stamp(at), subscription)


def timer(mailbox: str, at: dt.datetime) -> Wake:
    """The delta timer's wake-up; one per mailbox and run."""
    return Wake(mailbox, WakeReason.TIMER, message_id(mailbox, WakeReason.TIMER, stamp(at)), stamp(at))


def encode(wake: Wake) -> str:
    return json.dumps(
        {"mailbox": wake.mailbox, "reason": wake.reason.value, "at": wake.at, "subscription": wake.subscription},
        sort_keys=True,
        separators=(",", ":"),
    )


def decode(body: str | bytes, message_id_: str, session_id: str) -> Wake:
    """A wake-up read back from the queue; anything else is refused."""
    try:
        raw = json.loads(body)
    except (ValueError, UnicodeDecodeError) as exc:
        raise WakeError("a wake-up is JSON") from exc
    if not isinstance(raw, Mapping) or set(raw) != FIELDS:
        raise WakeError("a wake-up has mailbox, reason, at and subscription")
    mailbox, reason, at, subscription = raw["mailbox"], raw["reason"], raw["at"], raw["subscription"]
    if not isinstance(mailbox, str) or not MAILBOX.fullmatch(mailbox) or mailbox != session_id:
        raise WakeError("a wake-up names its session's mailbox")
    if reason not in {r.value for r in WakeReason}:
        raise WakeError("a wake-up has a known reason")
    if not isinstance(at, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", at):
        raise WakeError("a wake-up time is RFC 3339 in UTC")
    lifecycle_reason = reason in (WakeReason.MISSED, WakeReason.REAUTHORIZE, WakeReason.RECREATE)
    if lifecycle_reason != (subscription is not None):
        raise WakeError("a lifecycle wake-up names its subscription, no other does")
    if subscription is not None and (not isinstance(subscription, str) or not UUID.fullmatch(subscription)):
        raise WakeError("a subscription is a GUID")
    if not re.fullmatch(r"[0-9a-f]{64}", message_id_):
        raise WakeError("a wake-up's message ID is a hash")
    return Wake(mailbox, WakeReason(reason), message_id_, at, subscription)
