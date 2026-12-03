"""Structured JSON logs with a correlation ID per unit of work (Design 5.9, Engineering Standard 6).

- A log call names an event, a code such as `delta.page`, and passes its fields as `extra={"emh": {...}}`. Text in
  the message or in its arguments never reaches the output: a message that is not a code is logged as `log.text`.
- The fields go through `redact.attributes`, so only named fields of the right shape pass.
- An exception keeps its type and the places it passed (module, function, line), never its message: the message of
  a Graph error, a parser or a driver can quote what it was given (Design 5.7).
- The correlation ID is set once per wake-up, page or sweep, from an ID that is already there (a message ID, a key
  hash), so the module needs neither the clock nor a random source.
"""

import contextvars
import datetime as dt
import json
import logging
import traceback
from collections.abc import Iterator, Mapping
from contextlib import contextmanager

from emh.obs import redact

_CORRELATION: contextvars.ContextVar[str | None] = contextvars.ContextVar("emh_correlation_id", default=None)


@contextmanager
def correlation(cid: str) -> Iterator[None]:
    """Bind a correlation ID (a hash) for the work inside the block."""
    token = _CORRELATION.set(cid)
    try:
        yield
    finally:
        _CORRELATION.reset(token)


def correlation_id() -> str | None:
    return _CORRELATION.get()


def fields(record: logging.LogRecord) -> dict[str, object]:
    """The fields a record carries in `extra={"emh": {...}}`, before redaction; nothing else of the record."""
    raw = getattr(record, "emh", None)
    return {str(k): v for k, v in raw.items()} if isinstance(raw, Mapping) else {}


def frames(exc: BaseException) -> list[str]:
    """Where an exception passed: module, function and line, without the code or the values."""
    return [f"{f.filename.rsplit('/', 1)[-1]}:{f.name}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__)]


class JsonFormatter(logging.Formatter):
    """One JSON object per line; only redacted fields."""

    def format(self, record: logging.LogRecord) -> str:
        out: dict[str, object] = {
            "at": dt.datetime.fromtimestamp(record.created, dt.UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": redact.code(record.name, "emh"),
            "event": redact.code(record.msg, "log.text"),
        }
        out.update(redact.attributes(fields(record)))
        cid = correlation_id()
        if cid is not None:
            out["correlation_id"] = redact.value(redact.Kind.HASH, cid)
        if record.exc_info is not None and record.exc_info[1] is not None:
            exc = record.exc_info[1]
            out["exception.type"] = redact.code(f"{type(exc).__module__}.{type(exc).__qualname__}".lower(), "exception")
            out["exception.frames"] = frames(exc)
        return json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
