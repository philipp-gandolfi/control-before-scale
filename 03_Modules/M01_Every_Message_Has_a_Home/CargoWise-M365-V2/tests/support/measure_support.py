"""MODEL work items, a read model and a charter for the C6 tests. Synthetic data only (RFC 2606 domains, MODEL codes).

Every work item starts as V2 creates one and reaches its state through the fact function, so each state in a test is
one the pipeline can reach. The week 2026-W49 runs from Monday, November 30, 2026, 00:00 in Houston (06:00 UTC); its
report is due Monday, December 7, 2026, 08:00 in Houston, 14:00 UTC.
"""

import datetime as dt
import hashlib
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from emh.domain import facts
from emh.domain.enums import ReviewReason, Tier
from emh.domain.facts import Fact, FactKind
from emh.domain.model import WorkItem
from emh.measure.charter import Charter

ROOT = Path(__file__).resolve().parents[2]
ZONE = "America/Chicago"
BOX, BOX2, OTHER = "OCEAN-IMPORT-HOU01", "OCEAN-IMPORT-HOU02", "AIR-EXPORT-HOU01"
TEAMS = {BOX: "OCEAN-IMPORT", BOX2: "OCEAN-IMPORT", OTHER: "AIR-EXPORT"}
W49 = dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC)  # Monday 00:00 in Houston
DUE49 = dt.datetime(2026, 12, 7, 14, 0, tzinfo=dt.UTC)  # the next Monday, 08:00 in Houston
CATALOG: dict[str, Any] = yaml.safe_load((ROOT / "config/examples/metrics.yaml").read_text(encoding="utf-8"))
NAMESPACE = uuid.UUID("5d0c7a8e-13b1-4f62-9a0e-6b1f2c3d4e5f")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def charter(**changes: Any) -> Charter:
    base = Charter.load(ROOT / "config/examples/scorecard-hou01.yaml").model_dump()
    return Charter.model_validate(base | changes)


def readmodel(jobs: Sequence[tuple[str, str, str]] = (), *, branch: str = "HOU-01") -> dict[str, Any]:
    """(job number, mode, status) per job, all of the branch unless the number starts with X (another branch)."""
    rows = [
        {"job_number": n, "mode": m, "status": s, "branch_code": "LAX-01" if n.startswith("X") else branch} for n, m, s in jobs
    ]
    return {"branch": {"code": branch, "time_zone": ZONE}, "jobs": rows}


def shipments(ocean: int = 0, air: int = 0, road: int = 0, closed: int = 0) -> list[tuple[str, str, str]]:
    out = [(f"S9{i:08d}", "ocean", "open") for i in range(ocean)]
    out += [(f"A9{i:08d}", "air", "open") for i in range(air)]
    out += [(f"R9{i:08d}", "road", "open") for i in range(road)]
    out += [(f"C9{i:08d}", "ocean", "closed") for i in range(closed)]
    return out


def _token(job: str) -> dict[str, Any]:
    return {
        "kind": "cw_job",
        "value_norm": job,
        "location": "new",
        "evidence": "E2",
        "folded": False,
        "check_digit": "not_applicable",
        "readmodel_matches": 1,
        "resolved_job": job,
    }


def new(
    name: str,
    *,
    received: dt.datetime,
    boxes: Sequence[str] = (BOX,),
    cls: str = "status_inquiry",
    job: str | None = None,
) -> WorkItem:
    """A message as the pipeline creates its work item, assigned to its owner."""
    obj: dict[str, Any] = {
        "schema_version": "workitem.v1",
        "workitem_id": str(uuid.uuid5(NAMESPACE, name)),
        "identity": {"kind": "internet_message_id", "value_hash": sha(f"<{name}@example.org>"), "collision_id": None},
        "deliveries": [
            {"mailbox_code": b, "immutable_id_hash": sha(f"{name}/{b}"), "received_at": received.isoformat(), "folder_code": None}
            for b in boxes
        ],
        "references": [_token(job)] if job else [],
        "job": job,
        "job_suggested": None,
        "job_resolution": "resolved" if job else "none",
        "class": cls,
        "risk": {"high_risk": False, "reasons": [], "trust": "passed"},
        "owner": {"team_code": TEAMS.get(boxes[0]), "owner_ref": "staff:0a1b2c3d4e5f6071"},
        "state": "new",
        "tier": None,
        "not_yet_resets": 0,
        "due_at": None,
        "review": None,
        "closure": None,
        "quote": None,
        "readmodel_snapshot": sha("MODEL snapshot"),
        "history": [],
        "created_at": received.isoformat(),
    }
    item, _ = facts.apply(WorkItem.from_obj(obj), Fact(FactKind.OWNER_ASSIGNED), received)
    return item


def step(item: WorkItem, kind: FactKind, at: dt.datetime, **fields: Any) -> WorkItem:
    out, outcome = facts.apply(item, Fact(kind, **fields), at)
    assert outcome.applied, outcome
    return out


def client_wait(name: str, *, received: dt.datetime, due: dt.datetime, **kw: Any) -> WorkItem:
    return step(new(name, received=received, **kw), FactKind.INBOUND_REQUEST, received, due_at=due)


def our_request(name: str, *, received: dt.datetime, due: dt.datetime, **kw: Any) -> WorkItem:
    item = new(name, received=received, cls="document_requested", **kw)
    return step(item, FactKind.OUR_REQUEST_SEEN, received, tier=Tier.W1, due_at=due)


def in_review(name: str, *, received: dt.datetime, due: dt.datetime, **kw: Any) -> WorkItem:
    return step(
        new(name, received=received, **kw), FactKind.SENT_TO_REVIEW, received, review_reason=ReviewReason.NO_MATCH, due_at=due
    )


def teams(code: str) -> str | None:
    return TEAMS.get(code)


def cells(doc: Mapping[str, Any]) -> dict[tuple[str, str, str], tuple[Any, Any, bool]]:
    return {(r["metric"], r["team_code"], r["mode"]): (r["numerator"], r["denominator"], r["suppressed"]) for r in doc["rows"]}
