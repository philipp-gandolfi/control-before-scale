"""A receiver wired with MODEL data for the pipeline tests: the package's configuration files, the pinned TR39
table, a small synthetic read model and a fixed clock. Nothing here touches a network or writes a file."""

import datetime as dt
import functools
import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from emh.domain.normalize import ConfusableTable
from emh.domain.rules import RuleSet
from emh.inbound.pipeline import Receiver
from emh.inbound.separate import MarkerSet
from emh.inbound.settings import ReceivingSettings

ROOT = Path(__file__).resolve().parents[2]
CST = dt.timezone(dt.timedelta(hours=-6))
NOW = dt.datetime(2026, 11, 30, 9, 0, tzinfo=CST)  # Monday, 09:00 in Houston (MODEL)
BOX = "OCEAN-IMPORT-HOU01"
PHONE = "phone:0a1b2c3d4e5f6071"


def readmodel(now: dt.datetime = NOW) -> dict[str, Any]:
    jobs = [
        {
            "job_number": "S900000010", "mode": "ocean", "status": "open", "branch_code": "HOU-01",
            "customer_org_code": "CUS-KEL", "carrier_org_code": "CAR-ASH", "house_bill_of_lading": "HBL-HOU-26-5401",
            "containers": ["ZXQU3805277"], "purchase_orders": ["PO-M-8401"],
            "milestones": [{"event": "booking_confirmed", "at": "2026-11-20T08:35:00-06:00"},
                           {"event": "vessel_departed", "at": "2026-11-25T18:00:00-06:00"}],
            "eta": "2026-12-04T15:40:00-06:00",
        },
        {
            "job_number": "S900000011", "mode": "ocean", "status": "open", "branch_code": "HOU-01",
            "customer_org_code": "CUS-ALD", "carrier_org_code": "CAR-ASH", "containers": ["ZXQU3805277"],
            "milestones": [], "eta": None,
        },
        {"job_number": "S900000012", "mode": "air", "status": "closed", "branch_code": "HOU-01", "customer_org_code": "CUS-KEL"},
    ]  # fmt: skip
    orgs = {
        "CUS-KEL": {
            "name": "Kelmora Vessels (MODEL)",
            "role": "customer",
            "domain": "kelmora.example.net",
            "verified_phone_ref": PHONE,
        },
        "CUS-ALD": {"name": "Aldervane Displays (MODEL)", "role": "customer", "domain": "aldervane.example.com"},
        "CAR-ASH": {"name": "Ashbar Wake Lines (MODEL)", "role": "ocean_carrier", "domain": "ashbar-wake.example.net"},
    }
    body = json.dumps({"jobs": jobs, "organizations": orgs}, sort_keys=True).encode()
    return {
        "schema_version": "readmodel.v1",
        "environment": "production",
        "snapshot": {
            "exported_at": (now - dt.timedelta(minutes=10)).isoformat(),
            "row_counts": {"jobs": len(jobs), "organizations": len(orgs)},
            "sha256": hashlib.sha256(body).hexdigest(),
        },
        "branch": {"code": "HOU-01", "time_zone": "America/Chicago"},
        "jobs": jobs,
        "organizations": orgs,
    }


def load(name: str) -> Any:
    return yaml.safe_load((ROOT / name).read_text(encoding="utf-8"))


@functools.cache
def _static() -> tuple[ReceivingSettings, RuleSet, MarkerSet, ConfusableTable]:
    return (
        ReceivingSettings.load(ROOT / "config/examples/receiving-hou01.yaml"),
        RuleSet.load(ROOT / "config/rules/intent-model.v1.yaml"),
        MarkerSet.load(ROOT / "config/examples/quote-markers.yaml"),
        ConfusableTable.pinned(ROOT / "data/unicode/18.0.0/confusables.txt"),
    )


class Clock:
    def __init__(self, now: dt.datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> dt.datetime:
        return self.now


def config(mailboxes: int = 1) -> dict[str, Any]:
    cfg: dict[str, Any] = load("config/examples/pilot-hou01.yaml")
    first = cfg["mailboxes"][0]
    cfg["mailboxes"] = [first] + [dict(first, code=f"OCEAN-IMPORT-HOU0{i}") for i in range(2, mailboxes + 1)]
    return cfg


def receiver(
    clock: Clock | None = None,
    *,
    model: dict[str, Any] | None = None,
    mailboxes: int = 1,
    state: Any = None,
    mail: Callable[[str, str], bytes | None] | None = None,
    **settings: Any,
) -> Receiver:
    """A receiver on MODEL data. `state` (an `emh.adapters.sql.state.ReceivingState`) puts its state in the SQL store,
    and `mail` is the mailbox it reads an earlier text from again (ADR-019)."""
    c = clock or Clock()
    s, rules, markers, tr39 = _static()
    if settings:
        s = ReceivingSettings.model_validate_json(json.dumps({**s.model_dump(mode="json"), **settings}))
    return Receiver(
        settings=s,
        config=config(mailboxes),
        template=load("config/examples/templates/ocean-import-clerk.v3.yaml"),
        ruleset=rules,
        markers=markers,
        readmodel=model or readmodel(c.now),
        confusables=tr39,
        clock=c,
        mail=mail,
        **(
            {}
            if state is None
            else {
                "registry": state.registry,
                "known": state.known,
                "threads": state.threads,
                "items": state.items,
                "draft_counts": state.draft_counts,
                "requests": state.requests,
            }
        ),
    )
