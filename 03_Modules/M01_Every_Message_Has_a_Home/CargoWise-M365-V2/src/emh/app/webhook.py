"""The webhook (Design 0.4 and Appendix A; Engineering Standard 5): validate, wake, answer. No SQL, no Graph call.

Graph's rules, as Microsoft documents them (checked November 29, 2026):
- When a subscription is created or renewed, Graph posts `?validationToken=...`; the answer is 200 with the decoded
  token as `text/plain` within 10 seconds. The token is opaque; it is echoed, never interpreted.
- A notification counts as delivered on a 2xx within 3 seconds. A slow endpoint gets its notifications delayed and
  then dropped, an error makes Graph try again for up to 4 hours. So the webhook only checks and queues, and answers
  202; it answers 503 only when the queue refused, so that Graph delivers again.
- Lifecycle events go to their own URL: `reauthorizationRequired`, `subscriptionRemoved` and `missed`.

V2's checks, all before anything is queued:
- the tenant is Kinward Freight's;
- `clientState` is the mailbox's own value, an HMAC of the tenant and the mailbox under a secret from Key Vault,
  compared in constant time against every registered mailbox, so the notification names the mailbox it is for and a
  subscription that V2 did not create for a registered mailbox cannot wake anything. During a rotation the previous
  secret counts too, until the keeper has replaced the old subscriptions (EM18-17);
- a change notification's resource is a message of that same mailbox, by its directory ID, in any of the forms
  Microsoft shows: `users/{id}/messages/{id}`, `users/{id}@{tenant}/messages/{id}` (then the tenant is Kinward Freight's),
  `Users('{id}')/Messages('{id}')`, and with a mail folder between them (EM17 G-F61);
- no notification carries resource data: V2 subscribes without it. The four identifying fields of a basic
  notification (`@odata.type`, `@odata.id`, `@odata.etag`, `id`) are not resource data; `encryptedContent` is.
A refused notification is counted and alarmed, and the batch is still answered 202: an attacker learns nothing, and
Graph does not repeat what V2 will never accept. A refusal before the clientState matched (`webhook.tenant`,
`webhook.client_state`) can come from anyone who knows the URL, so it is a notice (severity 3) that pages only when it
repeats; a refusal after it matched is severity 2 (EM17 G-F63).
"""

import datetime as dt
import hashlib
import hmac
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from emh.app import wake
from emh.obs.metrics import Metrics
from emh.ports.effects import Alarms
from emh.ports.queue import QueueError, Wake, WakeQueue, WakeReason

MAX_TOKEN = 8192
MAX_BODY = 1_000_000
_G = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_KEY = r"(?:/[^/'()]+|\('[^/'()]+'\))"  # an ID as a path segment or as an OData key
RESOURCE = re.compile(
    rf"users(?:/(?P<u1>{_G})(?:@(?P<t1>{_G}))?|\('(?P<u2>{_G})(?:@(?P<t2>{_G}))?'\))(?:/mailFolders{_KEY})?/messages{_KEY}",
    re.IGNORECASE,
)
GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
LIFECYCLE = {
    "missed": WakeReason.MISSED,
    "reauthorizationRequired": WakeReason.REAUTHORIZE,
    "subscriptionRemoved": WakeReason.RECREATE,
}
LIFECYCLE_ALARM = {WakeReason.MISSED: "subscription.missed", WakeReason.RECREATE: "subscription.removed"}
CHANGES = frozenset({"created", "updated"})  # "deleted" wakes nothing: V2 never deletes in return
BASIC = frozenset({"@odata.type", "@odata.id", "@odata.etag", "id"})  # what a notification without resource data holds


def client_state(secret: bytes, tenant: str, mailbox: str) -> str:
    """The `clientState` of a mailbox's subscription: 64 hex characters, under Graph's limit of 128."""
    return hmac.new(secret, f"{tenant}|{mailbox}".encode(), hashlib.sha256).hexdigest()


@dataclass(frozen=True, slots=True)
class Request:
    method: str
    query: Mapping[str, str]  # decoded, as the Functions host hands it over
    body: bytes


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    body: str = ""
    content_type: str = "text/plain; charset=utf-8"


@dataclass(frozen=True, slots=True)
class Settings:
    tenant: str  # Kinward Freight's tenant ID
    mailboxes: Mapping[str, str]  # business code -> directory object ID (GUID), lowercase
    secret: bytes  # from Key Vault
    previous: bytes | None = None  # the secret before a rotation, accepted until its subscriptions are replaced

    def states(self) -> dict[str, tuple[str, ...]]:
        secrets = (self.secret,) if self.previous is None else (self.secret, self.previous)
        return {code: tuple(client_state(s, self.tenant, code) for s in secrets) for code in self.mailboxes}


@dataclass(slots=True)
class Webhook:
    settings: Settings
    queue: WakeQueue
    alarms: Alarms
    metrics: Metrics
    accepted: int = 0
    refused: dict[str, int] = field(default_factory=dict)

    def notify(self, request: Request, at: dt.datetime) -> Response:
        """The notification URL."""
        return self._handle(request, at, lifecycle=False)

    def lifecycle(self, request: Request, at: dt.datetime) -> Response:
        """The lifecycle notification URL."""
        return self._handle(request, at, lifecycle=True)

    def _handle(self, request: Request, at: dt.datetime, *, lifecycle: bool) -> Response:
        if request.method != "POST":
            return Response(405)
        token = request.query.get("validationToken")
        if token is not None:
            return Response(200, token) if 0 < len(token) <= MAX_TOKEN else Response(400)
        notes = _notifications(request.body)
        if notes is None:
            return Response(400)
        wakes: list[Wake] = []
        keys: dict[str, str] = {}  # refusal code -> alarm key: one alarm per code and batch
        counts: dict[str, int] = {}  # outcome -> notifications, for the metric
        states = self.settings.states()
        for note in notes:
            result = self._lifecycle(note, states, at) if lifecycle else self._change(note, states, at)
            if isinstance(result, Wake):
                wakes.append(result)
                if result.reason in LIFECYCLE_ALARM:
                    self.alarms.alarm(LIFECYCLE_ALARM[result.reason], result.mailbox)
                continue
            outcome = "ignored" if result is None else result[0]
            counts[outcome] = counts.get(outcome, 0) + 1
            if result is not None:
                keys.setdefault(result[0], result[1])
                self.refused[result[0]] = self.refused.get(result[0], 0) + 1
        for code, key in sorted(keys.items()):
            self.alarms.alarm(code, key)
        if wakes:
            try:
                self.queue.send(wakes)
            except QueueError:
                self.alarms.alarm("webhook.queue", wakes[0].mailbox)
                counts["webhook.queue"] = len(wakes)
                self._count(counts)
                return Response(503)
            counts["accepted"] = len(wakes)
        self.accepted += len(wakes)
        self._count(counts)
        return Response(202)

    def _count(self, counts: Mapping[str, int]) -> None:
        for outcome, count in sorted(counts.items()):
            self.metrics.record("emh.webhook.notifications", count, outcome=outcome)

    def _common(self, note: Mapping[str, object], states: Mapping[str, tuple[str, ...]]) -> str | tuple[str, str]:
        """The mailbox the notification is for, or the refusal and its alarm key."""
        subscription = note.get("subscriptionId")
        key = _key(subscription)
        if note.get("tenantId") != self.settings.tenant:
            return ("webhook.tenant", key)
        given = note.get("clientState")
        matched = None
        for code, values in sorted(states.items()):  # every mailbox and secret, so the time tells nothing
            for expected in values:
                if hmac.compare_digest(str(given).encode(), expected.encode()) and isinstance(given, str):
                    matched = code
        if matched is None:
            return ("webhook.client_state", key)
        if not isinstance(subscription, str) or not GUID.fullmatch(subscription):
            return ("webhook.subscription", key)
        return matched

    def _change(
        self, note: Mapping[str, object], states: Mapping[str, tuple[str, ...]], at: dt.datetime
    ) -> Wake | tuple[str, str] | None:
        if "lifecycleEvent" in note:
            return ("webhook.subscription", _key(note.get("subscriptionId")))
        mailbox = self._common(note, states)
        if not isinstance(mailbox, str):
            return mailbox
        key = _key(note.get("subscriptionId"))
        data = note.get("resourceData")
        if "encryptedContent" in note or (data is not None and (not isinstance(data, Mapping) or set(data) - BASIC)):
            return ("webhook.resource_data", key)
        resource = note.get("resource")
        found = RESOURCE.fullmatch(resource) if isinstance(resource, str) else None
        if found is None or (found.group("u1") or found.group("u2")).lower() != self.settings.mailboxes[mailbox]:
            return ("webhook.subscription", key)
        tenant = found.group("t1") or found.group("t2")
        if tenant is not None and tenant.lower() != self.settings.tenant:
            return ("webhook.subscription", key)
        change = note.get("changeType")
        if change not in CHANGES:
            return None
        return wake.notified(mailbox, str(change), str(resource), at)

    def _lifecycle(
        self, note: Mapping[str, object], states: Mapping[str, tuple[str, ...]], at: dt.datetime
    ) -> Wake | tuple[str, str] | None:
        mailbox = self._common(note, states)
        if not isinstance(mailbox, str):
            return mailbox
        reason = LIFECYCLE.get(str(note.get("lifecycleEvent")))
        if reason is None:
            return ("webhook.subscription", _key(note.get("subscriptionId")))
        return wake.lifecycle(mailbox, reason, str(note["subscriptionId"]), str(note.get("subscriptionExpirationDateTime")), at)


def _key(subscription: object) -> str:
    """The alarm key of a notification: the hash of its subscription ID, never the ID or the notification."""
    return hashlib.sha256(str(subscription).encode("utf-8")).hexdigest()


def _notifications(body: bytes) -> Sequence[Mapping[str, object]] | None:
    if len(body) > MAX_BODY:
        return None
    try:
        raw = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(raw, Mapping) or not isinstance(raw.get("value"), list):
        return None
    notes: list[object] = raw["value"]
    if not all(isinstance(n, Mapping) for n in notes):
        return None
    return [n for n in notes if isinstance(n, Mapping)]
