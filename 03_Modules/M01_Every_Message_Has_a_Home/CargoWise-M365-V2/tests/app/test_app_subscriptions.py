"""C5: the subscription writer and keeper (Design 2A.3 and 5.9; Graph's limits as documented on November 29, 2026)."""

import datetime as dt
import json

import httpx
import pytest
from app_support import (
    AT,
    LIFECYCLE_URL,
    MAILBOX,
    MAILBOX_ID,
    NOTIFY_URL,
    OTHER,
    OTHER_ID,
    SUBSCRIPTION,
    FakeAlarms,
    FakeSub,
    FakeSubscriptionApi,
    RecordingMetrics,
    inbox,
)

from emh.adapters.graph.subscriptions import GRAPH, SubscriptionError, SubscriptionWriter
from emh.app.subscriptions import RETIRE, Keeper, KeeperSettings
from emh.inbound.ports import ConflictError, DeniedError, ThrottledError, TransientError, UnknownSourceError
from emh.ports.queue import WakeReason

STATE = "ab" * 32


def _sub(sub_id: str = SUBSCRIPTION, expires: str = "2026-12-02T14:00:00Z", **extra: object) -> dict[str, object]:
    return {
        "id": sub_id,
        "resource": inbox(MAILBOX_ID),
        "expirationDateTime": expires,
        "lifecycleNotificationUrl": LIFECYCLE_URL,
    } | extra


def _writer(handler: httpx.MockTransport) -> SubscriptionWriter:
    return SubscriptionWriter(lambda: "MODEL-token", transport=handler)


def test_create_sends_one_post_with_the_rules_of_v2() -> None:
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json=_sub())

    writer = _writer(httpx.MockTransport(answer))
    sub = writer.create(
        mailbox_id=MAILBOX_ID,
        notification_url=NOTIFY_URL + "?v=0badc0de",
        lifecycle_url=LIFECYCLE_URL,
        client_state=STATE,
        expires=AT + dt.timedelta(days=3),
        at=AT,
    )
    writer.close()
    (request,) = seen
    assert (request.method, str(request.url)) == ("POST", f"{GRAPH}/subscriptions")
    assert request.headers["Prefer"] == 'IdType="ImmutableId"'
    assert json.loads(request.content) == {
        "changeType": "created",
        "notificationUrl": NOTIFY_URL + "?v=0badc0de",
        "lifecycleNotificationUrl": LIFECYCLE_URL,
        "resource": inbox(MAILBOX_ID),
        "expirationDateTime": "2026-12-02T14:00:00Z",
        "clientState": STATE,
        "latestSupportedTlsVersion": "v1_2",
        "includeResourceData": False,
    }
    assert (sub.id, sub.expires, sub.lifecycle) == (SUBSCRIPTION, dt.datetime(2026, 12, 2, 14, tzinfo=dt.UTC), True)


def test_the_writer_refuses_what_v2_never_asks_for() -> None:
    writer = _writer(httpx.MockTransport(lambda _r: httpx.Response(201, json=_sub())))
    good = {"mailbox_id": MAILBOX_ID, "notification_url": NOTIFY_URL, "lifecycle_url": LIFECYCLE_URL, "client_state": STATE}
    for bad in (
        {"mailbox_id": "clerk@example.com"},
        {"notification_url": "http://emh-model.example.com/api/graph/notify"},
        {"lifecycle_url": "https://emh-model.example.com/api/graph/notify?code=x"},
        {"client_state": "short"},
    ):
        with pytest.raises(SubscriptionError):
            writer.create(**(good | bad), expires=AT + dt.timedelta(days=3), at=AT)
    for lifetime in (dt.timedelta(minutes=44), dt.timedelta(minutes=10081)):
        with pytest.raises(SubscriptionError):
            writer.create(**good, expires=AT + lifetime, at=AT)
    with pytest.raises(SubscriptionError):
        writer.create(**good, expires=dt.datetime(2026, 12, 1, 14), at=AT.replace(tzinfo=None))  # noqa: DTZ001
    with pytest.raises(SubscriptionError):
        writer.renew("not-a-guid", AT + dt.timedelta(days=1), AT)


def test_renew_is_one_patch_and_the_writer_has_no_reauthorize() -> None:
    """A PATCH of the expiry renews and reauthorizes; Microsoft warns against adding POST /reauthorize (G-F66)."""
    seen: list[tuple[str, str, bytes]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, str(request.url), request.content))
        return httpx.Response(200, json=_sub())

    writer = _writer(httpx.MockTransport(answer))
    writer.renew(SUBSCRIPTION, AT + dt.timedelta(days=3), AT)
    assert seen == [("PATCH", f"{GRAPH}/subscriptions/{SUBSCRIPTION}", b'{"expirationDateTime":"2026-12-02T14:00:00Z"}')]
    assert not hasattr(writer, "reauthorize")


def test_the_list_follows_graphs_own_next_links_only() -> None:
    pages = {
        "/v1.0/subscriptions": {"value": [_sub()], "@odata.nextLink": f"{GRAPH}/subscriptions?$skiptoken=MODEL"},
        "/v1.0/subscriptions?$skiptoken=MODEL": {"value": [_sub("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")]},
    }
    writer = _writer(httpx.MockTransport(lambda r: httpx.Response(200, json=pages[r.url.raw_path.decode()])))
    assert [s.id for s in writer.subscriptions()] == [SUBSCRIPTION, "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"]
    elsewhere = {"value": [], "@odata.nextLink": "https://evil.example.com/subscriptions"}
    with pytest.raises(UnknownSourceError):
        _writer(httpx.MockTransport(lambda _r: httpx.Response(200, json=elsewhere))).subscriptions()
    for link in (  # a prefix is not a path: no dot segment, no other path, no fragment (G-F69)
        f"{GRAPH}/subscriptions/../../users/{MAILBOX_ID}/messages",
        f"{GRAPH}/subscriptionsX",
        f"{GRAPH}/subscriptions/{SUBSCRIPTION}",
        f"{GRAPH}/subscriptions?$skiptoken=MODEL#fragment",
    ):
        seen: list[str] = []

        def once(request: httpx.Request, seen: list[str] = seen, link: str = link) -> httpx.Response:
            seen.append(str(request.url))
            return httpx.Response(200, json={"value": [], "@odata.nextLink": link})

        with pytest.raises(UnknownSourceError):
            _writer(httpx.MockTransport(once)).subscriptions()
        assert seen == [f"{GRAPH}/subscriptions"]
    with pytest.raises(UnknownSourceError):
        _writer(httpx.MockTransport(lambda _r: httpx.Response(200, json={"value": 5}))).subscriptions()


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(429, headers={"Retry-After": "7"}), ThrottledError),
        (httpx.Response(429, headers={"Retry-After": "soon"}), ThrottledError),
        (httpx.Response(503), TransientError),
        (httpx.Response(403), DeniedError),
        (httpx.Response(404), UnknownSourceError),
        (httpx.Response(409), ConflictError),
        (httpx.Response(200, text="not json"), UnknownSourceError),
        (httpx.Response(200, json=[1]), UnknownSourceError),
        (httpx.Response(200, json={"id": "x"}), UnknownSourceError),
        (httpx.Response(200, json=_sub(sub_id="not-a-guid")), UnknownSourceError),
        (httpx.Response(200, json=_sub(expires="2026-12-02T14:00:00")), UnknownSourceError),
    ],
)
def test_graphs_answers_become_typed_errors(response: httpx.Response, error: type[Exception]) -> None:
    writer = _writer(httpx.MockTransport(lambda _r: response))
    with pytest.raises(error) as raised:
        writer.renew(SUBSCRIPTION, AT + dt.timedelta(days=3), AT)
    if isinstance(raised.value, ThrottledError):
        assert raised.value.retry_after in (7.0, 60.0)


def test_timeouts_and_aborts_are_transient() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("MODEL", request=request)

    def abort(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("MODEL", request=request)

    for handler in (timeout, abort):
        with pytest.raises(TransientError):
            _writer(httpx.MockTransport(handler)).renew(SUBSCRIPTION, AT + dt.timedelta(days=3), AT)


def _keeper(api: FakeSubscriptionApi) -> tuple[Keeper, FakeAlarms, RecordingMetrics]:
    alarms, metrics = FakeAlarms(), RecordingMetrics()
    settings = KeeperSettings({MAILBOX: MAILBOX_ID, OTHER: OTHER_ID}, NOTIFY_URL, LIFECYCLE_URL, lambda _code: STATE)
    return Keeper(api, settings, alarms, metrics), alarms, metrics


def test_the_keeper_creates_what_is_missing_and_renews_what_ends_soon() -> None:
    soon = FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(hours=10))
    older = FakeSub("cccccccc-cccc-4ccc-8ccc-cccccccccccc", inbox(MAILBOX_ID), AT + dt.timedelta(hours=2))
    api = FakeSubscriptionApi([older, soon, older])  # the newest counts, wherever it is listed
    keeper, alarms, metrics = _keeper(api)
    report = keeper.keep(AT)
    assert (report.created, report.renewed, report.failed, report.outside) == ([OTHER], [MAILBOX], [], 0)
    assert api.calls == ["list", f"create:{OTHER_ID}", f"renew:{SUBSCRIPTION}"]
    assert alarms.raised == []
    assert metrics.names() == ["emh.subscription.lifetime_s", "emh.subscription.lifetime_s"]
    again = keeper.keep(AT + dt.timedelta(minutes=5))
    assert (again.created, again.renewed) == ([], [])
    assert [r[0] for r in metrics.recorded[2:]] == ["emh.subscription.lifetime_s"] * 2


def test_a_subscription_v2_does_not_know_is_reported_never_removed() -> None:
    elsewhere = "https://other-model.example.com/hook"  # not V2's own URL: it does not hold back V2's subscriptions
    foreign = FakeSub(
        "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        "users/99999999-9999-4999-8999-999999999999/messages",
        AT + dt.timedelta(days=2),
        notification_url=elsewhere,
    )
    no_lifecycle = FakeSub("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee", inbox(MAILBOX_ID), AT + dt.timedelta(days=2), False, elsewhere)
    api = FakeSubscriptionApi([foreign, no_lifecycle])
    keeper, alarms, _ = _keeper(api)
    report = keeper.keep(AT)
    assert report.outside == 2
    assert alarms.codes() == ["subscription.outside_allowlist"] * 2
    assert all(len(key) == 64 for _, key in alarms.raised)
    assert sorted(report.created) == sorted([MAILBOX, OTHER])
    assert not any(c.startswith("delete") for c in api.calls)


OLD_URL = NOTIFY_URL + "?v=0badc0de"
OTHER_SUB = "ffffffff-ffff-4fff-8fff-ffffffffffff"


def test_after_a_rotation_the_old_subscription_is_shortened_and_a_new_one_replaces_it() -> None:
    old = FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(days=2), notification_url=OLD_URL)
    api = FakeSubscriptionApi([old, FakeSub(OTHER_SUB, inbox(OTHER_ID), AT + dt.timedelta(days=2))])
    keeper, alarms, _ = _keeper(api)
    report = keeper.keep(AT)
    assert (report.stale, report.retired, report.created, report.renewed) == (1, [MAILBOX], [MAILBOX], [])
    assert api.calls == ["list", f"renew:{SUBSCRIPTION}", f"create:{MAILBOX_ID}"]
    assert next(s for s in api.live if s.id == SUBSCRIPTION).expires == AT + RETIRE  # shortened, never extended
    assert alarms.raised == []
    again = keeper.keep(AT + dt.timedelta(minutes=5))  # shortened once: no second PATCH of the old one
    assert (again.stale, again.retired, again.created) == (1, [], [])


def test_a_409_while_the_old_subscription_lives_is_waiting_and_without_one_it_alarms() -> None:
    """Graph documents a 409 for a second subscription of the same resource and change type (EM18-17)."""
    old = FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(minutes=50), notification_url=OLD_URL)
    api = FakeSubscriptionApi([old, FakeSub(OTHER_SUB, inbox(OTHER_ID), AT + dt.timedelta(days=2))], conflict={MAILBOX_ID})
    keeper, alarms, _ = _keeper(api)
    report = keeper.keep(AT)
    assert (report.stale, report.retired, report.waiting, report.failed) == (1, [], [MAILBOX], [])
    assert alarms.raised == []  # the old one ends within the hour; then Graph accepts the new one
    api.live = [FakeSub(OTHER_SUB, inbox(OTHER_ID), AT + dt.timedelta(days=2))]
    assert keeper.keep(AT).waiting == [MAILBOX]
    assert alarms.raised == [("subscription.conflict", MAILBOX)]  # nothing V2 can see explains this 409


def test_a_failed_shortening_is_a_notice_the_old_one_still_runs_out() -> None:
    old = FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(days=2), notification_url=OLD_URL)
    api = FakeSubscriptionApi([old, FakeSub(OTHER_SUB, inbox(OTHER_ID), AT + dt.timedelta(days=2))], fail={"renew"})
    keeper, alarms, _ = _keeper(api)
    report = keeper.keep(AT)
    assert (report.retired, report.created) == ([], [MAILBOX])
    assert alarms.raised == [("subscription.retire_failed", MAILBOX)]


def test_v2s_own_url_on_a_resource_it_cannot_read_stops_new_subscriptions() -> None:
    """Else a resource Graph wrote differently would mean a new subscription every five minutes."""
    strange = FakeSub(SUBSCRIPTION, f"users/{MAILBOX_ID}/mailFolders('AAMkAD-MODEL')/messages", AT + dt.timedelta(days=2))
    api = FakeSubscriptionApi([strange])
    keeper, alarms, _ = _keeper(api)
    report = keeper.keep(AT)
    assert (report.outside, report.unattributed, report.created, report.waiting) == (1, 1, [], [OTHER, MAILBOX])
    assert alarms.codes() == ["subscription.outside_allowlist"]
    assert api.calls == ["list"]


@pytest.mark.parametrize(
    "resource",
    [
        f"users/{MAILBOX_ID}/mailFolders('inbox')/messages",
        f"/users/{MAILBOX_ID}/mailFolders('inbox')/messages",
        f"Users('{MAILBOX_ID}')/MailFolders('Inbox')/Messages",
        f"users/{MAILBOX_ID.upper()}@22222222-2222-4222-8222-222222222222/mailFolders('inbox')/messages",
    ],
)
def test_the_keeper_reads_the_inbox_in_the_forms_graph_writes(resource: str) -> None:
    api = FakeSubscriptionApi([FakeSub(SUBSCRIPTION, resource, AT + dt.timedelta(days=2))])
    keeper, alarms, _ = _keeper(api)
    report = keeper.keep(AT)
    assert (report.outside, report.created) == (0, [OTHER]) and alarms.raised == []


def test_a_failure_alarms_and_the_next_run_tries_again() -> None:
    api = FakeSubscriptionApi(fail={"list"})
    keeper, alarms, _ = _keeper(api)
    assert keeper.keep(AT).failed == [OTHER, MAILBOX]
    assert alarms.raised == [("subscription.renew_failed", OTHER), ("subscription.renew_failed", MAILBOX)]
    api.fail = {"create"}
    assert keeper.keep(AT).failed == [OTHER, MAILBOX]
    api.fail = set()
    api.live = [
        FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(hours=1)),
        FakeSub("ffffffff-ffff-4fff-8fff-ffffffffffff", inbox(OTHER_ID), AT + dt.timedelta(days=2)),
    ]
    api.fail = {"renew"}
    assert keeper.keep(AT).failed == [MAILBOX]


def test_reauthorization_is_one_patch_of_the_current_subscription() -> None:
    current = FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(days=2))
    api = FakeSubscriptionApi([current, FakeSub(OTHER_SUB, inbox(OTHER_ID), AT + dt.timedelta(days=2))])
    keeper, alarms, _ = _keeper(api)
    report = keeper.lifecycle(MAILBOX, WakeReason.REAUTHORIZE, SUBSCRIPTION, AT)
    assert (report.reauthorized, report.renewed) == ([MAILBOX], [MAILBOX])
    assert api.calls == ["list", f"renew:{SUBSCRIPTION}"] and alarms.raised == []
    api.fail = {"renew"}
    assert keeper.lifecycle(MAILBOX, WakeReason.REAUTHORIZE, SUBSCRIPTION, AT).reauthorized == []
    assert alarms.raised == [("subscription.renew_failed", MAILBOX)]


def test_an_old_generation_is_not_reauthorized_and_a_removed_one_is_created_again() -> None:
    old = FakeSub(SUBSCRIPTION, inbox(MAILBOX_ID), AT + dt.timedelta(days=2), notification_url=OLD_URL)
    api = FakeSubscriptionApi([old, FakeSub(OTHER_SUB, inbox(OTHER_ID), AT + dt.timedelta(days=2))])
    keeper, _, _ = _keeper(api)
    report = keeper.lifecycle(MAILBOX, WakeReason.REAUTHORIZE, SUBSCRIPTION, AT)
    assert (report.reauthorized, report.retired, report.created) == ([], [MAILBOX], [MAILBOX])
    api = FakeSubscriptionApi([FakeSub(OTHER_SUB, inbox(OTHER_ID), AT + dt.timedelta(days=2))])
    keeper, _, _ = _keeper(api)
    assert keeper.lifecycle(MAILBOX, WakeReason.RECREATE, SUBSCRIPTION, AT).created == [MAILBOX]
    assert keeper.lifecycle(MAILBOX, WakeReason.REAUTHORIZE, "99999999-9999-4999-8999-999999999999", AT).created == []


def test_missed_and_unknown_mailboxes_touch_nothing_and_a_failed_list_alarms() -> None:
    api = FakeSubscriptionApi()
    keeper, alarms, _ = _keeper(api)
    assert keeper.lifecycle(MAILBOX, WakeReason.MISSED, SUBSCRIPTION, AT).created == []
    assert keeper.lifecycle("UNKNOWN-HOU01", WakeReason.RECREATE, SUBSCRIPTION, AT).created == []
    assert api.calls == []
    api.fail = {"list"}
    assert keeper.lifecycle(MAILBOX, WakeReason.RECREATE, SUBSCRIPTION, AT).failed == [MAILBOX]
    assert alarms.raised == [("subscription.renew_failed", MAILBOX)]
