"""Metrics from the catalog (Design 5.9) through the OpenTelemetry API.

Only catalog metrics can be recorded, each with only its catalog attributes, and every attribute value goes through
`redact`. The meter comes from the wiring (Azure Monitor in the tenant, an in-memory reader in the tests).
"""

from dataclasses import dataclass, field
from typing import Protocol

from opentelemetry.metrics import Counter, Meter, _Gauge

from emh.obs import catalog, redact


class MetricError(ValueError):
    pass


class Metrics(Protocol):
    def record(self, name: str, value: float, **attributes: object) -> None:
        """Set a gauge or add to a counter."""
        ...


@dataclass(slots=True)
class OtelMetrics:
    meter: Meter
    _instruments: dict[str, Counter | _Gauge] = field(default_factory=dict)

    def record(self, name: str, value: float, **attributes: object) -> None:
        entry = catalog.load().metrics.get(name)
        if entry is None or entry.emitted_by is None:
            raise MetricError(f"{name} is not a metric the package records")
        if set(attributes) != set(entry.attributes):
            raise MetricError(f"{name} takes exactly {sorted(entry.attributes)}")
        clean = {k: str(v) for k, v in redact.attributes(attributes).items()}
        instrument = self._instruments.get(name)
        if instrument is None:
            if entry.kind == "counter":
                instrument = self.meter.create_counter(name, unit=entry.unit)
            else:
                instrument = self.meter.create_gauge(name, unit=entry.unit)
            self._instruments[name] = instrument
        if isinstance(instrument, Counter):
            instrument.add(value, clean)
        else:
            instrument.set(value, clean)
