# ADR-018 · Redaction by allowlist, before every exporter (proposed in C5)

- **Status:** proposed in increment C5; for review in EM17 (Reviewer B)
- **Context:**
  - Design 0.4 and 5.7: OpenTelemetry carries what V2 hands it, so V2 removes bodies, subjects and addresses before
    export and tests that it does (EM08-88).
  - A span or log record cannot be changed after it ended; a span processor sees it read-only.
  - The SDK's `LoggingHandler` is deprecated (OpenTelemetry Python 1.45); the Azure Monitor exporter is still a beta
    (1.0.0b59) and the distro built on it adds instrumentation that records URLs and messages.
- **Decision:**
  - Only named fields leave the process, each with a kind (code, mailbox code, hash, GUID, count, number, flag, HTTP
    method, URL template, RFC 3339 time); a value without its kind's shape becomes `<redacted>`. A URL keeps its scheme,
    host and the path's names. An exception keeps its type, never its message.
  - The redaction wraps the exporters (`RedactingSpanExporter`, `RedactingLogExporter`), and `OtelLogHandler` hands
    Python's log records to OpenTelemetry as event code plus fields. Metrics take only catalog attributes.
  - The Function app builds the pipeline itself with the pinned exporter, not the distro, and signs in with Entra ID:
    local authentication of Application Insights is off; statsbeat is off.
- **Consequences:** a new field must be named in `emh.obs.redact.FIELDS`; until then it is dropped, never exported.
- **Rejected:** a blocklist of known personal fields, which lets through what nobody thought of; relying on Azure
  Monitor's sampling or masking, which happens after the data left V2.

## Addendum, C5 v2 (review EM17, G-F67)

V2's redaction covers what V2 exports. The Functions host records its own requests, and Graph's validation request
carries `validationToken` in the query. A workspace transformation (`infra/modules/monitor.bicep`) therefore cuts the
query from `AppRequests.Url` and empties a property bag or message that names the token, in `AppRequests` and
`AppTraces`, before they are stored. The tenant test checks a stored validation request. The severity of an alarm
reaches Application Insights as the text property the alert rules read: the pinned exporter turns every log attribute
into a string property (`tests/obs/test_obs_alarms.py`).

