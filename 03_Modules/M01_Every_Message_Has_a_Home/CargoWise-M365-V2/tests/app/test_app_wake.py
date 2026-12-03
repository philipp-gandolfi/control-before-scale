"""C5: wake-ups and their message IDs (Design 0.4; Engineering Standard 5: a replay starts at most one delta run)."""

import datetime as dt

import pytest
from app_support import AT, MAILBOX, SUBSCRIPTION

from emh.app import wake
from emh.app.wake import WakeError
from emh.ports.queue import Wake, WakeReason


def test_a_wake_up_reads_back_as_it_was_sent() -> None:
    for sent in (
        wake.notified(MAILBOX, "created", "Users/x/Messages/y", AT),
        wake.lifecycle(MAILBOX, WakeReason.RECREATE, SUBSCRIPTION, "2026-12-02T14:00:00Z", AT),
        wake.timer(MAILBOX, AT),
    ):
        assert wake.decode(wake.encode(sent), sent.message_id, MAILBOX) == sent
        assert wake.decode(wake.encode(sent).encode(), sent.message_id, MAILBOX) == sent


def test_message_ids_follow_the_cause() -> None:
    later = AT + dt.timedelta(minutes=5)
    assert wake.timer(MAILBOX, AT).message_id != wake.timer(MAILBOX, later).message_id
    assert wake.notified(MAILBOX, "created", "Users/X/Messages/Y", AT).message_id == (
        wake.notified(MAILBOX, "created", "users/x/messages/y", later).message_id
    )
    assert wake.notified(MAILBOX, "created", "r", AT).message_id != wake.notified(MAILBOX, "updated", "r", AT).message_id
    one = wake.lifecycle(MAILBOX, WakeReason.MISSED, SUBSCRIPTION, "e1", AT)
    assert one.message_id == wake.lifecycle(MAILBOX, WakeReason.MISSED, SUBSCRIPTION, "e1", later).message_id
    assert one.message_id != wake.lifecycle(MAILBOX, WakeReason.MISSED, SUBSCRIPTION, "e2", AT).message_id


def test_times_are_utc() -> None:
    with pytest.raises(WakeError):
        wake.stamp(dt.datetime(2026, 11, 29, 8, 0))  # noqa: DTZ001  # the point of the test
    with pytest.raises(WakeError):
        wake.stamp(dt.datetime(2026, 11, 29, 8, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6))))
    with pytest.raises(WakeError):
        wake.lifecycle(MAILBOX, WakeReason.TIMER, SUBSCRIPTION, "e", AT)


def _body(**fields: object) -> str:
    import json

    base: dict[str, object] = {"mailbox": MAILBOX, "reason": "timer", "at": "2026-11-29T14:00:00Z", "subscription": None}
    base.update(fields)
    return json.dumps({k: v for k, v in base.items() if v != "drop"})


@pytest.mark.parametrize(
    ("body", "session"),
    [
        ("not json", MAILBOX),
        ("[1]", MAILBOX),
        (_body(extra="x"), MAILBOX),
        (_body(mailbox="drop"), MAILBOX),
        (_body(), "AIR-EXPORT-HOU01"),
        (_body(mailbox="clerk@example.com"), "clerk@example.com"),
        (_body(mailbox=5), MAILBOX),
        (_body(reason="delete"), MAILBOX),
        (_body(at="2026-11-29 14:00"), MAILBOX),
        (_body(at=5), MAILBOX),
        (_body(reason="missed"), MAILBOX),
        (_body(subscription=SUBSCRIPTION), MAILBOX),
        (_body(reason="missed", subscription="not-a-guid"), MAILBOX),
        (_body(reason="missed", subscription=5), MAILBOX),
    ],
)
def test_anything_else_on_the_queue_is_refused(body: str, session: str) -> None:
    with pytest.raises(WakeError):
        wake.decode(body, "ab" * 32, session)


def test_the_message_id_is_a_hash() -> None:
    with pytest.raises(WakeError):
        wake.decode(_body(), "not-a-hash", MAILBOX)
    assert wake.decode(_body(), "ab" * 32, MAILBOX) == Wake(MAILBOX, WakeReason.TIMER, "ab" * 32, "2026-11-29T14:00:00Z")
