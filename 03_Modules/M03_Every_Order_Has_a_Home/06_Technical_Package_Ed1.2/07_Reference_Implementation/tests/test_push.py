"""A pushed notification is applied only after its subscription and signature check (A0-2.8)."""

from __future__ import annotations

import pytest

from eoh.adapters.push import sign, verify_notification

SECRET = b"model-shared-secret"
BODY = b'[{"eventID":"MODEL-EV-0001"}]'
GOOD = {"Subscription-ID": "SUB-MODEL-1", "Notification-Signature": sign(BODY, SECRET)}


def test_a_signed_notification_for_the_subscribed_scope_is_accepted():
    assert verify_notification(GOOD, BODY, SECRET, "SUB-MODEL-1")


def test_header_names_are_case_insensitive():
    headers = {k.lower(): v for k, v in GOOD.items()}
    assert verify_notification(headers, BODY, SECRET, "SUB-MODEL-1")


@pytest.mark.parametrize(
    "headers, body, secret, subscription",
    [
        (GOOD, BODY + b" ", SECRET, "SUB-MODEL-1"),
        (GOOD, BODY, b"other-secret", "SUB-MODEL-1"),
        (GOOD, BODY, SECRET, "SUB-MODEL-2"),
        ({"Subscription-ID": "SUB-MODEL-1"}, BODY, SECRET, "SUB-MODEL-1"),
        ({**GOOD, "Notification-Signature": GOOD["Notification-Signature"][7:]}, BODY, SECRET, "SUB-MODEL-1"),
        (GOOD, BODY, b"", "SUB-MODEL-1"),
        (GOOD, BODY, SECRET, ""),
    ],
)
def test_anything_else_is_refused(headers, body, secret, subscription):
    assert not verify_notification(headers, body, secret, subscription)
