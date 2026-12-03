"""Redaction is V2's own job (Design 0.4 and 5.7, Engineering Standard 5, EM08-88).

OpenTelemetry carries what it is handed, so V2 decides what leaves the process, field by field:

- Only named fields pass, each with its kind; any other field is dropped, whatever its value.
- A value that does not have its kind's shape becomes `<redacted>`. A code is lowercase and short, a mailbox is a
  business code, a hash is hex, a count is a whole number. None of these shapes can hold an address, a subject or a
  body, so a value that holds one cannot pass.
- A URL keeps its scheme, its host and the names of its path; every other segment becomes `{id}` and the query goes.
- Free text, such as a span's name, keeps no address and no URL.
Nothing here reads the clock or keeps state.
"""

import re
from collections.abc import Mapping
from enum import StrEnum

REDACTED = "<redacted>"
Scalar = str | int | float | bool  # what may leave the process, as OpenTelemetry takes it


class Kind(StrEnum):
    CODE = "code"  # a fixed name: an event, a reason, a status, an alarm code
    MAILBOX = "mailbox"  # a mailbox's business code (config.v1)
    HASH = "hash"  # a SHA-256 in hex, or a prefix of one
    UUID = "uuid"  # a subscription ID, a tenant ID, a work item
    COUNT = "count"  # a whole number, zero or more
    NUMBER = "number"  # a measured number
    FLAG = "flag"
    HTTP_METHOD = "http_method"
    URL = "url"  # reduced to its template
    TIME = "rfc3339"  # a time, RFC 3339 in UTC


_PATTERNS = {
    Kind.CODE: re.compile(r"[a-z0-9][a-z0-9_.:/-]{0,127}"),
    Kind.MAILBOX: re.compile(r"[A-Z0-9][A-Z0-9-]{1,31}"),
    Kind.HASH: re.compile(r"[0-9a-f]{8,64}"),
    Kind.UUID: re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"),
    Kind.HTTP_METHOD: re.compile(r"GET|POST|PATCH|PUT|HEAD|OPTIONS"),
    Kind.TIME: re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?Z"),
}

# Every field that may leave the process. The names follow OpenTelemetry where it has one.
FIELDS: dict[str, Kind] = {
    "event": Kind.CODE,
    "reason": Kind.CODE,
    "status": Kind.CODE,
    "outcome": Kind.CODE,
    "function": Kind.CODE,
    "mode": Kind.CODE,
    "stage": Kind.CODE,
    "rule": Kind.CODE,
    "effect": Kind.CODE,
    "target": Kind.CODE,
    "folder": Kind.CODE,
    "lifecycle_event": Kind.CODE,
    "change_type": Kind.CODE,
    "wake_reason": Kind.CODE,
    "alarm.code": Kind.CODE,
    "alarm.severity": Kind.COUNT,
    "alarm.key": Kind.HASH,
    "exception.type": Kind.CODE,
    "logger": Kind.CODE,
    "mailbox": Kind.MAILBOX,
    "correlation_id": Kind.HASH,
    "key_hash": Kind.HASH,
    "digest": Kind.HASH,
    "subscription": Kind.UUID,
    "tenant": Kind.UUID,
    "work_item": Kind.UUID,
    "items": Kind.COUNT,
    "handled": Kind.COUNT,
    "skipped": Kind.COUNT,
    "calls": Kind.COUNT,
    "attempt": Kind.COUNT,
    "count": Kind.COUNT,
    "accepted": Kind.COUNT,
    "refused": Kind.COUNT,
    "http.response.status_code": Kind.COUNT,
    "http.request.method": Kind.HTTP_METHOD,
    "url.full": Kind.URL,
    "retry_after_s": Kind.NUMBER,
    "duration_ms": Kind.NUMBER,
    "age_s": Kind.NUMBER,
    "skew_s": Kind.NUMBER,
    "lifetime_s": Kind.NUMBER,
    "frozen": Kind.FLAG,
    "dry_run": Kind.FLAG,
    "at": Kind.TIME,
    "expires_at": Kind.TIME,
}

# The path names a URL may keep; any other segment is an ID and becomes {id}.
PATH_NAMES = frozenset(
    {"v1.0", "beta", "users", "me", "messages", "mailFolders", "inbox", "delta", "$value", "subscriptions", "reauthorize",
     "sites", "lists", "items", "versions", "fields", "graph", "notify", "lifecycle", "api"}
)  # fmt: skip

# A URL read without urllib, which the no-network contract keeps out of this layer.
_URL_PARTS = re.compile(r"(https?)://(?:[^/?#@\s]*@)?([A-Za-z0-9.-]+)(?::[0-9]{1,5})?([^?#\s]*)")
_ADDRESS = re.compile(r"[^\s@<>()\[\],;:\"'/]+@[^\s@<>()\[\],;:\"'/]+")
_URL = re.compile(r"https?://\S+")


def value(kind: Kind, raw: object) -> Scalar:
    """The value if it has its kind's shape, else `<redacted>`."""
    if kind is Kind.FLAG:
        return raw if isinstance(raw, bool) else REDACTED
    if kind is Kind.COUNT:
        return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0 else REDACTED
    if kind is Kind.NUMBER:
        return raw if isinstance(raw, (int, float)) and not isinstance(raw, bool) else REDACTED
    if not isinstance(raw, str):
        return REDACTED
    if kind is Kind.URL:
        return url_template(raw)
    return raw if _PATTERNS[kind].fullmatch(raw) else REDACTED


def attributes(raw: Mapping[str, object] | None) -> dict[str, Scalar]:
    """Only the named fields, each checked against its kind."""
    out: dict[str, Scalar] = {}
    for key, item in (raw or {}).items():
        kind = FIELDS.get(key)
        if kind is not None:
            out[key] = value(kind, item)
    return out


def url_template(url: str) -> str:
    """Scheme, host and the path's names; every other segment `{id}`; no query, no fragment, no user info."""
    parts = _URL_PARTS.match(url)
    if parts is None:
        return REDACTED
    scheme, host, path = parts.groups()
    segments = [s if s in PATH_NAMES else "{id}" for s in path.split("/") if s]
    return f"{scheme}://{host.lower()}/" + "/".join(segments)


def text(raw: str) -> str:
    """Free text without an address or a URL (a span's name, a logger's message)."""
    return _ADDRESS.sub("<address>", _URL.sub(lambda m: url_template(m.group(0)), raw))


def code(raw: object, fallback: str) -> str:
    """A code, or the fallback when the value is not one (a log message given as text)."""
    return raw if isinstance(raw, str) and _PATTERNS[Kind.CODE].fullmatch(raw) else fallback
