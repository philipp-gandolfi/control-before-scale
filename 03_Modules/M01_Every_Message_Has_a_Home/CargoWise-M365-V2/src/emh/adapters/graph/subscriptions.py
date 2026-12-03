"""The subscription writer (C5; Design 2A.3 and 0.4; ADR-016): the first Graph module that writes, and it writes only
subscriptions. Only the wiring in `emh.app` may import it (import-linter contract `writers-only-from-the-app`, O19).

- `POST /subscriptions` and `PATCH /subscriptions/{id}`; nothing else, and no DELETE: a subscription V2 does not want
  is reported, never removed (Design 5.8). A PATCH of the expiry renews and reauthorizes in one request; Microsoft
  warns against a `POST .../reauthorize` and a PATCH of one subscription within ten minutes, so V2 never sends the
  first (EM17 G-F66).
- A 409 is `ConflictError`: Graph documents that a second subscription for the same resource and change type is
  refused, as after a rotation of the secret while the old subscription lives (EM18-17).
- A mailbox's inbox, change type `created`, without resource data, TLS 1.2 at least, the mailbox's own `clientState`,
  and a lifecycle URL, so that Graph reports reauthorization, removal and missed notifications.
- Every request carries `Prefer: IdType="ImmutableId"`, also when subscribing (Engineering Standard 2).
- No retry: a create whose answer is lost may have created the subscription, and the keeper's next list shows it.
- A next link is followed only if its path is exactly `/v1.0/subscriptions`, with a query and nothing else (EM17 G-F69).
- Graph allows at most 10,080 minutes for a message subscription without resource data and sets anything under 45
  minutes to 45; the writer refuses a lifetime outside that range.
"""

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from emh.inbound.ports import ConflictError, DeniedError, ThrottledError, TransientError, UnknownSourceError

GRAPH = "https://graph.microsoft.com/v1.0"
IMMUTABLE = 'IdType="ImmutableId"'
MAX_LIFETIME = dt.timedelta(minutes=10080)
MIN_LIFETIME = dt.timedelta(minutes=45)
GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
HTTPS = re.compile(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?/[A-Za-z0-9/_.-]*(?:\?v=[0-9a-f]{8})?")
RESOURCE = "users/{}/mailFolders('inbox')/messages"
NEXT = re.compile(re.escape(GRAPH) + r"/subscriptions(?:\?[^\s#]*)?")  # the path exactly, then a query (G-F69)


class SubscriptionError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Subscription:
    id: str
    resource: str
    expires: dt.datetime
    lifecycle: bool  # has a lifecycle URL
    notification_url: str = ""  # carries the generation of the clientState secret (?v=...)


def _time(at: dt.datetime) -> str:
    if at.tzinfo is None:
        raise SubscriptionError("a subscription's expiry has a time zone")
    return at.astimezone(dt.UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse(body: Any) -> Subscription:
    try:
        sub_id, resource, expires = str(body["id"]), str(body["resource"]), str(body["expirationDateTime"])
        when = dt.datetime.fromisoformat(expires.replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError) as exc:
        raise UnknownSourceError("a subscription that is not Graph's shape") from exc
    if not GUID.fullmatch(sub_id) or when.tzinfo is None:
        raise UnknownSourceError("a subscription ID is a GUID and its expiry has a zone")
    return Subscription(
        sub_id, resource, when, bool(body.get("lifecycleNotificationUrl")), str(body.get("notificationUrl") or "")
    )


class SubscriptionWriter:
    def __init__(self, token: Callable[[], str], *, transport: httpx.BaseTransport | None = None, timeout: float = 10.0) -> None:
        self._token = token
        self._client = httpx.Client(transport=transport, timeout=timeout, follow_redirects=False)

    def close(self) -> None:
        self._client.close()

    def _send(self, method: str, path: str, payload: dict[str, Any] | None) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._token()}", "Prefer": IMMUTABLE}
        try:
            response = self._client.request(method, f"{GRAPH}{path}", headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise TransientError("timeout") from exc
        except httpx.TransportError as exc:
            raise TransientError("aborted") from exc
        code = response.status_code
        if code < 300:
            return response
        if code == 429:
            try:
                after = max(0.0, float(response.headers.get("Retry-After", "")))
            except ValueError:
                after = 60.0
            raise ThrottledError(after)
        if code in (500, 502, 503, 504):
            raise TransientError(str(code))
        if code in (401, 403):
            raise DeniedError(str(code))
        if code == 409:
            raise ConflictError(str(code))
        raise UnknownSourceError(str(code))  # a 404 too: the subscription is gone, the keeper creates a new one

    def create(
        self,
        *,
        mailbox_id: str,
        notification_url: str,
        lifecycle_url: str,
        client_state: str,
        expires: dt.datetime,
        at: dt.datetime,
    ) -> Subscription:
        if not GUID.fullmatch(mailbox_id):
            raise SubscriptionError("a mailbox is subscribed by its directory ID")
        if not (HTTPS.fullmatch(notification_url) and HTTPS.fullmatch(lifecycle_url)):
            raise SubscriptionError("the webhook URLs are https")
        if not re.fullmatch(r"[0-9a-f]{64}", client_state):
            raise SubscriptionError("a client state is the mailbox's HMAC")
        self._lifetime(expires, at)
        payload = {
            "changeType": "created",
            "notificationUrl": notification_url,
            "lifecycleNotificationUrl": lifecycle_url,
            "resource": RESOURCE.format(mailbox_id),
            "expirationDateTime": _time(expires),
            "clientState": client_state,
            "latestSupportedTlsVersion": "v1_2",
            "includeResourceData": False,
        }
        return _parse(self._json(self._send("POST", "/subscriptions", payload)))

    def renew(self, subscription_id: str, expires: dt.datetime, at: dt.datetime) -> Subscription:
        self._id(subscription_id)
        self._lifetime(expires, at)
        return _parse(
            self._json(self._send("PATCH", f"/subscriptions/{subscription_id}", {"expirationDateTime": _time(expires)}))
        )

    def subscriptions(self) -> list[Subscription]:
        """This application's subscriptions, every page."""
        found: list[Subscription] = []
        url: str | None = "/subscriptions"
        while url is not None:
            body = self._json(self._send("GET", url, None))
            values = body.get("value")
            if not isinstance(values, list):
                raise UnknownSourceError("a subscription list that is not Graph's shape")
            found += [_parse(v) for v in values]
            link = body.get("@odata.nextLink")
            if link is not None and (not isinstance(link, str) or not NEXT.fullmatch(link)):
                raise UnknownSourceError("a next link outside Graph's subscriptions is never followed")
            url = None if link is None else link[len(GRAPH) :]
        return found

    @staticmethod
    def _json(response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError as exc:
            raise UnknownSourceError("a Graph answer that is not JSON") from exc
        if not isinstance(body, dict):
            raise UnknownSourceError("a Graph answer that is not an object")
        return body

    @staticmethod
    def _id(subscription_id: str) -> None:
        if not GUID.fullmatch(subscription_id):
            raise SubscriptionError("a subscription ID is a GUID")

    @staticmethod
    def _lifetime(expires: dt.datetime, at: dt.datetime) -> None:
        if not MIN_LIFETIME <= expires - at <= MAX_LIFETIME:
            raise SubscriptionError("a message subscription lives 45 to 10,080 minutes")
