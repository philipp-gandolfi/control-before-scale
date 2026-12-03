"""The Monday Scorecard's settings from the measurement charter (Design 6.4 and 6.5; T11), as data with MODEL values.

Kinward Freight signs the charter in the pilot's first week (P1). Until then `config/examples/scorecard-hou01.yaml` holds MODEL
values: the people per team, the smallest group and cell that may be shown, the baseline weeks, the comparison
mailbox, the quality the numbers need and where the page goes. The charter has no field in config.v1, whose contract
stays at revision 6 (O22): it is its own file, `scorecard.v1-settings`, checked here. Strict JSON parsing: no value is
coerced.

`Measurement` reads the charter and the metric catalog from the receiving folder, as `scorecard.yaml` and
`metrics.yaml`, with a digest of its own: the charter is signed apart from the receiving configuration, by the branch
manager, IT and data protection (Design 6.5), so a change to it is its own change record.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from emh import contracts
from emh.measure import weeks

FILES = ("scorecard.yaml", "metrics.yaml")
BASELINE_SPAN = 3  # the baseline weeks are the `report` and `shadow` weeks: the first week and at most three after it

STRICT = ConfigDict(extra="forbid", strict=True, frozen=True)
Code = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{1,31}$")]
Week = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-W(?:0[1-9]|[1-4][0-9]|5[0-3])$")]
Audience = Literal["branch_manager", "operations", "it"]


class Charter(BaseModel):
    model_config = STRICT
    schema_version: Literal["scorecard.v1-settings"]
    charter_version: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9:._/@-]{0,63}$")]
    signed: bool  # false: MODEL values, nobody signed them yet
    first_week: Week  # the first week a report is due for: the pilot's first `report` week
    baseline_weeks: Annotated[list[Week], Field(max_length=4)]  # the `report` and `shadow` weeks (Design 6.3)
    min_group: Annotated[int, Field(ge=5, le=50)]  # people: a team below it is never shown
    min_shipments: Annotated[int, Field(ge=5, le=10_000)]  # a cell below it is suppressed
    teams: Annotated[dict[Code, Annotated[int, Field(ge=1, le=500)]], Field(min_length=1)]  # people per team (T11)
    audiences: Annotated[list[Audience], Field(min_length=1)]
    comparison_mailbox: Code | None  # in `report` the whole pilot; None until Kinward Freight names it
    min_coverage: Annotated[float, Field(ge=0.5, le=1.0)]  # the share of pilot mailboxes with a fresh delta round
    max_backlog_minutes: Annotated[int, Field(ge=5, le=1440)]
    site: Annotated[str, StringConstraints(pattern=r"^/sites/[A-Za-z0-9-]{2,64}(?:/[A-Za-z0-9 _-]{1,64}){1,4}$")]
    service_mailbox: Code  # the mailbox that holds the draft with the link; a person sends it (ENT19, G-B01)

    @model_validator(mode="after")
    def _weeks(self) -> "Charter":
        if len(set(self.audiences)) != len(self.audiences):
            raise ValueError("an audience is named twice")
        if len(set(self.baseline_weeks)) != len(self.baseline_weeks):
            raise ValueError("a baseline week is named twice")  # it would count twice in the pooled baseline (G-F91)
        last = weeks.shift(self.first_week, BASELINE_SPAN)
        if any(not self.first_week <= w <= last for w in self.baseline_weeks):  # "2026-W49" sorts as its week does
            raise ValueError("a baseline week lies outside the pilot's first weeks")
        return self

    @classmethod
    def load(cls, path: Path) -> "Charter":
        return cls.model_validate_json(json.dumps(yaml.safe_load(path.read_text(encoding="utf-8"))))


class MeasurementError(ValueError):
    """A measurement file that is missing or breaks its contract; the error names the file."""


def manifest(folder: Path) -> dict[str, str]:
    """The SHA-256 of each measurement file, and under `*` the SHA-256 of the lines `<sha256>  <name>`."""
    missing = [name for name in FILES if not (folder / name).is_file()]
    if missing:
        raise MeasurementError(f"the measurement configuration lacks {', '.join(missing)}")
    files = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in FILES}
    lines = "".join(f"{files[name]}  {name}\n" for name in FILES)
    return files | {"*": hashlib.sha256(lines.encode("ascii")).hexdigest()}


@dataclass(frozen=True, slots=True)
class Measurement:
    charter: Charter
    catalog: Mapping[str, Any]  # metrics.v1
    digest: str

    @classmethod
    def load(cls, folder: Path) -> "Measurement":
        digest = manifest(folder)["*"]
        catalog = yaml.safe_load((folder / "metrics.yaml").read_text(encoding="utf-8"))
        if contracts.check("metrics.v1", catalog):
            raise MeasurementError("metrics.yaml breaks metrics.v1")
        return cls(Charter.load(folder / "scorecard.yaml"), catalog, digest)
