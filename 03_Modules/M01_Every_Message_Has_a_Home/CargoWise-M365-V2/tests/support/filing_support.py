"""MODEL work items, copies and a filing context for the C4 tests. Synthetic data only; jobs from the EM03 realism
read model or the small read model of the receiving tests."""

import datetime as dt
import hashlib
import json
import uuid
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from emh.domain.model import WorkItem
from emh.filing.matrix import FilingMatrix
from emh.filing.propose import Context, Copy, Desk
from emh.ports.docs import EdocsReader

ROOT = Path(__file__).resolve().parents[2]
MATRIX = FilingMatrix.load(ROOT / "config" / "examples" / "filing-matrix.yaml")
TEMPLATE = yaml.safe_load((ROOT / "config" / "examples" / "templates" / "ocean-import-clerk.v5.yaml").read_text())
TEMPLATE_V4 = yaml.safe_load((ROOT / "config" / "examples" / "templates" / "ocean-import-clerk.v4.yaml").read_text())
TEMPLATE_V3 = yaml.safe_load((ROOT / "config" / "examples" / "templates" / "ocean-import-clerk.v3.yaml").read_text())
REALISM = json.loads((ROOT / "corpus" / "realism" / "EM03_readmodel_v1.json").read_text())
BOX, BOX2, PLAIN = "OCEAN-IMPORT-HOU01", "OCEAN-IMPORT-HOU02", "CS-HOU01"  # PLAIN: a mailbox without a template
CLIENTS = frozenset({"CUS-ALD", "CUS-KEL", "CUS-MER", "CUS-VEB"})
AT = dt.datetime(2026, 12, 7, 15, 0, tzinfo=dt.UTC)
EDOCS = "cargowise:HOU-01"
NAMESPACE = uuid.UUID("debf2eea-d65b-44fe-854d-39c5afc7f1f7")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def wid(name: str) -> str:
    return str(uuid.uuid5(NAMESPACE, name))


def token(job: str) -> dict[str, Any]:
    """A clean job number in the new part: the one token that links (EM09 G-C01)."""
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


def invoice_ref(number: str, job: str) -> dict[str, Any]:
    return {
        "kind": "invoice",
        "value_norm": number,
        "location": "new",
        "evidence": "none",
        "folded": False,
        "check_digit": "not_applicable",
        "readmodel_matches": 1,
        "resolved_job": job,
    }


def item(
    name: str,
    *,
    job: str | None = None,
    cls: str = "status_inquiry",
    copies: Sequence[tuple[str, str]] = ((BOX, "AAMk-1"),),
    refs: list[dict[str, Any]] | None = None,
    state: str | None = None,
    review: str | None = None,
    high_risk: list[str] | None = None,
    job_suggested: str | None = None,
    quote: dict[str, Any] | None = None,
) -> WorkItem:
    """A valid work item; `copies` are (mailbox, immutable ID) in order of arrival."""
    linked = job is not None
    obj: dict[str, Any] = {
        "schema_version": "workitem.v1",
        "workitem_id": wid(name),
        "identity": {"kind": "internet_message_id", "value_hash": sha(f"<{name}@example.org>"), "collision_id": None},
        "deliveries": [
            {
                "mailbox_code": box,
                "immutable_id_hash": sha(immutable),
                "received_at": (AT - dt.timedelta(minutes=30 - i)).isoformat(),
                "folder_code": None,
            }
            for i, (box, immutable) in enumerate(copies)
        ],
        "references": refs if refs is not None else ([token(job)] if linked else []),
        "job": job,
        "job_suggested": job_suggested,
        "job_resolution": "resolved" if linked else "none",
        "class": cls,
        "risk": {"high_risk": bool(high_risk), "reasons": high_risk or [], "trust": "passed"},
        "owner": {"team_code": "OCEAN-IMPORT", "owner_ref": "staff:0a1b2c3d4e5f6071"},
        "state": state or ("review" if review or high_risk else "new"),
        "tier": None,
        "not_yet_resets": 0,
        "due_at": None,
        "review": None if review is None else {"reason": review, "due_at": (AT + dt.timedelta(hours=8)).isoformat()},
        "closure": None,
        "quote": quote,
        "readmodel_snapshot": sha("MODEL snapshot"),
        "history": [],
        "created_at": AT.isoformat(),
    }
    return WorkItem.from_obj(obj)


def copies(w: WorkItem, ids: Iterable[str], *, folder: str = "inbox", archived: frozenset[str] = frozenset()) -> list[Copy]:
    """The copies of a work item by immutable ID, matched to its deliveries' mailboxes."""
    boxes = {d.immutable_id_hash: d.mailbox_code for d in w.deliveries}
    return [Copy(boxes[sha(i)], i, folder, i in archived) for i in ids]


def readmodel(jobs: Iterable[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    return {"jobs": list(jobs if jobs is not None else REALISM["jobs"])}


def context(
    *,
    desks: Mapping[str, Mapping[str, Any]] | None = None,
    clients: frozenset[str] = CLIENTS,
    edocs: EdocsReader | None = None,
    edocs_write: bool = False,
    model: Mapping[str, Any] | None = None,
) -> Context:
    templates = desks if desks is not None else {BOX: TEMPLATE, BOX2: TEMPLATE}
    return Context.build(
        MATRIX,
        {code: Desk(t, clients) for code, t in templates.items()},
        model or readmodel(),
        edocs_target=EDOCS,
        edocs_write=edocs_write,
        edocs=edocs,
        rule_version="ocean-import-clerk@5",
    )
