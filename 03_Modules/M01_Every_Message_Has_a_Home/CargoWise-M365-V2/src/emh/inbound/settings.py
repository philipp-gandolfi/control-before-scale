"""Receiving settings that only Kinward Freight or the tenant can confirm, as data with MODEL values (ACCEPTANCE.md).

They live in `config/examples/receiving-hou01.yaml` (schema `receiving.v1`, local to the package) until config.v1
takes them over with Design v3. Strict JSON parsing: no value is coerced.
"""

import json
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from emh.domain.enums import MessageClass

STRICT = ConfigDict(extra="forbid", strict=True, frozen=True)
Domain = Annotated[str, StringConstraints(pattern=r"^[a-z0-9](?:[a-z0-9-]{0,62}\.)+[a-z]{2,63}$")]
StaffRef = Annotated[str, StringConstraints(pattern=r"^staff:[0-9a-f]{16}$")]
OrgCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9-]{2,32}$")]


class DraftSettings(BaseModel):
    model_config = STRICT
    per_sender_per_day: Annotated[int, Field(ge=0, le=50)]
    global_stop: bool
    portal_hint_url: Annotated[str, StringConstraints(pattern=r"^https://[a-z0-9.-]+\.example\.(?:com|net|org)/[A-Za-z0-9/_-]*$")]


class OwnerSettings(BaseModel):
    model_config = STRICT
    client_assignment: dict[OrgCode, StaffRef]  # W21: from CargoWise; MODEL values here
    rotation: Annotated[list[StaffRef], Field(min_length=1)]


class ReceivingSettings(BaseModel):
    model_config = STRICT
    schema_version: Literal["receiving.v1"]
    own_authserv_id: Domain  # T28, EM08-Q15: the boundary Kinward Freight's tenant controls
    internal_domains: Annotated[list[Domain], Field(min_length=1)]
    public_suffixes: Annotated[list[Domain], Field(min_length=1)]  # MODEL; the Public Suffix List is not vendored
    forward_min_quote_chars: Annotated[int, Field(ge=64, le=10_000)]
    provenance_min_chars: Annotated[int, Field(ge=64, le=1_000)]  # Design 2A.5: 64, longer than every grammar
    they_wait_classes: Annotated[list[MessageClass], Field(min_length=1)]
    review_deadline_business_hours: Annotated[int, Field(ge=1, le=40)]
    max_page_crashes: Annotated[int, Field(ge=2, le=2)]  # Design 2A.3; since C5 v4 per item: its second crash dead-letters it
    draft: DraftSettings
    owner: OwnerSettings

    @classmethod
    def load(cls, path: Path) -> "ReceivingSettings":
        return cls.model_validate_json(json.dumps(yaml.safe_load(path.read_text(encoding="utf-8"))))
