"""C5: the webhook validates, wakes and answers; it reads no SQL and calls no Graph (Design 0.4, Appendix A)."""

import json

import pytest
from app_support import (
    AT,
    MAILBOX,
    MAILBOX_ID,
    OTHER,
    SECRET,
    SUBSCRIPTION,
    TENANT,
    FakeAlarms,
    FakeQueue,
    RecordingMetrics,
    batch,
    lifecycle_note,
    note,
    settings,
)

from emh.app import wake
from emh.app.webhook import MAX_BODY, MAX_TOKEN, Request, Settings, Webhook, client_state
from emh.obs import catalog
from emh.ports.queue import WakeReason


def _hook() -> tuple[Webhook, FakeQueue, FakeAlarms]:
    queue, alarms = FakeQueue(), FakeAlarms()
    return Webhook(settings(), queue, alarms, RecordingMetrics()), queue, alarms


def _counted(hook: Webhook) -> list[tuple[float, object]]:
    metrics = hook.metrics
    assert isinstance(metrics, RecordingMetrics)
    return [(value, attrs["outcome"]) for name, value, attrs in metrics.recorded if name == "emh.webhook.notifications"]


def test_the_validation_token_comes_back_as_plain_text() -> None:
    hook, queue, _ = _hook()
    for handler in (hook.notify, hook.lifecycle):
        answer = handler(Request("POST", {"validationToken": "Validation: Testing client-side notifications endpoint"}, b""), AT)
        assert (answer.status, answer.body, answer.content_type) == (
            200,
            "Validation: Testing client-side notifications endpoint",
            "text/plain; charset=utf-8",
        )
    assert hook.notify(Request("POST", {"validationToken": ""}, b""), AT).status == 400
    assert hook.notify(Request("POST", {"validationToken": "x" * (MAX_TOKEN + 1)}, b""), AT).status == 400
    assert hook.notify(Request("GET", {}, b""), AT).status == 405
    assert queue.sent == []


def test_a_change_notification_wakes_its_mailbox_once() -> None:
    hook, queue, alarms = _hook()
    answer = hook.notify(Request("POST", {}, batch(note(), note(subscriptionId="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"))), AT)
    assert answer.status == 202
    first, second = queue.sent
    assert (first.mailbox, first.reason, first.at, first.subscription) == (
        MAILBOX,
        WakeReason.NOTIFIED,
        "2026-11-29T14:00:00Z",
        None,
    )
    assert first.message_id == second.message_id  # two subscriptions, one cause: Service Bus keeps one
    assert alarms.raised == []
    assert hook.accepted == 2
    assert _counted(hook) == [(2, "accepted")]


def test_a_repeated_notification_has_the_same_message_id_and_a_new_message_another() -> None:
    hook, queue, _ = _hook()
    hook.notify(Request("POST", {}, batch(note())), AT)
    hook.notify(Request("POST", {}, batch(note())), AT)
    hook.notify(Request("POST", {}, batch(note(resource=f"Users/{MAILBOX_ID}/Messages/AAMkAD-MODEL-2="))), AT)
    one, again, other = (w.message_id for w in queue.sent)
    assert one == again != other


def test_a_deleted_message_wakes_nothing() -> None:
    hook, queue, alarms = _hook()
    assert hook.notify(Request("POST", {}, batch(note(changeType="deleted"))), AT).status == 202
    assert queue.sent == [] and alarms.raised == []
    assert _counted(hook) == [(1, "ignored")]


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"tenantId": "ffffffff-ffff-4fff-8fff-ffffffffffff"}, "webhook.tenant"),
        ({"clientState": "0" * 64}, "webhook.client_state"),
        ({"clientState": None}, "webhook.client_state"),
        ({"clientState": 7}, "webhook.client_state"),
        ({"subscriptionId": "not-a-guid"}, "webhook.subscription"),
        ({"resource": f"Users/{MAILBOX_ID}/Events/AAMkAD-MODEL-1="}, "webhook.subscription"),
        ({"resource": "Users/22222222-2222-4222-8222-222222222222/Messages/x"}, "webhook.subscription"),
        ({"resource": 5}, "webhook.subscription"),
        ({"encryptedContent": {"data": "MODEL"}}, "webhook.resource_data"),
        ({"resourceData": {"id": "x", "subject": "MODEL"}}, "webhook.resource_data"),
        ({"resourceData": "MODEL"}, "webhook.resource_data"),
        ({"lifecycleEvent": "missed"}, "webhook.subscription"),
    ],
)
def test_a_refused_notification_is_alarmed_and_still_answered(override: dict[str, object], code: str) -> None:
    hook, queue, alarms = _hook()
    answer = hook.notify(Request("POST", {}, batch(note(**override), note(**override))), AT)
    assert answer.status == 202
    assert queue.sent == []
    assert alarms.codes() == [code]  # one alarm per code and batch
    assert hook.refused == {code: 2}
    assert _counted(hook) == [(2, code)]
    assert len(alarms.raised[0][1]) == 64  # the hash of the subscription ID, never the ID


def test_the_client_state_of_another_registered_mailbox_does_not_open_this_one() -> None:
    hook, queue, alarms = _hook()
    hook.notify(Request("POST", {}, batch(note(clientState=client_state(SECRET, TENANT, OTHER)))), AT)
    assert queue.sent == [] and alarms.codes() == ["webhook.subscription"]


def test_a_body_that_is_not_a_notification_batch_is_refused() -> None:
    hook, queue, _ = _hook()
    for body in (b"not json", b"\xff\xfe", b"[]", b'{"value": 5}', b'{"value": [5]}', b"x" * (MAX_BODY + 1)):
        assert hook.notify(Request("POST", {}, body), AT).status == 400
    assert queue.sent == []


def test_a_queue_that_refuses_gets_graph_to_deliver_again() -> None:
    hook, queue, alarms = _hook()
    queue.fail = True
    assert hook.notify(Request("POST", {}, batch(note())), AT).status == 503
    assert alarms.raised == [("webhook.queue", MAILBOX)]
    assert hook.accepted == 0
    assert _counted(hook) == [(1, "webhook.queue")]


@pytest.mark.parametrize(
    ("event", "reason", "alarm"),
    [
        ("missed", WakeReason.MISSED, "subscription.missed"),
        ("reauthorizationRequired", WakeReason.REAUTHORIZE, None),
        ("subscriptionRemoved", WakeReason.RECREATE, "subscription.removed"),
    ],
)
def test_a_lifecycle_event_wakes_with_its_reason(event: str, reason: WakeReason, alarm: str | None) -> None:
    hook, queue, alarms = _hook()
    assert hook.lifecycle(Request("POST", {}, batch(lifecycle_note(event), lifecycle_note(event))), AT).status == 202
    first, second = queue.sent
    assert (first.reason, first.subscription, first.mailbox) == (reason, SUBSCRIPTION, MAILBOX)
    assert first.message_id == second.message_id
    assert alarms.raised == ([] if alarm is None else [(alarm, MAILBOX), (alarm, MAILBOX)])


def test_a_lifecycle_event_is_checked_like_a_notification() -> None:
    hook, queue, alarms = _hook()
    hook.lifecycle(Request("POST", {}, batch(lifecycle_note("missed", clientState="0" * 64))), AT)
    hook.lifecycle(Request("POST", {}, batch(lifecycle_note("somethingNew"))), AT)
    assert queue.sent == []
    assert alarms.codes() == ["webhook.client_state", "webhook.subscription"]


def test_the_client_state_is_the_mailboxs_hmac() -> None:
    state = client_state(SECRET, TENANT, MAILBOX)
    assert len(state) == 64 and state == client_state(SECRET, TENANT, MAILBOX) != client_state(b"other", TENANT, MAILBOX)
    assert settings().states()[MAILBOX] == (state,)


def test_a_wake_up_body_carries_four_fields_and_nothing_else() -> None:
    hook, queue, _ = _hook()
    hook.lifecycle(Request("POST", {}, batch(lifecycle_note("missed"))), AT)
    (sent,) = queue.sent
    assert json.loads(wake.encode(sent)) == {
        "mailbox": MAILBOX,
        "reason": "missed",
        "at": "2026-11-29T14:00:00Z",
        "subscription": SUBSCRIPTION,
    }


# EM17 G-F61: the resource forms Microsoft documents for a message notification.
ID = "AAMkAD-MODEL-1="


@pytest.mark.parametrize(
    "resource",
    [
        f"users/{MAILBOX_ID}@{TENANT}/messages/{ID}",  # the example of the webhook page, updated 2026-04-22
        f"Users/{MAILBOX_ID}/Messages/{ID}",
        f"Users('{MAILBOX_ID}')/Messages('{ID}')",
        f"users/{MAILBOX_ID.upper()}/mailFolders('inbox')/messages/{ID}",
        f"users/{MAILBOX_ID}/mailFolders/AAMkAD-MODEL-INBOX/messages/{ID}",
    ],
)
def test_the_documented_resource_forms_wake_the_mailbox(resource: str) -> None:
    hook, queue, alarms = _hook()
    assert hook.notify(Request("POST", {}, batch(note(resource=resource))), AT).status == 202
    assert [w.mailbox for w in queue.sent] == [MAILBOX] and alarms.raised == []


@pytest.mark.parametrize(
    "resource",
    [
        f"users/{MAILBOX_ID}@99999999-9999-4999-8999-999999999999/messages/{ID}",  # another tenant's suffix
        f"Users/{OTHER}/Messages/{ID}",
        "Users/99999999-9999-4999-8999-999999999999/Messages/x",  # another mailbox
        f"Users/{MAILBOX_ID}/Events/x",
        f"Users/{MAILBOX_ID}/Messages",
        f"Users/{MAILBOX_ID}/Messages/a/b",
        f"Users/{MAILBOX_ID}/mailFolders('inbox')/childFolders/x/messages/{ID}",
    ],
)
def test_other_resources_stay_refused(resource: str) -> None:
    hook, queue, alarms = _hook()
    assert hook.notify(Request("POST", {}, batch(note(resource=resource))), AT).status == 202
    assert queue.sent == [] and alarms.codes() == ["webhook.subscription"]


def test_during_a_rotation_the_previous_secret_counts_too() -> None:
    """EM18-17: the old subscriptions keep their clientState until the keeper has replaced them."""
    queue, alarms = FakeQueue(), FakeAlarms()
    new = b"MODEL-the-new-secret-from-key-vault"
    hook = Webhook(Settings(TENANT, {MAILBOX: MAILBOX_ID}, new, SECRET), queue, alarms, RecordingMetrics())
    old_state = client_state(SECRET, TENANT, MAILBOX)
    assert hook.notify(Request("POST", {}, batch(note(clientState=old_state))), AT).status == 202
    assert hook.notify(Request("POST", {}, batch(note(clientState=client_state(new, TENANT, MAILBOX)))), AT).status == 202
    assert len(queue.sent) == 2 and alarms.raised == []
    alone = Webhook(Settings(TENANT, {MAILBOX: MAILBOX_ID}, new), FakeQueue(), FakeAlarms(), RecordingMetrics())
    alone.notify(Request("POST", {}, batch(note(clientState=old_state))), AT)
    assert isinstance(alone.alarms, FakeAlarms) and alone.alarms.codes() == ["webhook.client_state"]


def test_a_refusal_before_the_client_state_matched_is_a_notice() -> None:
    """EM17 G-F63: anyone who knows the URL can post `{"value": [{}]}`; that must not page the on-call person."""
    hook, _, alarms = _hook()
    hook.notify(Request("POST", {}, b'{"value": [{}]}'), AT)
    hook.notify(Request("POST", {}, batch(note(tenantId=TENANT, clientState="MODEL-wrong"))), AT)
    alarms_seen = alarms.codes()
    assert alarms_seen == ["webhook.tenant", "webhook.client_state"]
    severities = {code: catalog.load().alarms[code].severity for code in alarms_seen}
    assert severities == {"webhook.tenant": 3, "webhook.client_state": 3}
    hook.notify(Request("POST", {}, batch(note(resourceData={"id": ID, "subject": "MODEL"}))), AT)
    assert alarms.codes()[-1] == "webhook.resource_data" and catalog.load().alarms["webhook.resource_data"].severity == 2
