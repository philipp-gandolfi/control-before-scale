"""A high-fidelity fake of Microsoft Graph's message delta and `$value` endpoints, on httpx.MockTransport.

Shapes follow Microsoft's public examples for `message: delta` (value, @odata.nextLink, @odata.deltaLink, @removed)
and for errors ({"error": {"code", "message"}}); there are no recordings. Faults are queued per call: 429 with
Retry-After, 503, timeout, abort mid-page, 410 syncStateNotFound, 403, 404, malformed JSON, a lost response.
The fake refuses any method but GET and any Outlook request without `Prefer: IdType="ImmutableId"`.
"""

import json
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlsplit

import httpx

BASE = "https://graph.microsoft.com/v1.0"


@dataclass
class FakeMessage:
    id: str
    change_key: str
    received: str
    mime: bytes = b""
    removed: bool = False


@dataclass
class FakeGraph:
    folders: dict[tuple[str, str], list[FakeMessage]] = field(default_factory=dict)
    page_size: int = 2
    faults: list[str] = field(default_factory=list)  # one fault per upcoming call, "" for none
    requests: list[httpx.Request] = field(default_factory=list)
    expired_tokens: set[str] = field(default_factory=set)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _error(self, status: int, code: str, headers: dict[str, str] | None = None) -> httpx.Response:
        return httpx.Response(status, json={"error": {"code": code, "message": "MODEL fake"}}, headers=headers)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method != "GET":
            return self._error(405, "MethodNotAllowed")
        if 'IdType="ImmutableId"' not in request.headers.get_list("prefer"):
            return self._error(400, "ImmutableIdRequired")
        fault = self.faults.pop(0) if self.faults else ""
        if fault == "429":
            return self._error(429, "TooManyRequests", {"Retry-After": "7"})
        if fault == "429-bad":
            return self._error(429, "TooManyRequests", {"Retry-After": "soon"})
        if fault == "503":
            return self._error(503, "ServiceUnavailable")
        if fault == "timeout":
            raise httpx.ReadTimeout("MODEL timeout", request=request)
        if fault == "abort":
            raise httpx.RemoteProtocolError("MODEL abort mid-page", request=request)
        if fault == "403":
            return self._error(403, "ErrorAccessDenied")
        if fault == "404":
            return self._error(404, "ErrorItemNotFound")
        if fault == "bad-json":
            return httpx.Response(200, content=b"{not json")
        if fault == "bad-shape":
            return httpx.Response(200, json={"items": []})
        path = urlsplit(str(request.url)).path.removeprefix("/v1.0")
        parts = path.split("/")
        if parts[-1] == "$value":
            user, mid = parts[2], parts[4]
            for msgs in (m for (u, _), m in self.folders.items() if u == user):
                for m in msgs:
                    if m.id == mid:
                        return httpx.Response(200, content=m.mime)
            return self._error(404, "ErrorItemNotFound")
        user, folder = parts[2], parts[4]
        query = parse_qs(urlsplit(str(request.url)).query)
        token = (query.get("$deltatoken") or [""])[0]
        if token in self.expired_tokens:
            return self._error(410, "SyncStateNotFoundError")
        start = int((query.get("$skiptoken") or ["0"])[0])
        msgs = self.folders.get((user, folder), [])
        if token:
            start = int(token)
        chunk = msgs[start : start + self.page_size]
        value = []
        for m in chunk:
            entry: dict[str, object] = {"@odata.type": "#microsoft.graph.message", "id": m.id}
            if m.removed:
                entry["@removed"] = {"reason": "deleted"}
            else:
                entry.update({"@odata.etag": f'W/"{m.change_key}"', "changeKey": m.change_key, "receivedDateTime": m.received})
            value.append(entry)
        body: dict[str, object] = {"@odata.context": f"{BASE}/$metadata#Collection(message)", "value": value}
        nxt = start + len(chunk)
        url = f"{BASE}/users/{user}/mailFolders/{folder}/messages/delta"
        if nxt < len(msgs):
            body["@odata.nextLink"] = f"{url}?$skiptoken={nxt}"
        else:
            body["@odata.deltaLink"] = f"{url}?$deltatoken={nxt}"
        if fault == "lost":  # the server answered, the client never saw it
            raise httpx.ReadError("MODEL lost response", request=request)
        return httpx.Response(200, content=json.dumps(body).encode())
