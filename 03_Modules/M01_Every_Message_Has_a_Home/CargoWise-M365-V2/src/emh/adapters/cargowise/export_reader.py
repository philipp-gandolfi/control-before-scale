"""The read-model loader (Design 3.2): the supported CargoWise export with its control file, all or nothing.

The export is a JSON document with `branch`, `organizations` and `jobs` (a PROPOSAL until the CargoWise administrator
delivers the export definition, EM08-Q11). The control file names the export time, the row counts and the SHA-256 of
the export bytes. Before anything changes, the loader checks the hash and the counts; the schema then checks the shape
and the pydantic mirror checks it again (O11), with U16 for times written with `-00:00`. On any mismatch the whole
export is rejected, the previous snapshot stays in force and an alarm goes out: a partial load is never applied.

Exports come into force in the order of their export time, not of their arrival (C-06). An export that is not later
than the snapshot in force is rejected with `readmodel.order`, unless it carries the same bytes: the same data again
changes nothing and raises no alarm (EM14 on C-06). The same data exported later refreshes the snapshot's age.

Every organization a job names is in the export (`readmodel.unknown_org`, EM14 G-F25): trust and linking resolve
parties from it. The snapshot in force is stored, and `restore` brings it back after a restart, checked again like a
new export (Design 3.2, G-F26). Until one is in force, nothing links automatically, and `readmodel.absent` says why.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import ValidationError

from emh.contracts import check
from emh.domain import timestamps
from emh.domain.errors import DomainError
from emh.domain.model import ReadModel
from emh.domain.readmodel import ReadModelIndex
from emh.ports.effects import Alarms
from emh.ports.store import SnapshotStore

EXPORT_KEYS = frozenset({"branch", "organizations", "jobs"})
NO_EXPORT = "0" * 64  # the alarm key when there is no export to name


@dataclass(frozen=True, slots=True)
class Loaded:
    readmodel: dict[str, Any]
    index: ReadModelIndex


@dataclass(slots=True)
class ReadModelLoader:
    alarms: Alarms
    environment: Literal["production", "fixture"] = "production"
    snapshots: SnapshotStore | None = None
    current: Loaded | None = field(default=None)

    def load(self, export: bytes, control: Mapping[str, Any]) -> str | None:
        """Load one export. Returns None when it is in force, else the reason code it was rejected for."""
        digest = hashlib.sha256(export).hexdigest()
        before = self.current
        reason = self._reason(export, control, digest)
        if reason is not None:
            self.alarms.alarm(reason, digest)
        elif self.current is not before and self.snapshots is not None:
            self.snapshots.save_snapshot(self.environment, export, dict(control))
        return reason

    def restore(self) -> str | None:
        """At start-up: the stored snapshot comes back into force, checked again like a new export (G-F26)."""
        saved = None if self.snapshots is None else self.snapshots.last_snapshot(self.environment)
        if saved is None:
            self.alarms.alarm("readmodel.absent", NO_EXPORT)
            return "readmodel.absent"
        export, control = saved
        digest = hashlib.sha256(export).hexdigest()
        reason = self._reason(export, control, digest)
        if reason is not None:
            self.alarms.alarm(reason, digest)
        return reason

    def _reason(self, export: bytes, control: Mapping[str, Any], digest: str) -> str | None:
        if set(control) != {"exported_at", "row_counts", "sha256"}:
            return "readmodel.control"
        if control["sha256"] != digest:
            return "readmodel.hash"
        try:
            body = json.loads(export)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return "readmodel.json"
        if not isinstance(body, dict) or set(body) - EXPORT_KEYS - _fixture_keys(self.environment):
            return "readmodel.shape"
        counts = control["row_counts"]
        if counts != {"jobs": len(body.get("jobs", [])), "organizations": len(body.get("organizations", {}))}:
            return "readmodel.rows"
        doc = {"schema_version": "readmodel.v1", "environment": self.environment, "snapshot": dict(control), **body}
        if check("readmodel.v1", doc):
            return "readmodel.contract"
        try:
            zone = ZoneInfo(doc["branch"]["time_zone"])
            ReadModel.from_obj(doc, local_zone=zone)
        except (ValidationError, ZoneInfoNotFoundError, DomainError):
            return "readmodel.mirror"
        numbers = [j["job_number"] for j in doc["jobs"]]
        if len(numbers) != len(set(numbers)):
            return "readmodel.duplicate_job"
        if _names_an_unknown_organization(doc):
            return "readmodel.unknown_org"
        if self.current is not None:
            held = self.current.readmodel
            new_at = timestamps.parse_date_time(control["exported_at"], local_zone=zone)
            held_at = timestamps.parse_date_time(
                held["snapshot"]["exported_at"], local_zone=ZoneInfo(held["branch"]["time_zone"])
            )
            if new_at <= held_at:  # not later than the snapshot in force (C-06)
                return None if digest == held["snapshot"]["sha256"] else "readmodel.order"
        self.current = Loaded(doc, ReadModelIndex.build(doc))
        return None


def _names_an_unknown_organization(doc: Mapping[str, Any]) -> bool:
    known = set(doc["organizations"])
    for job in doc["jobs"]:
        named = [job.get("customer_org_code"), job.get("carrier_org_code"), *(job.get("party_org_codes") or [])]
        if any(code is not None and code not in known for code in named):
            return True
    return False


def _fixture_keys(environment: str) -> frozenset[str]:
    """Fixture exports may carry the evaluation fields; production exports may not (Design 3.2)."""
    if environment == "fixture":
        return frozenset({"evaluation_window", "label", "model_version", "purpose", "synthetic"})
    return frozenset()
