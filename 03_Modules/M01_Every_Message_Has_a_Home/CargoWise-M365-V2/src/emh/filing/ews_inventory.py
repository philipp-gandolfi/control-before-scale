"""The EWS inventory (Design 4.4; F7, EM08-07): every app and script that still uses EWS, its owner, a path to Graph.

- In Exchange Online, EWS is off by default since October 1, 2026, under a phased plan administrators can control.
  Temporary enablement is possible until the final shutdown starts on April 1, 2027 (F7). Exchange Server is not
  affected by this timeline.
- **Apps:** from an export of the tenant's app registrations with their permissions resolved to names: the
  application permission `full_access_as_app` and the delegated `EWS.AccessAsUser.All` of Office 365 Exchange Online,
  by name or by ID. The export is a script of increment C5; this module only reads its records.
- **Scripts:** a bounded scan of script folders through the read-only file port. It reports which patterns matched
  and on which lines, never a line itself, and never a file it could not read in full. It reads line by line, so a URL
  split over two lines is not seen.
- **Not here:** a mailbox's own `EwsEnabled` and `EwsAllowList` settings; they come with the Exchange export of C5
  (EM16 G-F60).
"""

import datetime as dt
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from emh.ports.files import FileSystem

EXCHANGE_ONLINE = "00000002-0000-0ff1-ce00-000000000000"  # the Office 365 Exchange Online resource
EWS_PERMISSIONS = frozenset(
    {
        "full_access_as_app",
        "EWS.AccessAsUser.All",
        "dc890d15-9560-4a4c-9b7f-a736ec74ec40",  # full_access_as_app, where the export kept the ID (EM16 G-F60)
        "3b5f3d61-589b-4a3c-a359-5dd4b5ee5bd5",  # EWS.AccessAsUser.All
    }
)
DISABLED_BY_DEFAULT = dt.date(2026, 10, 1)
FINAL_SHUTDOWN = dt.date(2027, 4, 1)
APP_MIGRATION = "Graph permissions for the mail it needs, scoped to its mailboxes with RBAC for Applications"
SCRIPT_SUFFIXES = (
    ".ps1",
    ".psm1",
    ".psd1",
    ".py",
    ".cs",
    ".vb",
    ".vbs",
    ".js",
    ".ts",
    ".java",
    ".config",
    ".json",
    ".xml",
    ".bat",
    ".cmd",
)


@dataclass(frozen=True, slots=True)
class Pattern:
    code: str
    regex: re.Pattern[str]
    migration: str


PATTERNS = (
    Pattern("ews_managed_api", re.compile(r"Microsoft\.Exchange\.WebServices", re.IGNORECASE), "Microsoft Graph SDK for .NET"),
    Pattern("ews_endpoint", re.compile(r"/ews/exchange\.asmx", re.IGNORECASE), "Microsoft Graph REST API v1.0"),
    Pattern(
        "ews_soap_namespace",
        re.compile(r"schemas\.microsoft\.com/exchange/services/2006", re.IGNORECASE),
        "Microsoft Graph REST API v1.0",
    ),
    Pattern("ews_service_class", re.compile(r"\bExchangeService(?:Binding)?\b"), "Microsoft Graph SDK"),
    Pattern("ews_autodiscover", re.compile(r"autodiscover/autodiscover\.svc", re.IGNORECASE), "Microsoft Graph REST API v1.0"),
    Pattern("independentsoft", re.compile(r"\bindependentsoft\b", re.IGNORECASE), "Microsoft Graph SDK for Java"),
    Pattern("exchangelib", re.compile(r"\bexchangelib\b"), "Microsoft Graph SDK for Python"),
    Pattern("ews_javascript_api", re.compile(r"\bews-javascript-api\b"), "Microsoft Graph JavaScript client"),
)
_MIGRATION = {p.code: p.migration for p in PATTERNS}


@dataclass(frozen=True, slots=True)
class Finding:
    kind: Literal["app", "script"]
    ref: str  # the app ID, or `root:path` of a script
    name: str | None  # an app's display name; None for a script
    owner: str | None
    evidence: tuple[str, ...]  # permission names, or pattern codes
    lines: tuple[int, ...] = ()  # where a script matched
    migration: str = ""
    status: Literal["uses_ews", "too_large", "unreadable"] = "uses_ews"
    deadline: dt.date = FINAL_SHUTDOWN


def apps(export: Iterable[Mapping[str, Any]]) -> list[Finding]:
    """App registrations with an EWS permission. A record: app_id, name, owner, permissions of resource and value."""
    out: list[Finding] = []
    for app in export:
        found = sorted(
            {
                str(p["value"])
                for p in app.get("permissions", [])
                if p.get("resource") == EXCHANGE_ONLINE and (p["value"] in EWS_PERMISSIONS or str(p["value"]).startswith("EWS."))
            }
        )
        if found:
            out.append(
                Finding("app", str(app["app_id"]), app.get("name"), app.get("owner"), tuple(found), migration=APP_MIGRATION)
            )
    return sorted(out, key=lambda f: f.ref)


def _read(files: FileSystem, root: str, relative: str, limit: int) -> bytes | None:
    data = bytearray()
    for block in files.chunks(root, relative, 1 << 16):
        data += block
        if len(data) > limit:
            return None
    return bytes(data)


def scripts(
    files: FileSystem, roots: Mapping[str, str], *, max_bytes: int = 1 << 20, suffixes: tuple[str, ...] = SCRIPT_SUFFIXES
) -> list[Finding]:
    """Scripts below the roots that use EWS; a file over `max_bytes` or unreadable is listed, unscanned."""
    out: list[Finding] = []
    for root_id in sorted(roots):
        for meta in files.walk(roots[root_id], suffixes):
            ref = f"{root_id}:{meta.relative}"
            try:
                data = None if meta.size > max_bytes else _read(files, roots[root_id], meta.relative, max_bytes)
            except OSError:
                out.append(Finding("script", ref, None, meta.owner, (), status="unreadable"))
                continue
            if data is None:
                out.append(Finding("script", ref, None, meta.owner, (), status="too_large"))
                continue
            hits: dict[str, set[int]] = {}
            for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), start=1):
                for p in PATTERNS:
                    if p.regex.search(line):
                        hits.setdefault(p.code, set()).add(number)
            if hits:
                lines = tuple(sorted(set().union(*hits.values())))
                migration = "; ".join(sorted({_MIGRATION[c] for c in hits}))
                out.append(Finding("script", ref, None, meta.owner, tuple(sorted(hits)), lines, migration))
    return out
