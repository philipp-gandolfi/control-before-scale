"""OpenTelemetry with redaction before the exporter (Design 0.4 and 5.7, Engineering Standard 2: "a redaction
processor sits before the exporter").

A span or a log record cannot be changed once it has ended, so the redaction wraps the exporter: each batch is copied
field by field through `redact`, and only the copy is handed on. The wrappers work for any exporter; the wiring puts
the Azure Monitor exporter inside them, the tests an in-memory one.

- Span names and event names keep no address and no URL; attributes pass only as named fields of their kind.
- An exception event keeps `exception.type`; its message and stack trace are dropped.
- A status keeps its code; its description, which is often an exception's message, is dropped.
- A log record's body is its event code or `log.text`; the exception it carries is dropped.

Python's log records reach OpenTelemetry through `OtelLogHandler`, which hands on the event code, the `extra`
fields and the exception's type, never the formatted message (the SDK's own `LoggingHandler` is deprecated).
"""

import logging
from collections.abc import Sequence

from opentelemetry._logs import LoggerProvider, LogRecord, SeverityNumber
from opentelemetry.sdk._logs import ReadableLogRecord
from opentelemetry.sdk._logs.export import LogRecordExporter, LogRecordExportResult
from opentelemetry.sdk.trace import Event, ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.trace import Link, Status

from emh.obs import logs, redact

EXCEPTION_KEEPS = ("exception.type",)


def span(original: ReadableSpan) -> ReadableSpan:
    """A copy of a span with only what may leave the process."""
    return ReadableSpan(
        name=redact.text(original.name),
        context=original.context,
        parent=original.parent,
        resource=original.resource,
        attributes=redact.attributes(dict(original.attributes or {})),
        events=[_event(e) for e in original.events],
        links=[Link(link.context, redact.attributes(dict(link.attributes or {}))) for link in original.links],
        kind=original.kind,
        status=Status(original.status.status_code),
        start_time=original.start_time,
        end_time=original.end_time,
        instrumentation_scope=original.instrumentation_scope,
    )


def _event(original: Event) -> Event:
    raw = dict(original.attributes or {})
    if original.name == "exception":
        kept = {k: redact.code(str(raw[k]).lower(), "exception") for k in EXCEPTION_KEEPS if k in raw}
        return Event("exception", kept, original.timestamp)
    return Event(redact.code(original.name, "event"), redact.attributes(raw), original.timestamp)


def log_record(original: ReadableLogRecord) -> ReadableLogRecord:
    """A copy of a log record with its event code as body and only named fields."""
    record = original.log_record
    attributes = dict(record.attributes or {})
    copy = LogRecord(
        timestamp=record.timestamp,
        observed_timestamp=record.observed_timestamp,
        context=record.context,
        severity_text=record.severity_text,
        severity_number=record.severity_number,
        body=redact.code(record.body, "log.text"),
        attributes=redact.attributes(attributes)
        | {k: redact.code(str(attributes[k]).lower(), "exception") for k in EXCEPTION_KEEPS if k in attributes},
        event_name=redact.code(record.event_name, "") or None,
    )
    copy.trace_id, copy.span_id, copy.trace_flags = record.trace_id, record.span_id, record.trace_flags
    return ReadableLogRecord(copy, original.resource, original.instrumentation_scope, original.limits)


class RedactingSpanExporter(SpanExporter):
    def __init__(self, inner: SpanExporter) -> None:
        self._inner = inner

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self._inner.export([span(s) for s in spans])

    def shutdown(self) -> None:
        self._inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self._inner.force_flush(timeout_millis)


class RedactingLogExporter(LogRecordExporter):
    def __init__(self, inner: LogRecordExporter) -> None:
        self._inner = inner

    def export(self, batch: Sequence[ReadableLogRecord]) -> LogRecordExportResult:
        return self._inner.export([log_record(r) for r in batch])

    def shutdown(self) -> None:
        self._inner.shutdown()  # type: ignore[no-untyped-call]  # the SDK declares shutdown without types

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self._inner.force_flush(timeout_millis)


_SEVERITY = {
    logging.DEBUG: SeverityNumber.DEBUG,
    logging.INFO: SeverityNumber.INFO,
    logging.WARNING: SeverityNumber.WARN,
    logging.ERROR: SeverityNumber.ERROR,
    logging.CRITICAL: SeverityNumber.FATAL,
}


class OtelLogHandler(logging.Handler):
    """Python logging into OpenTelemetry: the event code as body, the `extra` fields as attributes."""

    def __init__(self, provider: LoggerProvider, level: int = logging.NOTSET) -> None:
        super().__init__(level)
        self._provider = provider

    def emit(self, record: logging.LogRecord) -> None:
        attributes: dict[str, object] = dict(logs.fields(record))
        if record.exc_info is not None and record.exc_info[1] is not None:
            exc = record.exc_info[1]
            attributes["exception.type"] = f"{type(exc).__module__}.{type(exc).__qualname__}"
        cid = logs.correlation_id()
        if cid is not None:
            attributes["correlation_id"] = cid
        stamp = int(record.created * 1_000_000_000)
        self._provider.get_logger(record.name).emit(
            LogRecord(
                timestamp=stamp,
                observed_timestamp=stamp,
                severity_text=record.levelname,
                severity_number=_SEVERITY.get(record.levelno, SeverityNumber.UNSPECIFIED),
                body=redact.code(record.msg, "log.text"),
                attributes=redact.attributes(attributes) | {k: str(v) for k, v in attributes.items() if k == "exception.type"},
            )
        )
