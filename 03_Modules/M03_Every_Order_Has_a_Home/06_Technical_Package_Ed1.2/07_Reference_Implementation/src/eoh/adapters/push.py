"""Verify a pushed carrier notification before applying it.

DCSA Track & Trace 2.2 adds a subscription callback with a subscription ID header and a notification
signature header. This check follows that pattern: the subscription ID must match the one Kinward Freight
registered, and the signature must be the HMAC-SHA256 of the raw body under the shared secret.
Confirm the header names and the signature encoding against the carrier's pinned profile at A0.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Mapping


def _header(headers: Mapping[str, str], name: str) -> str:
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return ""


def sign(body: bytes, secret: bytes) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def verify_notification(headers: Mapping[str, str], body: bytes, secret: bytes, subscription_id: str) -> bool:
    if not secret or not subscription_id:
        return False
    if _header(headers, "Subscription-ID") != subscription_id:
        return False
    signature = _header(headers, "Notification-Signature")
    if not signature.startswith("sha256="):
        return False
    return hmac.compare_digest(signature, sign(body, secret))
