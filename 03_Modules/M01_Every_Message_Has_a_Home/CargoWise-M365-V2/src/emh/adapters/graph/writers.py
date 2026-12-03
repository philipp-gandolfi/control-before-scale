"""The effect writers (C7; Design 3.4 and 5.10): one `EffectTarget` per mailbox and SharePoint effect, on Graph v1.0.

Only the wiring in `emh.app` imports this module (import-linter contract `writers-only-from-the-app`, O19). Each
writer behaves as its lost-response fake in `emh.adapters.fakes.targets` does, which the dispatcher's two-process
tests run against; a writer is switched on for an effect only after that effect's tenant test has passed
(`docs/tenant-tests.md`, app setting EMH_WRITERS). Until then the dispatcher has no target for it and its rows stay
`shadow`.

- **Mailbox effects:** a category on a message (set and remove, the message's own list read first and written whole;
  a category that is set already, or gone already, is no call), a master category (created once, found by name), a
  folder (created under its parent with V2's key label in a single-value extended property, found by that property and
  never by its name; renamed by its property), a move and its reversal (read the message's folder first, move only
  from where the proposal saw it, refuse when a person put it elsewhere), a reply draft (`createReply`, with the key
  label in the same extended property, found by it in the drafts folder).
- **SharePoint effect:** the scorecard's page at its week's path (written again safely; found by its digest in the
  file's description), and the forward-only "latest" pointer. List rows, the scorecard's mail draft, Teams posts,
  escalations, reminders and eDocs have no writer: no rule proposes a List row, and the rest stay `shadow` (F17, ENT2).
- **Errors by kind,** never by text: a timeout, an abort or a 5xx is uncertain; 429 is throttled with `Retry-After`; a
  move whose message is no longer at its start is superseded; any other 4xx is a refusal. A read that fails is
  `unreadable`, never absent, so it never allows a second call.
- Every request carries `Prefer: IdType="ImmutableId"`. A next link is followed only on Graph's own host. No body of
  an error is read but its code; nothing of a message is read but its categories and its folder.
- The writers make no retry of their own: the dispatcher decides (Design 3.4, rules 6 and 7).
"""

import re
from collections.abc import Callable, Iterator, Mapping
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from emh.domain.enums import Effect
from emh.ports.effects import (
    CallError,
    CallRejectedError,
    CallSupersededError,
    CallThrottledError,
    CallUncertainError,
    ReadKind,
    ReadResult,
)

GRAPH = "https://graph.microsoft.com/v1.0"
GRAPH_HOST = "graph.microsoft.com"
IMMUTABLE = 'IdType="ImmutableId"'
KEY_PROPERTY = "String {6b9f3c2e-1d4a-4e8b-a7c5-2f0e9d8c7b61} Name emhKey"  # V2's key label on folders and drafts
TRANSIENT = frozenset({500, 502, 503, 504})
Locate = Callable[[str, str], str | None]  # (mailbox code, work item ID) -> the copy's immutable ID, None if unknown
Compose = Callable[[Mapping[str, Any], Mapping[str, Any]], str]  # (action, payload) -> the draft's text, from its text ID


def _workitem(action: Mapping[str, Any]) -> str:
    return str(action["key"]["business_id"]).split("|")[0].removeprefix("workitem:")


def _code(action: Mapping[str, Any]) -> str:
    return str(action["key"]["business_id"]).rsplit("cat:", 1)[1]


def _native(*parts: object) -> str:
    """The native ID the dispatcher records: the parts the fake target names, joined as the fake joins them."""
    return "/".join(str(p) for p in parts)


def _odata(value: str) -> str:
    return value.replace("'", "''")


class Graph:
    """One HTTP session with Graph: the token from a callable, typed errors, next links on Graph's host only."""

    def __init__(self, token: Callable[[], str], *, transport: httpx.BaseTransport | None = None, timeout: float = 10.0) -> None:
        self._token = token
        self.timeout = timeout
        self._client = httpx.Client(transport=transport, timeout=timeout, follow_redirects=False)

    def close(self) -> None:
        self._client.close()

    def send(
        self,
        method: str,
        url: str,
        *,
        json: Any = None,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
        content: bytes | None = None,
    ) -> httpx.Response:
        if not url.startswith("https://"):
            url = f"{GRAPH}{url}"
        if urlsplit(url).hostname != GRAPH_HOST:
            raise CallRejectedError("a request only goes to Graph")
        sent = {"Authorization": f"Bearer {self._token()}", "Prefer": IMMUTABLE, **(headers or {})}
        try:
            response = self._client.request(method, url, json=json, params=params, headers=sent, content=content)
        except httpx.TimeoutException as exc:
            raise CallUncertainError("timeout") from exc
        except httpx.TransportError as exc:
            raise CallUncertainError("aborted") from exc
        status = response.status_code
        if status < 300:
            return response
        if status == 429:
            try:
                after = max(0.0, float(response.headers.get("Retry-After", "")))
            except ValueError:
                after = 60.0
            raise CallThrottledError(after)
        if status in TRANSIENT:
            raise CallUncertainError(str(status))
        raise CallRejectedError(str(status))

    def get(self, url: str, params: Mapping[str, str] | None = None) -> dict[str, Any]:
        body = self.send("GET", url, params=params).json()
        if not isinstance(body, dict):
            raise CallRejectedError("not an object")
        return body

    def values(self, url: str, params: Mapping[str, str] | None = None) -> Iterator[dict[str, Any]]:
        """Every item of a collection, following `@odata.nextLink` on Graph's host only."""
        page: dict[str, Any] = self.get(url, params)
        while True:
            yield from (v for v in page.get("value") or [] if isinstance(v, dict))
            link = page.get("@odata.nextLink")
            if not isinstance(link, str):
                return
            if urlsplit(link).hostname != GRAPH_HOST:
                raise CallRejectedError("a next link off Graph's host")
            page = self.get(link)


class _Writer:
    safe_to_repeat = False
    visibility_seconds = 5.0  # O18: measured per target in the tenant test; until then a conservative default
    absence_is_decisive = True
    call_timeout_seconds = 10.0

    def __init__(self, graph: Graph, registry: Mapping[str, str]) -> None:
        self.g = graph
        self.registry = dict(registry)  # mailbox code -> directory object ID
        self.call_timeout_seconds = graph.timeout

    def _user(self, action: Mapping[str, Any]) -> tuple[str, str]:
        code = str(action["key"]["target_instance"])
        if code not in self.registry:
            raise CallRejectedError("the mailbox is not registered")
        return code, f"/users/{quote(self.registry[code], safe='')}"

    def _read(self, probe: Callable[[], ReadResult]) -> ReadResult:
        try:
            return probe()
        except (CallError, ValueError, KeyError, TypeError, httpx.HTTPError):
            return ReadResult(ReadKind.UNREADABLE)


def _count(found: list[dict[str, Any]], native: str) -> ReadResult:
    if not found:
        return ReadResult(ReadKind.ABSENT)
    return ReadResult(ReadKind.PRESENT, native) if len(found) == 1 else ReadResult(ReadKind.SEVERAL)


class CategoryWriter(_Writer):
    """A category on the work item's copy in the mailbox: the list is read and written whole, on the version read
    (`If-Match`), so a category a person adds in between is never lost (EM25 G-F113); safe to set twice."""

    safe_to_repeat = True

    def __init__(self, graph: Graph, registry: Mapping[str, str], locate: Locate, names: Mapping[str, str]) -> None:
        super().__init__(graph, registry)
        self.locate, self.names = locate, dict(names)  # category code -> display name, from the template in force

    def _message(self, action: Mapping[str, Any]) -> tuple[str, str, str]:
        code, user = self._user(action)
        found = self.locate(code, _workitem(action))
        if found is None:
            raise CallRejectedError("no locator for the copy")
        return code, f"{user}/messages/{quote(found, safe='')}", self.names.get(_code(action), _code(action))

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> str:
        del payload
        code, url, name = self._message(action)
        seen = self.g.get(url, {"$select": "categories"})
        names = [str(c) for c in seen.get("categories") or []]
        wanted = [*names, name] if name not in names else names
        if action["key"]["effect"] == Effect.CATEGORY_REMOVE.value:
            wanted = [n for n in names if n != name]
        if wanted != names:
            etag = seen.get("@odata.etag")
            try:
                self.g.send("PATCH", url, json={"categories": wanted}, headers={"If-Match": str(etag)} if etag else None)
            except CallRejectedError as exc:
                if str(exc) == "412":  # changed since the read: nothing applied; the dispatcher reads and calls again
                    raise CallUncertainError("412") from exc
                raise
        return _native(code, _workitem(action), _code(action))

    def read(self, action: Mapping[str, Any], _payload: Mapping[str, Any], /) -> ReadResult:
        def probe() -> ReadResult:
            code, url, name = self._message(action)
            has = name in (self.g.get(url, {"$select": "categories"}).get("categories") or [])
            wanted = action["key"]["effect"] == Effect.CATEGORY_SET.value
            if has != wanted:
                return ReadResult(ReadKind.ABSENT)
            return ReadResult(ReadKind.PRESENT, _native(code, _workitem(action), _code(action)))

        return self._read(probe)


class MasterCategoryWriter(_Writer):
    """A master category: created once, names unique (409 when it exists, F38), found by name."""

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> str:
        code, user = self._user(action)
        self.g.send("POST", f"{user}/outlook/masterCategories", json={"displayName": payload["name"], "color": payload["color"]})
        return _native(code, "master", payload["name"])

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> ReadResult:
        def probe() -> ReadResult:
            code, user = self._user(action)
            found = [c for c in self.g.values(f"{user}/outlook/masterCategories") if c.get("displayName") == payload["name"]]
            return _count(found, _native(code, "master", payload["name"]))

        return self._read(probe)


class FolderWriter(_Writer):
    """A template folder, created with its key label in V2's extended property and found by it, never by its name.
    The walk below the inbox ends at the call's timeout, before anything is written (EM25 G-F114): a tree too large to
    walk within the lease is an uncertain call, never a move that lands after its row was closed. A folder found once
    keeps its ID for the life of the process; a folder ID does not change."""

    def __init__(self, graph: Graph, registry: Mapping[str, str], clock: Callable[[], float]) -> None:
        super().__init__(graph, registry)
        self.clock = clock  # monotonic seconds from the app (O13: the package reads no clock), for one call's deadline
        self._known: dict[tuple[str, str], str] = {}

    def _deadline(self) -> float:
        return self.clock() + self.call_timeout_seconds

    def _by_label(self, user: str, label: str, deadline: float) -> list[dict[str, Any]]:
        """Every folder below the inbox that carries the label, with its property: template folders live there only."""
        expand = {"$select": "id,displayName", "$expand": f"singleValueExtendedProperties($filter=id eq '{KEY_PROPERTY}')"}
        found, todo = [], [f"{user}/mailFolders/inbox/childFolders"]
        while todo:
            if self.clock() >= deadline:
                raise CallUncertainError("timeout: the folder tree is larger than one call")
            for folder in self.g.values(todo.pop(), expand):
                props = folder.get("singleValueExtendedProperties") or []
                if any(p.get("value") == label for p in props):
                    found.append(folder)
                todo.append(f"{user}/mailFolders/{quote(str(folder['id']), safe='')}/childFolders")
        return found

    def folder_id(self, user: str, label: str, deadline: float) -> str:
        """The one folder with the label, from this process's memory or a walk; a refusal when there is none or more."""
        if (user, label) not in self._known:
            found = self._by_label(user, label, deadline)
            if len(found) != 1:
                raise CallRejectedError("404: no single folder with this property")
            self._known[(user, label)] = str(found[0]["id"])
        return self._known[(user, label)]

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> str:
        code, user = self._user(action)
        deadline = self._deadline()
        if action["key"]["effect"] == Effect.FOLDER_ENSURE.value:
            parent = "inbox" if payload["parent"] == "inbox" else self.folder_id(user, str(payload["parent"]), deadline)
            body = {
                "displayName": payload["name"],
                "singleValueExtendedProperties": [{"id": KEY_PROPERTY, "value": action["key_label"]}],
            }
            made = self.g.send("POST", f"{user}/mailFolders/{quote(parent, safe='')}/childFolders", json=body).json()
            self._known[(user, str(action["key_label"]))] = str(made["id"])
            return _native(code, "folder", made["id"])
        found = self._by_label(user, str(payload["folder_label"]), deadline)
        if len(found) != 1:
            raise CallRejectedError("404: no single folder with this property")
        self.g.send("PATCH", f"{user}/mailFolders/{quote(str(found[0]['id']), safe='')}", json={"displayName": payload["name"]})
        return _native(code, "folder", found[0]["id"])

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> ReadResult:
        def probe() -> ReadResult:
            code, user = self._user(action)
            if action["key"]["effect"] == Effect.FOLDER_ENSURE.value:
                found = self._by_label(user, str(action["key_label"]), self._deadline())
                return _count(found, _native(code, "folder", found[0]["id"]) if len(found) == 1 else "")
            found = self._by_label(user, str(payload["folder_label"]), self._deadline())
            if len(found) > 1:
                return ReadResult(ReadKind.SEVERAL)
            if len(found) == 1 and found[0].get("displayName") == payload["name"]:
                return ReadResult(ReadKind.PRESENT, _native(code, "folder", found[0]["id"]))
            return ReadResult(ReadKind.ABSENT)

        return self._read(probe)


class MoveWriter(_Writer):
    """A move and its reversal: from where the proposal saw the message only; elsewhere a person acted (EM07 G-M07).
    An absence is not decisive (EM16 G-F45): a message back at its start may be one a person put back. The folder
    lookup ends at the call's timeout, before the move (EM25 G-F114)."""

    absence_is_decisive = False

    def __init__(self, graph: Graph, registry: Mapping[str, str], folders: FolderWriter) -> None:
        super().__init__(graph, registry)
        self.folders = folders

    @staticmethod
    def _ends(action: Mapping[str, Any], payload: Mapping[str, Any]) -> tuple[str, str]:
        if action["key"]["effect"] == Effect.FOLDER_MOVE_REVERSE.value:
            return str(payload["folder_label"]), str(payload["back_to"])
        return str(payload["source"]), str(payload["folder_label"])

    def _id(self, user: str, label: str, deadline: float) -> str:
        if label == "inbox":
            return str(self.g.get(f"{user}/mailFolders/inbox", {"$select": "id"})["id"])
        return self.folders.folder_id(user, label, deadline)

    def _where(self, user: str, message: str) -> str:
        return str(self.g.get(f"{user}/messages/{quote(message, safe='')}", {"$select": "parentFolderId"})["parentFolderId"])

    def _both(self, user: str, action: Mapping[str, Any], payload: Mapping[str, Any]) -> tuple[str, str]:
        deadline = self.folders._deadline()  # one deadline for both ends
        start, end = (self._id(user, x, deadline) for x in self._ends(action, payload))
        return start, end

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> str:
        code, user = self._user(action)
        message = str(payload["message"])
        start, end = self._both(user, action, payload)
        here = self._where(user, message)
        if here == start:
            self.g.send("POST", f"{user}/messages/{quote(message, safe='')}/move", json={"destinationId": end})
        elif here != end:
            raise CallSupersededError("409: the message is no longer where this effect expects it")
        return _native(code, f"{message}@{self._ends(action, payload)[1]}")

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> ReadResult:
        def probe() -> ReadResult:
            code, user = self._user(action)
            message = str(payload["message"])
            start, end = self._both(user, action, payload)
            here = self._where(user, message)
            if here == end:
                return ReadResult(ReadKind.PRESENT, _native(code, f"{message}@{self._ends(action, payload)[1]}"))
            return ReadResult(ReadKind.ABSENT) if here == start else ReadResult(ReadKind.UNREADABLE)

        return self._read(probe)


class DraftWriter(_Writer):
    """A reply draft to the work item's copy whose body is the composed status text and nothing else: no quote of the
    inbound mail, so the draft holds what the preview showed (EM25 G-F111). Its token sits in V2's extended property
    (F19), written in the same call, and it is found anywhere in the mailbox by that property, so a draft a person sent
    or moved is still found. The text is composed again from the template's text ID and the job (O18): the store keeps
    no text."""

    def __init__(self, graph: Graph, registry: Mapping[str, str], locate: Locate, compose: Compose) -> None:
        super().__init__(graph, registry)
        self.locate, self.compose = locate, compose

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> str:
        code, user = self._user(action)
        found = self.locate(code, _workitem(action))
        if found is None:
            raise CallRejectedError("no locator for the copy")
        message = {
            "body": {"contentType": "Text", "content": self.compose(action, payload)},  # replaces the quote Graph adds
            "singleValueExtendedProperties": [{"id": KEY_PROPERTY, "value": action["key_label"]}],
        }
        made = self.g.send("POST", f"{user}/messages/{quote(found, safe='')}/createReply", json={"message": message}).json()
        return _native(code, "draft", made["id"])

    def read(self, action: Mapping[str, Any], _payload: Mapping[str, Any], /) -> ReadResult:
        def probe() -> ReadResult:
            code, user = self._user(action)
            label = _odata(str(action["key_label"]))
            match = f"singleValueExtendedProperties/Any(ep: ep/id eq '{KEY_PROPERTY}' and ep/value eq '{label}')"
            query = {"$filter": match, "$select": "id"}
            found = list(self.g.values(f"{user}/messages", query))  # the whole mailbox: a sent draft is still ours
            return _count(found, _native(code, "draft", found[0]["id"]) if len(found) == 1 else "")

        return self._read(probe)


MARK = re.compile(r"^emh-digest:([0-9a-f]{64}) week:(\S+)$")
POINTER_TRIES = 4


class ScorecardFileWriter(_Writer):
    """The scorecard's page at its week's path in the site's library, marked in the file's Title, the library's own
    column, as `emh-digest:<sha256> week:<week>`; safe to write again. The "latest" pointer moves forward only (Design
    6.4) and is part of the effect (EM25 G-F112): it is written on the version read (`If-Match`), so two weeks caught up
    at once never leave an older week in front, and the page is present only when the pointer shows its week or a newer
    one, so a call stopped between the page and the pointer is read as absent and written again. A file's content is
    never read: Graph sends it from another host."""

    safe_to_repeat = True

    def __init__(self, graph: Graph, drive: str) -> None:
        super().__init__(graph, {})
        self.drive = f"/drives/{quote(drive, safe='')}"

    def _item(self, path: str) -> str:
        return f"{self.drive}/root:/{quote(path.strip('/'), safe='/')}:"

    def _fields(self, item_id: object) -> str:
        return f"{self.drive}/items/{quote(str(item_id), safe='')}/listItem/fields"

    def _lookup(self, path: str) -> dict[str, Any] | None:
        """The file at the path with its id and eTag, None when there is none."""
        try:
            return self.g.get(self._item(path), {"$select": "id,eTag"})
        except CallRejectedError as exc:
            if str(exc) == "404":
                return None
            raise

    def _mark(self, item: Mapping[str, Any] | None) -> tuple[str, str] | None:
        """(digest, week) of a file; None when there is none, ("", "") when it carries no mark."""
        if item is None:
            return None
        found = MARK.match(str(self.g.get(self._fields(item["id"]), {"$select": "Title"}).get("Title") or ""))
        return (found.group(1), found.group(2)) if found else ("", "")

    def _put(self, path: str, html: str, digest: str, week: str, etag: str | None = None) -> None:
        headers = {"Content-Type": "text/html", **({"If-Match": etag} if etag else {})}
        put = self.g.send("PUT", f"{self._item(path)}/content", content=html.encode("utf-8"), headers=headers)
        try:
            self.g.send("PATCH", self._fields(put.json()["id"]), json={"Title": f"emh-digest:{digest} week:{week}"})
        except CallRejectedError as exc:
            if str(exc) == "404":  # the list item is not there yet: the file is, so the dispatcher reads and writes again
                raise CallUncertainError("404 on the mark") from exc
            raise

    def _advance(self, pointer: str, html: str, digest: str, week: str) -> None:
        """Move the pointer to this week unless it shows this week or a newer one; on a version changed in between,
        read again (412), a few times, then leave the call uncertain."""
        for _ in range(POINTER_TRIES):
            item = self._lookup(pointer)
            mark = self._mark(item)
            if mark is not None and mark[1] >= week:
                return
            try:
                self._put(pointer, html, digest, week, None if item is None else str(item.get("eTag") or "") or None)
            except CallRejectedError as exc:
                if str(exc) == "412":
                    continue
                raise
            return
        raise CallUncertainError("the pointer kept changing")

    def call(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> str:
        del action
        path, digest, week = str(payload["path"]), str(payload["digest"]), str(payload["week"])
        self._put(path, str(payload["html"]), digest, week)
        pointer = payload.get("latest")
        if pointer is not None:
            self._advance(str(pointer), str(payload["html"]), digest, week)
        return f"{path}#{digest}"

    def read(self, action: Mapping[str, Any], payload: Mapping[str, Any], /) -> ReadResult:
        del action

        def probe() -> ReadResult:
            path, digest, week = str(payload["path"]), str(payload["digest"]), str(payload["week"])
            mark = self._mark(self._lookup(path))
            if mark is None or mark[0] != digest:
                return ReadResult(ReadKind.ABSENT)
            pointer = payload.get("latest")
            if pointer is not None:
                shown = self._mark(self._lookup(str(pointer)))
                if shown is None or shown[1] < week:
                    return ReadResult(ReadKind.ABSENT)
            return ReadResult(ReadKind.PRESENT, f"{path}#{digest}")

        return self._read(probe)
