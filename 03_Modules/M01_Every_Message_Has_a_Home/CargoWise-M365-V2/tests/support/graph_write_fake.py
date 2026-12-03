"""A Graph tenant for the effect writers (C7): one mailbox and one document library behind `httpx.MockTransport`.

It answers only the requests the writers make, as Graph v1.0 documents them, and it can lose a response after it
applied the request, drop a request before it arrives, throttle or fail. Nothing in it is ever removed.
"""

import itertools
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from emh.adapters.graph.writers import KEY_PROPERTY, Graph

USER = "11111111-2222-4333-8444-555555555555"  # MODEL directory object ID of the pilot mailbox
DRIVE = "b!MODEL-drive"
INBOX, DRAFTS, SENT = "inbox-id", "drafts-id", "sent-id"
ALIASES = {"inbox": INBOX, "drafts": DRAFTS}
FAULTS = ("lose", "drop", "throttle", "fail", "404", "412")


@dataclass
class Tenant:
    messages: dict[str, dict[str, Any]] = field(default_factory=dict)  # id -> categories, folder, prop, comment
    folders: dict[str, dict[str, Any]] = field(default_factory=dict)  # id -> name, parent, prop
    masters: dict[str, str] = field(default_factory=dict)  # display name -> color
    files: dict[str, dict[str, Any]] = field(default_factory=dict)  # path -> id, content, title
    log: list[tuple[str, str]] = field(default_factory=list)
    faults: list[tuple[str, str, str]] = field(default_factory=list)  # (method, path pattern, fault), used once each
    page: int = 2  # folders per page, so a walk follows next links
    ids: Any = field(default_factory=lambda: itertools.count(1))
    before: list[tuple[str, str, Callable[[], None]]] = field(default_factory=list)  # a person acts first, once each
    sent: list[dict[str, Any]] = field(default_factory=list)  # the JSON bodies the writers sent, in order

    def put_message(self, message: str, folder: str = INBOX, categories: list[str] | None = None, body: str = "") -> None:
        self.messages[message] = {"categories": list(categories or []), "folder": ALIASES.get(folder, folder), "body": body}
        self.touch(self.messages[message])

    def touch(self, item: dict[str, Any]) -> None:
        """A new version of an item: Graph gives it a new eTag on every change."""
        item["etag"] = f'W/"MODEL-{next(self.ids)}"'

    def put_folder(self, name: str, parent: str = INBOX, prop: str | None = None) -> str:
        fid = f"folder-{next(self.ids)}"
        self.folders[fid] = {"name": name, "parent": ALIASES.get(parent, parent), "prop": prop}
        return fid

    def plan(self, method: str, pattern: str, fault: str) -> None:
        assert fault in FAULTS
        self.faults.append((method, pattern, fault))

    def writes(self) -> list[tuple[str, str]]:
        return [(m, p) for m, p in self.log if m != "GET"]

    def graph(self, *, timeout: float = 10.0) -> Graph:
        return Graph(lambda: "MODEL-token", transport=httpx.MockTransport(self.handle), timeout=timeout)

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer MODEL-token"
        assert request.headers["Prefer"] == 'IdType="ImmutableId"'
        method, path = request.method, request.url.path.removeprefix("/v1.0")
        self.log.append((method, path))
        if request.content and request.headers.get("Content-Type", "").startswith("application/json"):
            self.sent.append(json.loads(request.content))
        hook = next((h for h in self.before if h[0] == method and re.fullmatch(h[1], path)), None)
        if hook is not None:
            self.before.remove(hook)
            hook[2]()
        fault = next((f for f in self.faults if f[0] == method and re.fullmatch(f[1], path)), None)
        if fault is not None:
            self.faults.remove(fault)
            if fault[2] == "drop":
                raise httpx.ConnectError("dropped before it arrived", request=request)
            if fault[2] == "throttle":
                return httpx.Response(429, headers={"Retry-After": "7"})
            if fault[2] == "fail":
                return httpx.Response(503)
            if fault[2] in ("404", "412"):
                return httpx.Response(int(fault[2]), json={"error": {"code": fault[2]}})
        response = self.route(method, path, request)
        if fault is not None:  # "lose": applied, the response never comes back
            raise httpx.ReadTimeout("response lost", request=request)
        return response

    def route(self, method: str, path: str, request: httpx.Request) -> httpx.Response:
        for pattern, handler in self.routes():
            found = re.fullmatch(pattern, path)
            if found is not None and method in handler:
                return handler[method](request, *found.groups())
        return httpx.Response(400, json={"error": {"code": "unexpected"}})

    def routes(self) -> list[tuple[str, dict[str, Callable[..., httpx.Response]]]]:
        u = re.escape(USER)
        return [
            (rf"/users/{u}/messages/([^/]+)", {"GET": self.get_message, "PATCH": self.patch_message}),
            (rf"/users/{u}/messages/([^/]+)/move", {"POST": self.move}),
            (rf"/users/{u}/messages/([^/]+)/createReply", {"POST": self.create_reply}),
            (rf"/users/{u}/messages", {"GET": self.find_messages}),
            (rf"/users/{u}/outlook/masterCategories", {"GET": self.get_masters, "POST": self.post_master}),
            (rf"/users/{u}/mailFolders/inbox", {"GET": lambda _r: httpx.Response(200, json={"id": INBOX})}),
            (rf"/users/{u}/mailFolders/([^/]+)/childFolders", {"GET": self.children, "POST": self.post_folder}),
            (rf"/users/{u}/mailFolders/([^/]+)", {"PATCH": self.rename}),
            (rf"/drives/{re.escape(DRIVE)}/root:/(.+):", {"GET": self.get_file}),
            (rf"/drives/{re.escape(DRIVE)}/root:/(.+):/content", {"PUT": self.put_file}),
            (rf"/drives/{re.escape(DRIVE)}/items/([^/]+)/listItem/fields", {"GET": self.get_fields, "PATCH": self.patch_fields}),
        ]

    @staticmethod
    def _body(request: httpx.Request) -> dict[str, Any]:
        loaded: dict[str, Any] = json.loads(request.content or b"{}")
        return loaded

    def get_message(self, request: httpx.Request, mid: str) -> httpx.Response:
        if mid not in self.messages:
            return httpx.Response(404, json={"error": {"code": "ErrorItemNotFound"}})
        m = self.messages[mid]
        select = request.url.params.get("$select", "")
        found = {"categories": m["categories"]} if select == "categories" else {"parentFolderId": m["folder"]}
        return httpx.Response(200, json={"@odata.etag": m["etag"], **found})

    def patch_message(self, request: httpx.Request, mid: str) -> httpx.Response:
        expected = request.headers.get("If-Match")
        if expected is not None and expected != self.messages[mid]["etag"]:
            return httpx.Response(412, json={"error": {"code": "ErrorIrresolvableConflict"}})
        self.messages[mid]["categories"] = list(self._body(request)["categories"])
        self.touch(self.messages[mid])
        return httpx.Response(200, json={"id": mid})

    def move(self, request: httpx.Request, mid: str) -> httpx.Response:
        self.messages[mid]["folder"] = self._body(request)["destinationId"]
        return httpx.Response(201, json={"id": mid})

    def create_reply(self, request: httpx.Request, mid: str) -> httpx.Response:
        if mid not in self.messages:
            return httpx.Response(404, json={"error": {"code": "ErrorItemNotFound"}})
        body = self._body(request)
        message = body.get("message") or {}
        if "comment" in body and "body" in message:
            return httpx.Response(400, json={"error": {"code": "ErrorInvalidRequest"}})  # Graph: one or the other
        did = f"draft-{next(self.ids)}"
        prop = message["singleValueExtendedProperties"][0]
        assert prop["id"] == KEY_PROPERTY
        quoted = f"{body.get('comment', '')}\n\n> {self.messages[mid]['body']}"  # Graph quotes the original below a comment
        text = message["body"]["content"] if "body" in message else quoted  # a body replaces the whole reply
        self.messages[did] = {"categories": [], "folder": DRAFTS, "prop": prop["value"], "body": text, "reply_to": mid}
        self.touch(self.messages[did])
        return httpx.Response(201, json={"id": did})

    def find_messages(self, request: httpx.Request) -> httpx.Response:
        found = re.search(r"ep/value eq '((?:[^']|'')*)'", request.url.params["$filter"])
        assert found is not None and KEY_PROPERTY in request.url.params["$filter"]
        value = found.group(1).replace("''", "'")
        return httpx.Response(200, json={"value": [{"id": i} for i, m in self.messages.items() if m.get("prop") == value]})

    def get_masters(self, _request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"value": [{"displayName": n, "color": c} for n, c in self.masters.items()]})

    def post_master(self, request: httpx.Request) -> httpx.Response:
        body = self._body(request)
        if body["displayName"] in self.masters:
            return httpx.Response(409, json={"error": {"code": "ErrorDuplicate"}})
        self.masters[body["displayName"]] = body["color"]
        return httpx.Response(201, json=body)

    def children(self, request: httpx.Request, parent: str) -> httpx.Response:
        parent = ALIASES.get(parent, parent)
        kids = [(i, f) for i, f in self.folders.items() if f["parent"] == parent]
        skip = int(request.url.params.get("$skip", "0"))
        value = [
            {"id": i, "displayName": f["name"], "singleValueExtendedProperties": self._props(f)}
            for i, f in kids[skip : skip + self.page]
        ]
        body: dict[str, Any] = {"value": value}
        if skip + self.page < len(kids):
            params = dict(request.url.params) | {"$skip": str(skip + self.page)}
            body["@odata.nextLink"] = str(request.url.copy_with(params=params))
        return httpx.Response(200, json=body)

    @staticmethod
    def _props(folder: dict[str, Any]) -> list[dict[str, Any]]:
        return [{"id": KEY_PROPERTY, "value": folder["prop"]}] if folder["prop"] else []

    def post_folder(self, request: httpx.Request, parent: str) -> httpx.Response:
        parent, body = ALIASES.get(parent, parent), self._body(request)
        if any(f["parent"] == parent and f["name"] == body["displayName"] for f in self.folders.values()):
            return httpx.Response(409, json={"error": {"code": "ErrorFolderExists"}})
        fid = self.put_folder(body["displayName"], parent, body["singleValueExtendedProperties"][0]["value"])
        return httpx.Response(201, json={"id": fid})

    def rename(self, request: httpx.Request, fid: str) -> httpx.Response:
        self.folders[fid]["name"] = self._body(request)["displayName"]
        return httpx.Response(200, json={"id": fid})

    def get_file(self, _request: httpx.Request, path: str) -> httpx.Response:
        if path not in self.files:
            return httpx.Response(404, json={"error": {"code": "itemNotFound"}})
        known = self.files[path]
        known.setdefault("etag", f'"{known["id"]}-0"')
        return httpx.Response(200, json={"id": known["id"], "eTag": known["etag"]})

    def put_file(self, request: httpx.Request, path: str) -> httpx.Response:
        expected = request.headers.get("If-Match")
        current = self.files.get(path, {})
        if expected is not None and expected != current.get("etag", f'"{current.get("id")}-0"'):
            return httpx.Response(412, json={"error": {"code": "preconditionFailed"}})
        known = self.files.setdefault(path, {"id": f"item-{next(self.ids)}", "title": ""})
        known["content"] = request.content.decode("utf-8")
        known["etag"] = f'"{known["id"]}-{next(self.ids)}"'
        return httpx.Response(200, json={"id": known["id"], "eTag": known["etag"]})

    def _by_id(self, item: str) -> dict[str, Any]:
        return next(f for f in self.files.values() if f["id"] == item)

    def get_fields(self, _request: httpx.Request, item: str) -> httpx.Response:
        return httpx.Response(200, json={"Title": self._by_id(item)["title"]})

    def patch_fields(self, request: httpx.Request, item: str) -> httpx.Response:
        self._by_id(item)["title"] = self._body(request)["Title"]
        return httpx.Response(200, json={"Title": self._by_id(item)["title"]})
