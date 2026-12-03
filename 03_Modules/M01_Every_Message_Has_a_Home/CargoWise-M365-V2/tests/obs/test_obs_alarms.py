"""C5: alarms by code and severity, metrics from one catalog (Design 5.9)."""

import ast
import logging
import re
from pathlib import Path

import pytest
from azure.monitor.opentelemetry.exporter import _utils
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from emh.obs import catalog
from emh.obs.alarms import UNKNOWN, AlarmLog
from emh.obs.catalog import CatalogError
from emh.obs.metrics import MetricError, OtelMetrics

SRC = Path(__file__).resolve().parents[2] / "src" / "emh"
HASH = "ab" * 32
CODE = re.compile(r"[a-z]+\.[a-z_]+")


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def _alarm_log() -> tuple[AlarmLog, _Capture]:
    logger = logging.getLogger("emh.test.alarms")
    capture = _Capture()
    logger.handlers = [capture]
    logger.propagate = False
    return AlarmLog(logger), capture


def test_an_alarm_carries_its_code_severity_and_key() -> None:
    alarms, capture = _alarm_log()
    alarms.alarm("effect.outcome_unknown", HASH)
    alarms.alarm("review.fail_open", "OCEAN-IMPORT-HOU01")
    alarms.alarm("effect.rejected", "Re: MODEL invoice")
    first, second, third = (r.__dict__["emh"] for r in capture.records)
    assert (first["alarm.code"], first["alarm.severity"], first["alarm.key"]) == ("effect.outcome_unknown", 2, HASH)
    assert (second["alarm.code"], second["alarm.severity"], second["mailbox"]) == ("review.fail_open", 1, "OCEAN-IMPORT-HOU01")
    assert third["alarm.key"] == "<redacted>"
    assert all(r.msg == "alarm" and r.levelno == logging.ERROR for r in capture.records)
    assert alarms.raised == [("effect.outcome_unknown", 2), ("review.fail_open", 1), ("effect.rejected", 2)]


def test_a_code_missing_from_the_catalog_still_alarms_at_severity_one() -> None:
    alarms, capture = _alarm_log()
    alarms.alarm("effect.something_new", HASH)
    alarms.alarm("Not A Code", HASH)
    first, second = (r.__dict__["emh"] for r in capture.records)
    assert (first["alarm.code"], first["alarm.severity"], first["reason"]) == (UNKNOWN, 1, "effect.something_new")
    assert second["reason"] == "alarm.not_a_code"


def _calls(tree: ast.AST) -> set[str]:
    """Codes raised in the package: `.alarm("x", ...)`, `alarm="x"`, and what `_alarm`, `_refusal`, `_reason` return."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "alarm":
            first = node.args[0] if node.args else None
            if isinstance(first, ast.Constant):
                found.add(str(first.value))
        if isinstance(node, ast.keyword) and node.arg == "alarm" and isinstance(node.value, ast.Constant) and node.value.value:
            found.add(str(node.value.value))
        if isinstance(node, ast.FunctionDef) and node.name in {"_alarm", "_refusal", "_reason", "alarm_code"}:
            for inner in ast.walk(node):
                if isinstance(inner, ast.Constant) and isinstance(inner.value, str) and CODE.fullmatch(inner.value):
                    found.add(inner.value)
    return found


def _constants(tree: ast.AST) -> set[str]:
    return {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


def test_every_alarm_the_package_raises_is_in_the_catalog_and_every_entry_is_raised() -> None:
    trees = [ast.parse(p.read_text(encoding="utf-8")) for p in sorted(SRC.rglob("*.py"))]
    raised = set().union(*(_calls(t) for t in trees))
    constants = set().union(*(_constants(t) for t in trees))
    entries = catalog.load().alarms
    assert raised - set(entries) == set()
    assert {c for c, a in entries.items() if a.source == "package"} - constants == set()
    assert {c for c, a in entries.items() if a.source == "monitor"} == {
        "outage", "backlog.over_threshold", "queue.dead_letter",
        "sql.storage", "sql.connection_failed", "sql.login_failed", "sql.deadlock",
        "deadline.silent", "scorecard.silent",  # C6 v2: the sweepers' heartbeats (EM22 G-F86)
    }  # fmt: skip


def test_the_catalog_refuses_a_wrong_entry() -> None:
    good = {"alarms": {"a.b": {"severity": 1, "runbook": "alarm-a"}}, "metrics": {}}
    assert catalog.parse(good).alarms["a.b"].source == "package"
    for wrong in (
        [],
        {"alarms": {}},
        {"alarms": [], "metrics": {}},
        {"alarms": {}, "metrics": []},
        {"alarms": {"A.B": {"severity": 1, "runbook": "alarm-a"}}, "metrics": {}},
        {"alarms": {"a.b": []}, "metrics": {}},
        {"alarms": {"a.b": {"severity": 4, "runbook": "alarm-a"}}, "metrics": {}},
        {"alarms": {"a.b": {"severity": 1, "runbook": "alarm-a", "source": "people"}}, "metrics": {}},
        {"alarms": {"a.b": {"severity": 1, "runbook": "a"}}, "metrics": {}},
        {"alarms": {"a.b": {"severity": 1, "runbook": "alarm-a", "text": "x"}}, "metrics": {}},
        {"alarms": {}, "metrics": {"x.y": {"kind": "gauge", "unit": "s", "emitted_by": "m"}}},
        {"alarms": {}, "metrics": {"emh.y": []}},
        {"alarms": {}, "metrics": {"emh.y": {"kind": "histogram", "unit": "s", "emitted_by": "m"}}},
        {"alarms": {}, "metrics": {"emh.y": {"kind": "gauge", "unit": "s"}}},
        {"alarms": {}, "metrics": {"emh.y": {"kind": "gauge", "unit": "s", "emitted_by": "m", "later": "C6"}}},
        {"alarms": {}, "metrics": {"emh.y": {"kind": "gauge", "unit": "s", "emitted_by": "m", "attributes": ["subject"]}}},
    ):
        with pytest.raises(CatalogError):
            catalog.parse(wrong)


def _metrics() -> tuple[OtelMetrics, InMemoryMetricReader]:
    reader = InMemoryMetricReader()
    return OtelMetrics(MeterProvider(metric_readers=[reader]).get_meter("emh.test")), reader


def test_metrics_are_recorded_with_redacted_attributes() -> None:
    metrics, reader = _metrics()
    metrics.record("emh.capture.lag_s", 4.5, mailbox="OCEAN-IMPORT-HOU01")
    metrics.record("emh.capture.lag_s", 5.0, mailbox="clerk.model@example.com")
    metrics.record("emh.effects.outcomes", 2, status="confirmed")
    metrics.record("emh.effects.outcomes", 1, status="confirmed")
    payload = reader.get_metrics_data()
    assert payload is not None
    assert "@" not in payload.to_json()
    points = {
        (m.name, tuple(sorted(dict(p.attributes or {}).items()))): p.value
        for rm in payload.resource_metrics
        for sm in rm.scope_metrics
        for m in sm.metrics
        for p in m.data.data_points
    }
    assert points == {
        ("emh.capture.lag_s", (("mailbox", "OCEAN-IMPORT-HOU01"),)): 4.5,
        ("emh.capture.lag_s", (("mailbox", "<redacted>"),)): 5.0,
        ("emh.effects.outcomes", (("status", "confirmed"),)): 3,
    }


def test_only_catalog_metrics_with_their_attributes() -> None:
    metrics, _ = _metrics()
    with pytest.raises(MetricError):
        metrics.record("emh.nothing", 1)
    with pytest.raises(MetricError):
        metrics.record("emh.template.drift", 1, mailbox="OCEAN-IMPORT-HOU01")  # recorded from a later increment
    with pytest.raises(MetricError):
        metrics.record("emh.capture.lag_s", 1, mailbox="OCEAN-IMPORT-HOU01", subject="MODEL")


def test_every_metric_the_catalog_says_is_recorded_is_named_in_the_package() -> None:
    constants = set().union(*(_constants(ast.parse(p.read_text(encoding="utf-8"))) for p in sorted(SRC.rglob("*.py"))))
    entries = catalog.load().metrics
    assert {n for n, m in entries.items() if m.emitted_by is not None} - constants == set()
    assert {m.emitted_by for m in entries.values() if m.emitted_by is not None} == {"emh.app.handlers", "emh.app.sweeps"}


def test_the_severity_reaches_application_insights_as_the_property_the_rules_read() -> None:
    """The alert rules read `Properties["alarm.severity"]` as text. The pinned exporter (azure-monitor-opentelemetry-
    exporter 1.0.0b59) turns every log attribute into a string property and takes measurements only from its own
    `microsoft.custom_measurements` attribute; this private helper is that step. If it moves, check the rule again
    (EM17, UNCERTAIN on Properties or Measurements)."""
    attributes = {"alarm.code": "webhook.queue", "alarm.severity": 1, "mailbox": "OCEAN-IMPORT-HOU01"}
    assert _utils._filter_custom_properties(attributes)["alarm.severity"] == "1"
    assert _utils._filter_custom_measurements(attributes) == {}
