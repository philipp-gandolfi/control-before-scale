"""C5: the OpenTelemetry exporter payload holds no address, no subject and no body (Design 5.7, EM08-88).

The spans and log records are made the way instrumentation makes them, with what an instrumented Graph call, a
failing parser and a careless log line would put there; the test reads the exported JSON as a whole."""

import logging

import httpx
import pytest
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, LogRecordExportResult, SimpleLogRecordProcessor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Link, Status, StatusCode

from emh.adapters.graph.client import GraphReader
from emh.inbound.ports import UnknownSourceError
from emh.obs import logs
from emh.obs.telemetry import OtelLogHandler, RedactingLogExporter, RedactingSpanExporter

ADDRESS = "clerk.model@example.com"
SUBJECT = "MODEL invoice 4711 overdue"
BODY = "Dear MODEL team, please pay"
FORBIDDEN = ("@", SUBJECT, BODY, "MSCU1234565", "AAMkAD-MODEL")


def _clean(payload: str) -> None:
    for word in FORBIDDEN:
        assert word not in payload, word


def test_a_span_leaves_with_its_template_and_its_named_fields_only() -> None:
    inner = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(RedactingSpanExporter(inner)))
    tracer = provider.get_tracer("emh.test")
    url = f"https://graph.microsoft.com/v1.0/users/{ADDRESS}/messages/AAMkAD-MODEL/$value"
    with tracer.start_as_current_span(f"GET {url}") as other:
        pass
    with tracer.start_as_current_span(
        f"GET {url}",
        attributes={"url.full": url, "http.request.method": "GET", "mail.subject": SUBJECT, "mailbox": "OCEAN-IMPORT-HOU01"},
        links=[Link(other.get_span_context(), {"reason": SUBJECT, "items": 2})],
    ) as span:
        span.add_event("page", {"items": 50, "body": BODY})
        span.add_event(f"note for {ADDRESS}")
        span.record_exception(UnknownSourceError(f"{SUBJECT} from {ADDRESS}: {BODY}"))
        span.set_status(Status(StatusCode.ERROR, f"{SUBJECT} {ADDRESS}"))
    exported = inner.get_finished_spans()[-1]
    _clean(exported.to_json())
    assert exported.name == "GET https://graph.microsoft.com/v1.0/users/{id}/messages/{id}/$value"
    assert dict(exported.attributes or {}) == {
        "url.full": "https://graph.microsoft.com/v1.0/users/{id}/messages/{id}/$value",
        "http.request.method": "GET",
        "mailbox": "OCEAN-IMPORT-HOU01",
    }
    events = {e.name: dict(e.attributes or {}) for e in exported.events}
    assert events == {"page": {"items": 50}, "event": {}, "exception": {"exception.type": "emh.inbound.ports.unknownsourceerror"}}
    assert exported.status.status_code is StatusCode.ERROR
    assert exported.status.description is None
    assert dict(exported.links[0].attributes or {}) == {"reason": "<redacted>", "items": 2}


def test_a_forced_graph_error_leaves_nothing_of_its_answer() -> None:
    """A 400 from Graph quotes the request in its body; the reader keeps the code only, and the span keeps less."""
    answer = f'{{"error": {{"code": "ErrorInvalidRecipients", "message": "{ADDRESS} {SUBJECT}"}}}}'
    transport = httpx.MockTransport(lambda _request: httpx.Response(400, text=answer))
    reader = GraphReader(lambda: "MODEL-token", transport=transport)
    inner = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(RedactingSpanExporter(inner)))
    with provider.get_tracer("emh.test").start_as_current_span("graph.delta") as span:
        with pytest.raises(UnknownSourceError) as raised:
            reader.delta_page("7f3c2b1a-0d4e-4f5a-8b6c-1d2e3f4a5b6c", "inbox", None)
        span.record_exception(raised.value)
        span.set_status(Status(StatusCode.ERROR, str(raised.value)))
    reader.close()
    assert str(raised.value) == "400"
    _clean(inner.get_finished_spans()[0].to_json())


def test_a_log_record_leaves_with_its_code_and_its_named_fields_only() -> None:
    inner = InMemoryLogRecordExporter()
    provider = LoggerProvider()
    provider.add_log_record_processor(SimpleLogRecordProcessor(RedactingLogExporter(inner)))
    logger = logging.getLogger("emh.test.otel")
    handler = OtelLogHandler(provider)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        with logs.correlation("ab" * 32):
            logger.info("delta.page", extra={"emh": {"mailbox": "OCEAN-IMPORT-HOU01", "items": 3, "subject": SUBJECT}})
        logger.info("mail from %s: %s", ADDRESS, BODY)
        try:
            raise UnknownSourceError(f"{SUBJECT} {ADDRESS}")
        except UnknownSourceError:
            logger.exception("delta.page_failed")
    finally:
        logger.removeHandler(handler)
    records = inner.get_finished_logs()
    for record in records:
        _clean(record.to_json())
    first, second, third = (r.log_record for r in records)
    assert first.body == "delta.page"
    assert dict(first.attributes or {}) == {"mailbox": "OCEAN-IMPORT-HOU01", "items": 3, "correlation_id": "ab" * 32}
    assert (first.severity_text, first.severity_number.name if first.severity_number else None) == ("INFO", "INFO")
    assert second.body == "log.text"
    assert third.body == "delta.page_failed"
    assert dict(third.attributes or {}) == {"exception.type": "emh.inbound.ports.unknownsourceerror"}


class _Inner(InMemorySpanExporter):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[str] = []

    def shutdown(self) -> None:
        self.calls.append("shutdown")

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        self.calls.append(f"flush:{timeout_millis}")
        return True


class _InnerLogs(InMemoryLogRecordExporter):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[str] = []

    def shutdown(self) -> None:
        self.calls.append("shutdown")

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        self.calls.append(f"flush:{timeout_millis}")
        return True


def test_the_wrappers_hand_on_flush_and_shutdown() -> None:
    spans, logs_ = _Inner(), _InnerLogs()
    wrapped, wrapped_logs = RedactingSpanExporter(spans), RedactingLogExporter(logs_)
    assert wrapped.export([]) is SpanExportResult.SUCCESS
    assert wrapped_logs.export([]) is LogRecordExportResult.SUCCESS
    assert wrapped.force_flush(5) and wrapped_logs.force_flush(5)
    wrapped.shutdown()
    wrapped_logs.shutdown()
    assert spans.calls == ["flush:5", "shutdown"]
    assert logs_.calls == ["flush:5", "shutdown"]
