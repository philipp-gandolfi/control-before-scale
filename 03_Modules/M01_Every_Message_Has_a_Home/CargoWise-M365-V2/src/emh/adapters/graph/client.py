"""The Graph read adapter (ADR-005, Design 2A.3): message delta per folder and per page, a message's MIME, and the
JSON of a List or SharePoint resource for the library reader of C4 (Design 4.1).

- Only GET. This module has no other HTTP method, and a static test keeps it so: nothing is sent, moved or deleted.
- Every request carries `Prefer: IdType="ImmutableId"`; `_get` refuses to send one without it.
- `@odata.nextLink` and `@odata.deltaLink` are followed only on Graph's own host: a page cannot send the client
  elsewhere with the token.
- No automatic retry: 429 reports `Retry-After`, 503 and timeouts are `TransientError`, a rejected delta token (410,
  `syncStateNotFound`) is `SyncStateNotFoundError`, 403 is `DeniedError`, anything else `UnknownSourceError`. Capture decides.
- Bodies of errors are never logged or kept; only the error code is read (R3). A 404 carries Graph's `error.code`, so
  capture can tell a message that is not there (`ErrorItemNotFound`) from any other 404 (EM19 G-F75).
- The MIME stream is counted while it is read and stops at the byte cap (Design 2A.6).
The access token comes from a callable (managed identity in the tenant); no credential lives in the repository.
"""

import re
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

import httpx

from emh.inbound.ports import (
    DeniedError,
    GoneError,
    Item,
    Page,
    SyncStateNotFoundError,
    ThrottledError,
    TransientError,
    UnknownSourceError,
)

GRAPH = "https://graph.microsoft.com/v1.0"
GRAPH_HOST = "graph.microsoft.com"
IMMUTABLE = 'IdType="ImmutableId"'
SELECT = "id,changeKey,receivedDateTime"
ERROR_CODE = re.compile(r"[A-Za-z][A-Za-z0-9_.]{0,63}")


def _retry_after(response: httpx.Response) -> float:
    try:
        return max(0.0, float(response.headers.get("Retry-After", "")))
    except ValueError:
        return 60.0  # Graph sends seconds; anything unreadable waits a minute


def _error_code(response: httpx.Response) -> str:
    """Graph's `error.code`, and nothing else of the body (R3); `unknown` when there is none that looks like a code."""
    try:
        response.read()
        code = response.json()["error"]["code"]
    except (httpx.HTTPError, httpx.StreamError, ValueError, KeyError, TypeError):
        return "unknown"
    return code if isinstance(code, str) and ERROR_CODE.fullmatch(code) else "unknown"


class GraphReader:
    def __init__(
        self,
        token: Callable[[], str],
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 30.0,
        page_size: int = 50,
    ) -> None:
        self._token = token
        self._page_size = page_size
        self._client = httpx.Client(transport=transport, timeout=timeout, follow_redirects=False)

    def close(self) -> None:
        self._client.close()

    def _headers(self) -> list[tuple[str, str]]:
        return [
            ("Authorization", f"Bearer {self._token()}"),
            ("Prefer", IMMUTABLE),
            ("Prefer", f"odata.maxpagesize={self._page_size}"),
        ]

    def _get(self, url: str, headers: list[tuple[str, str]]) -> httpx.Response:
        if urlsplit(url).hostname != GRAPH_HOST or urlsplit(url).scheme != "https":
            raise UnknownSourceError("a link outside Graph is never followed")
        if ("Prefer", IMMUTABLE) not in headers:
            raise UnknownSourceError("an Outlook request without immutable IDs is refused")
        try:
            response = self._client.get(url, headers=headers)
        except httpx.TimeoutException as exc:
            raise TransientError("timeout") from exc
        except httpx.TransportError as exc:
            raise TransientError("aborted") from exc
        self._raise_for(response)
        return response

    @staticmethod
    def _raise_for(response: httpx.Response) -> None:
        code = response.status_code
        if code < 300:
            return
        if code == 429:
            raise ThrottledError(_retry_after(response))
        if code in (500, 502, 503, 504):
            raise TransientError(str(code))
        if code == 410:
            raise SyncStateNotFoundError("410")
        if code in (401, 403):
            raise DeniedError(str(code))
        if code == 404:
            raise GoneError(_error_code(response))
        raise UnknownSourceError(str(code))

    def delta_page(self, mailbox: str, folder: str, link: str | None) -> Page:
        url = link or f"{GRAPH}/users/{quote(mailbox)}/mailFolders/{quote(folder)}/messages/delta?$select={SELECT}"
        response = self._get(url, self._headers())
        try:
            body: dict[str, Any] = response.json()
            items = tuple(
                Item(str(v["id"]), str(v.get("changeKey", "")), str(v.get("receivedDateTime", "")), "@removed" in v)
                for v in body["value"]
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise UnknownSourceError("a delta page that is not Graph's shape") from exc
        return Page(items, body.get("@odata.nextLink"), body.get("@odata.deltaLink"))

    def mime(self, mailbox: str, immutable_id: str, max_bytes: int) -> bytes | None:
        """The message's MIME. Past the byte cap, counted on the stream, the reading stops and the first `max_bytes + 1`
        bytes come back: the parser sees the cap passed and reads the headers only, so the message reaches the review
        list with `cap_exceeded` instead of being lost (C5 v3)."""
        url = f"{GRAPH}/users/{quote(mailbox)}/messages/{quote(immutable_id, safe='')}/$value"
        try:
            with self._client.stream("GET", url, headers=self._headers()) as response:
                self._raise_for(response)
                data = bytearray()
                for chunk in response.iter_bytes():
                    data += chunk
                    if len(data) > max_bytes:
                        return bytes(data[: max_bytes + 1])
                return bytes(data)
        except httpx.TimeoutException as exc:
            raise TransientError("timeout") from exc
        except httpx.TransportError as exc:
            raise TransientError("aborted") from exc

    def get_json(
        self, path: str, params: Mapping[str, str] | None = None, *, extra: Mapping[str, str] | None = None
    ) -> dict[str, Any]:
        """One GET of a Graph v1.0 resource outside Outlook, such as a SharePoint list item (C4). The immutable-ID
        preference does not apply there and does no harm (EM08-73); host, redirect and error rules are the same."""
        query = "" if not params else "?" + urlencode(params, quote_via=quote)
        headers = self._headers() + [(k, v) for k, v in (extra or {}).items()]
        response = self._get(f"{GRAPH}{path}{query}", headers)
        try:
            body = response.json()
        except ValueError as exc:
            raise UnknownSourceError("a Graph answer that is not JSON") from exc
        if not isinstance(body, dict):
            raise UnknownSourceError("a Graph answer that is not an object")
        return body
