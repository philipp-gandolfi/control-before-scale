"""Alarms as structured log events (Design 5.9): Azure Monitor raises them by severity (infra/modules/monitor.bicep).

An alarm is a code from the catalog and a key: a hash, or a mailbox's business code. It never carries text. A code
that is not in the catalog is still raised, at severity 1 under `alarm.unknown`, so a missing entry cannot silence it.
"""

import logging
from dataclasses import dataclass, field

from emh.obs import catalog, redact

UNKNOWN = "alarm.unknown"


@dataclass(slots=True)
class AlarmLog:
    """The `Alarms` port (emh.ports.effects) over a logger; the wiring sends that logger to Azure Monitor."""

    logger: logging.Logger
    raised: list[tuple[str, int]] = field(default_factory=list)  # code and severity, for the sweep's own summary

    def alarm(self, code: str, key_hash: str) -> None:
        entry = catalog.load().alarms.get(code)
        severity = 1 if entry is None else entry.severity
        extra: dict[str, object] = {"alarm.code": code if entry is not None else UNKNOWN, "alarm.severity": severity}
        if entry is None:
            extra["reason"] = redact.code(code, "alarm.not_a_code")
        if redact.value(redact.Kind.MAILBOX, key_hash) == key_hash:
            extra["mailbox"] = key_hash
        else:
            extra["alarm.key"] = redact.value(redact.Kind.HASH, key_hash)
        self.raised.append((str(extra["alarm.code"]), severity))
        self.logger.error("alarm", extra={"emh": extra})
