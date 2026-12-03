"""The catalog of alarms and metrics (`catalog.yaml`), read once and checked (Design 5.9)."""

from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from typing import Any, Literal

import yaml

from emh.obs import redact


@dataclass(frozen=True, slots=True)
class Alarm:
    code: str
    severity: int
    runbook: str
    source: Literal["package", "monitor"]


@dataclass(frozen=True, slots=True)
class Metric:
    name: str
    kind: Literal["gauge", "counter"]
    unit: str
    attributes: tuple[str, ...]
    emitted_by: str | None
    later: str | None


@dataclass(frozen=True, slots=True)
class Catalog:
    alarms: dict[str, Alarm]
    metrics: dict[str, Metric]


class CatalogError(ValueError):
    pass


def parse(raw: Any) -> Catalog:
    """Check and type the catalog; a wrong entry is refused, never skipped."""
    if not isinstance(raw, dict) or set(raw) != {"alarms", "metrics"}:
        raise CatalogError("the catalog has two keys: alarms and metrics")
    if not isinstance(raw["alarms"], dict) or not isinstance(raw["metrics"], dict):
        raise CatalogError("alarms and metrics are maps")
    alarms: dict[str, Alarm] = {}
    for code, entry in raw["alarms"].items():
        if redact.code(code, "") != code or not isinstance(entry, dict):
            raise CatalogError(f"alarm {code!r}: not a code")
        source = entry.get("source", "package")
        if entry.get("severity") not in (1, 2, 3) or source not in ("package", "monitor"):
            raise CatalogError(f"alarm {code}: severity 1 to 3, source package or monitor")
        if set(entry) - {"severity", "runbook", "source"} or not str(entry.get("runbook", "")).startswith("alarm-"):
            raise CatalogError(f"alarm {code}: fields severity, runbook (alarm-...), source")
        alarms[code] = Alarm(code, entry["severity"], entry["runbook"], source)
    metrics: dict[str, Metric] = {}
    for name, entry in raw["metrics"].items():
        if not isinstance(entry, dict) or not str(name).startswith("emh.") or redact.code(name, "") != name:
            raise CatalogError(f"metric {name!r}: a name under emh.")
        if entry.get("kind") not in ("gauge", "counter") or ("emitted_by" in entry) == ("later" in entry):
            raise CatalogError(f"metric {name}: kind gauge or counter, and either emitted_by or later")
        attributes = tuple(entry.get("attributes", ()))
        if any(a not in redact.FIELDS for a in attributes):
            raise CatalogError(f"metric {name}: every attribute is a field that redaction knows")
        metrics[name] = Metric(name, entry["kind"], str(entry["unit"]), attributes, entry.get("emitted_by"), entry.get("later"))
    return Catalog(alarms, metrics)


@cache
def load() -> Catalog:
    return parse(yaml.safe_load(files("emh.obs").joinpath("catalog.yaml").read_text(encoding="utf-8")))
