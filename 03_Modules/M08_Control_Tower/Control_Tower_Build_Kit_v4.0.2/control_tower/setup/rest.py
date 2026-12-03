"""The SharePoint REST client, in two modes (rule S2).

plan   reads the site and records every write it would make, without making it.
apply  makes only writes whose key is in the approved plan. A write that is not in the plan
       means the site changed after the plan was read: the run stops before that write.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from dataclasses import dataclass
from typing import Any

from control_tower.errors import Stop
from control_tower.setup.auth import USER_AGENT, SignIn
from control_tower.setup.log import Out

BACKOFF = float(os.environ.get("CT_SETUP_BACKOFF", "1"))   # seconds; doubles on each retry
SAFE = "/()'=$,&?:@!*;+%-._~"

Key = tuple[str, ...]


@dataclass(frozen=True)
class Action:
    key: Key
    text: str


def q(title: str) -> str:
    return title.replace("'", "''")


def _short(path: str) -> str:
    return path.split("?")[0][-90:]


def _error_text(raw: bytes) -> str:
    try:
        js = json.loads(raw)
    except ValueError:
        return raw[:200].decode("utf-8", "replace")
    err = js.get("odata.error") or js.get("error") or {}
    msg = err.get("message", "")
    if isinstance(msg, dict):
        msg = msg.get("value", "")
    return str(msg or js)[:300]


class SharePoint:
    def __init__(self, site: str, auth: SignIn, out: Out, mode: str) -> None:
        self.site, self.auth, self.out, self.mode = site, auth, out, mode
        self.actions: list[Action] = []
        self.approved: Counter[Key] | None = None

    # ------------------------------------------------------------------ reading
    def call(self, method: str, path: str, body: Any = None, merge: bool = False, ok_404: bool = False) -> Any:
        url = path if path.startswith("http") else self.site + "/_api/" + urllib.parse.quote(path, safe=SAFE)
        data = json.dumps(body).encode("utf-8") if body is not None else (b"" if method == "POST" else None)
        refreshed = False
        for attempt in range(7):
            request_id = str(uuid.uuid4())
            headers = {"Authorization": "Bearer " + self.auth.token(), "Accept": "application/json;odata=nometadata",
                       "User-Agent": USER_AGENT, "client-request-id": request_id}
            if method == "POST":
                headers["Content-Type"] = "application/json;odata=verbose"
            if merge:
                headers.update({"X-HTTP-Method": "MERGE", "IF-MATCH": "*"})
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    raw = r.read()
                    return json.loads(raw) if raw.strip() else {}
            except urllib.error.HTTPError as e:
                raw = e.read()
                if e.code == 404 and ok_404:
                    return None
                if e.code in (429, 503) and attempt < 6:          # throttled: SharePoint did not do it
                    wait = e.headers.get("Retry-After")
                    time.sleep(min(int(wait), 120) if wait and wait.isdigit() else BACKOFF * 2 ** attempt)
                    continue
                if e.code in (500, 502, 504) and method == "GET" and attempt < 4:
                    time.sleep(BACKOFF * 2 ** attempt)
                    continue
                if e.code == 401 and not refreshed and self.auth.refresh():
                    refreshed = True
                    continue
                msg = _error_text(raw)
                if e.code in (401, 403):
                    msg += (" Your account must be an owner of the team, and the app registration needs the"
                            " SharePoint permission AllSites.FullControl with admin consent (BK09, step 1).")
                raise Stop(f"SharePoint refused {method} {_short(path)} with HTTP {e.code}. {msg} "
                           f"(request id {request_id})", e.code) from e
            except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
                if method == "GET" and attempt < 4:
                    time.sleep(BACKOFF * 2 ** attempt)
                    continue
                raise Stop(f"No answer from SharePoint for {method} {_short(path)}: {e}") from e
        raise Stop(f"SharePoint kept refusing {method} {_short(path)}. Wait a few minutes and run again.")

    def get(self, path: str, ok_404: bool = False) -> Any:
        return self.call("GET", path, ok_404=ok_404)

    def get_all(self, path: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        url: str | None = path
        while url:
            js = self.get(url) or {}
            rows.extend(js.get("value", []))
            url = js.get("odata.nextLink")
        return rows

    # ------------------------------------------------------------------ writing
    def _take(self, key: Key, what: str) -> None:
        if self.approved is not None:
            if self.approved[key] <= 0:
                raise Stop(f"The site changed after the plan was read: '{what}' is not in the plan. "
                           "Nothing after this point was changed. Run again to make a new plan.")
            self.approved[key] -= 1
        self.actions.append(Action(key, what))
        self.out.detail(what)

    def begin(self, key: Key, what: str) -> bool:
        """Starts one action made of several calls. False in plan mode: record it, do nothing."""
        if self.mode == "plan":
            self.actions.append(Action(key, what))
            return False
        self._take(key, what)
        return True

    def write(self, key: Key, path: str, body: Any = None, merge: bool = False, what: str = "") -> dict[str, Any]:
        """One action of one call. In plan mode it is only recorded."""
        if not self.begin(key, what):
            return {}
        return self.call("POST", path, body, merge=merge) or {}

    def inner(self, path: str, body: Any = None, merge: bool = False) -> dict[str, Any]:
        """A further call inside an action already in the plan (TaskCode after the task, a user before a holder)."""
        if self.mode == "plan":
            return {}
        return self.call("POST", path, body, merge=merge) or {}

    def approve(self, actions: list[Action]) -> None:
        self.approved = Counter(a.key for a in actions)
        self.actions = []
