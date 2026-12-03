"""MODEL fakes for the app layer of C5: a queue, alarms, metrics checked against the catalog, and Graph's subscriptions.
Tenant, mailboxes and directory IDs are invented (MODEL); hosts are RFC 2606 or Microsoft's own."""

import datetime as dt
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from emh.app.webhook import Settings, client_state
from emh.inbound.ports import ConflictError, TransientError
from emh.obs.metrics import OtelMetrics
from emh.ports.queue import QueueError, Wake

TENANT = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
MAILBOX = "OCEAN-IMPORT-HOU01"
MAILBOX_ID = "7f3c2b1a-0d4e-4f5a-8b6c-1d2e3f4a5b6c"
OTHER = "AIR-EXPORT-HOU01"
OTHER_ID = "11111111-2222-4333-8444-555555555555"
SECRET = b"MODEL-secret-from-key-vault"
SUBSCRIPTION = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
AT = dt.datetime(2026, 11, 29, 14, 0, tzinfo=dt.UTC)
NOTIFY_URL = "https://emh-model.example.com/api/graph/notify"
LIFECYCLE_URL = "https://emh-model.example.com/api/graph/lifecycle"


def settings() -> Settings:
    return Settings(TENANT, {MAILBOX: MAILBOX_ID, OTHER: OTHER_ID}, SECRET)


def note(**override: object) -> dict[str, object]:
    """A change notification as Graph sends one without resource data."""
    base: dict[str, object] = {
        "subscriptionId": SUBSCRIPTION,
        "subscriptionExpirationDateTime": "2026-12-02T14:00:00Z",
        "changeType": "created",
        "resource": f"Users/{MAILBOX_ID}/Messages/AAMkAD-MODEL-1=",
        "resourceData": {
            "@odata.type": "#Microsoft.Graph.Message",
            "@odata.id": f"Users/{MAILBOX_ID}/Messages/AAMkAD-MODEL-1=",
            "@odata.etag": 'W/"MODEL"',
            "id": "AAMkAD-MODEL-1=",
        },
        "clientState": client_state(SECRET, TENANT, MAILBOX),
        "tenantId": TENANT,
    }
    base.update(override)
    return {k: v for k, v in base.items() if v is not None}


def lifecycle_note(event: str, **override: object) -> dict[str, object]:
    base: dict[str, object] = {
        "subscriptionId": SUBSCRIPTION,
        "subscriptionExpirationDateTime": "2026-12-02T14:00:00Z",
        "tenantId": TENANT,
        "clientState": client_state(SECRET, TENANT, MAILBOX),
        "lifecycleEvent": event,
    }
    base.update(override)
    return {k: v for k, v in base.items() if v is not None}


def batch(*notes: dict[str, object]) -> bytes:
    return json.dumps({"value": list(notes)}).encode()


@dataclass(slots=True)
class FakeQueue:
    sent: list[Wake] = field(default_factory=list)
    fail: bool = False

    def send(self, wakes: Sequence[Wake]) -> None:
        if self.fail:
            raise QueueError("MODEL: the namespace refused")
        self.sent += list(wakes)


@dataclass(slots=True)
class FakeAlarms:
    raised: list[tuple[str, str]] = field(default_factory=list)

    def alarm(self, code: str, key_hash: str) -> None:
        self.raised.append((code, key_hash))

    def codes(self) -> list[str]:
        return [c for c, _ in self.raised]


@dataclass(slots=True)
class RecordingMetrics:
    """The real metrics port over an in-memory meter, plus a list of what was recorded."""

    recorded: list[tuple[str, float, dict[str, object]]] = field(default_factory=list)
    reader: InMemoryMetricReader = field(default_factory=InMemoryMetricReader)
    _port: OtelMetrics | None = None

    def record(self, name: str, value: float, **attributes: object) -> None:
        if self._port is None:
            self._port = OtelMetrics(MeterProvider(metric_readers=[self.reader]).get_meter("emh.test"))
        self._port.record(name, value, **attributes)
        self.recorded.append((name, value, attributes))

    def names(self) -> list[str]:
        return [n for n, _, _ in self.recorded]


@dataclass(frozen=True, slots=True)
class FakeSub:
    id: str
    resource: str
    expires: dt.datetime
    lifecycle: bool = True
    notification_url: str = NOTIFY_URL


def inbox(mailbox_id: str) -> str:
    return f"users/{mailbox_id}/mailFolders('inbox')/messages"


@dataclass(slots=True)
class FakeSubscriptionApi:
    live: list[FakeSub] = field(default_factory=list)
    calls: list[str] = field(default_factory=list)
    fail: set[str] = field(default_factory=set)  # "list", "create", "renew"
    conflict: set[str] = field(default_factory=set)  # directory IDs for which Graph answers a create with 409
    counter: int = 0

    def _check(self, what: str) -> None:
        if what in self.fail:
            raise TransientError("MODEL 503")

    def subscriptions(self) -> list[FakeSub]:
        self.calls.append("list")
        self._check("list")
        return list(self.live)

    def create(
        self,
        *,
        mailbox_id: str,
        notification_url: str,
        lifecycle_url: str,
        client_state: str,
        expires: dt.datetime,
        at: dt.datetime,
    ) -> FakeSub:
        assert notification_url.startswith(NOTIFY_URL) and lifecycle_url == LIFECYCLE_URL
        assert len(client_state) == 64 and at <= expires
        self.calls.append(f"create:{mailbox_id}")
        self._check("create")
        if mailbox_id in self.conflict:
            raise ConflictError("409")
        self.counter += 1
        sub = FakeSub(
            f"00000000-0000-4000-8000-{self.counter:012d}", inbox(mailbox_id), expires, notification_url=notification_url
        )
        self.live.append(sub)
        return sub

    def renew(self, subscription_id: str, expires: dt.datetime, at: dt.datetime) -> FakeSub:
        assert at < expires
        self.calls.append(f"renew:{subscription_id}")
        self._check("renew")
        old = next(s for s in self.live if s.id == subscription_id)
        new = FakeSub(old.id, old.resource, expires, old.lifecycle, old.notification_url)
        self.live[self.live.index(old)] = new
        return new


# The Functions entry point's settings and its Service Bus sender, for tests/app/conftest.py and the app tests.
ENV = {
    "EMH_TENANT_ID": TENANT,
    "EMH_MAILBOXES": json.dumps({MAILBOX: MAILBOX_ID}),
    "EMH_CLIENT_STATE_SECRET": SECRET.decode() + "-and-long-enough-for-the-check",
    "EMH_PUBLIC_URL": "https://emh-model.example.com",
    "SERVICEBUS__fullyQualifiedNamespace": "emh-model.servicebus.windows.net",
    "EMH_WAKE_QUEUE": "wake",
    "AZURE_CLIENT_ID": "12345678-1234-4234-8234-123456789012",
}


@dataclass(slots=True)
class FakeSender:
    sent: list[list[Any]] = field(default_factory=list)
    fail: bool = False

    def send_messages(self, batch_: list[Any]) -> None:
        if self.fail:
            raise ConnectionError("emh-model.servicebus.windows.net refused")
        self.sent.append(batch_)
