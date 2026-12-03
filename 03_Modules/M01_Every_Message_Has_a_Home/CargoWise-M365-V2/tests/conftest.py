"""Shared fixtures. Only synthetic MODEL data and the EM03 realism read model are used; the EM06 holdout is not."""

import datetime as dt
import hashlib
import json
import random
import resource
from collections.abc import Callable
from pathlib import Path
from typing import Any

import build_contracts  # tools/build_contracts.py: the reference build of Appendix D, revision 5
import pytest
import yaml
from hypothesis import settings

from emh.domain.model import WorkItem
from emh.domain.readmodel import ReadModelIndex

ROOT = Path(__file__).resolve().parents[1]

# Under mutmut (the copy in `mutants/`), a mutant that allocates without end fails its test with MemoryError instead of
# being killed by the system with signal 9 and left without a verdict (`decode_tuple`, `i = 4`; MUTANTS.md).
MUTATION_MEMORY_LIMIT = 4 * 1024**3
if ROOT.name == "mutants":
    resource.setrlimit(resource.RLIMIT_AS, (MUTATION_MEMORY_LIMIT, resource.getrlimit(resource.RLIMIT_AS)[1]))
REALISM = ROOT / "corpus" / "realism"
SEED = 20261128

# Hypothesis profiles (O1). `ci` is the default and the gate: derandomized, so every run draws the same examples;
# a fixed number of examples per test; a deadline per example; no example database. `dev` explores further and
# keeps failing examples in `.hypothesis/` (never part of the package). Select with --hypothesis-profile=dev.
HYPOTHESIS_CI_EXAMPLES = 200
HYPOTHESIS_DEADLINE = dt.timedelta(milliseconds=1000)
settings.register_profile(
    "ci",
    derandomize=True,
    max_examples=HYPOTHESIS_CI_EXAMPLES,
    deadline=HYPOTHESIS_DEADLINE,
    database=None,
    print_blob=True,
)
settings.register_profile("dev", max_examples=2000, deadline=HYPOTHESIS_DEADLINE)
settings.load_profile("ci")


@pytest.fixture(scope="session")
def bc() -> Any:
    return build_contracts


@pytest.fixture(scope="session")
def examples() -> dict[str, Any]:
    return build_contracts.examples()


@pytest.fixture(scope="session")
def template() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((ROOT / "config/examples/templates/ocean-import-clerk.v3.yaml").read_text())
    return data


@pytest.fixture(scope="session")
def catalog() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((ROOT / "config/examples/metrics.yaml").read_text())
    return data


@pytest.fixture(scope="session")
def em03_readmodel() -> dict[str, Any]:
    raw = (REALISM / "EM03_readmodel_v1.json").read_bytes()
    model: dict[str, Any] = json.loads(raw)
    return {
        "schema_version": "readmodel.v1",
        "environment": "fixture",
        "snapshot": {
            "exported_at": "2026-11-20T12:00:00Z",
            "row_counts": {"jobs": len(model["jobs"]), "organizations": len(model["organizations"])},
            "sha256": hashlib.sha256(raw).hexdigest(),
        },
        **model,
    }


@pytest.fixture(scope="session")
def index(em03_readmodel: dict[str, Any]) -> ReadModelIndex:
    return ReadModelIndex.build(em03_readmodel)


@pytest.fixture
def rng() -> random.Random:
    return random.Random(SEED)


WI_ID = "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f"
H = hashlib.sha256(b"MODEL").hexdigest()


def base_item(**overrides: Any) -> WorkItem:
    """A valid work item in state `new`, without references; overrides use JSON names."""
    obj: dict[str, Any] = {
        "schema_version": "workitem.v1",
        "workitem_id": WI_ID,
        "identity": {"kind": "internet_message_id", "value_hash": H, "collision_id": None},
        "deliveries": [
            {
                "mailbox_code": "OCEAN-IMPORT-HOU01",
                "immutable_id_hash": H,
                "received_at": "2026-11-30T14:01:12-06:00",
                "folder_code": None,
            }
        ],
        "references": [],
        "job": None,
        "job_suggested": None,
        "job_resolution": "none",
        "class": "status_inquiry",
        "risk": {"high_risk": False, "reasons": [], "trust": "passed"},
        "owner": {"team_code": "OCEAN-IMPORT", "owner_ref": "staff:0a1b2c3d4e5f6071"},
        "state": "new",
        "tier": None,
        "not_yet_resets": 0,
        "due_at": None,
        "review": None,
        "closure": None,
        "quote": None,
        "readmodel_snapshot": H,
        "history": [],
        "created_at": "2026-11-30T14:01:20-06:00",
    }
    obj.update(overrides)
    return WorkItem.from_obj(obj)


@pytest.fixture(scope="session")  # a pure factory; session scope lets hypothesis tests use it
def make_item() -> Callable[..., WorkItem]:
    return base_item
