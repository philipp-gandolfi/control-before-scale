"""Error paths and edges, so every refusal in the core has a test."""

import base64
import copy
import datetime as dt
import json
from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError

from emh import contracts
from emh.domain import facts, keys, linking, model, validators
from emh.domain.enums import CheckDigit, Effect, JobResolution, Location, RefKind, ReviewReason, State, Trust
from emh.domain.errors import DomainError
from emh.domain.normalize import ConfusableTable
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs import awb
from emh.domain.refs.recognize import Candidate

WI = "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f"


def test_key_edges() -> None:
    with pytest.raises(DomainError) as e1:
        keys.decode_tuple(b"\x00\x00")
    assert e1.value.code == "key.truncated"
    with pytest.raises(DomainError) as e2:
        keys.ActionKey("category.set", "x", "y", "none")  # type: ignore[arg-type]
    assert e2.value.code == "key.effect"
    key = keys.ActionKey(Effect.ESCALATE, "job:S900000010|late:1", "OCEAN-IMPORT-HOU01", "none")
    assert key.as_dict() == {
        "effect": "escalate",
        "business_id": "job:S900000010|late:1",
        "target_instance": "OCEAN-IMPORT-HOU01",
        "window_id": "none",
    }
    unknown = base64.b64encode(keys.canonical_tuple(("mail.send", "a", "b", "none"))).decode()
    with pytest.raises(DomainError) as e3:
        keys.ActionKey.from_tuple_b64(unknown)
    assert e3.value.code == "key.effect"
    assert keys.check_stored(key, key.key_hash(), "AAAA", key.label()) == ["tuple unreadable (key.truncated)"]


def test_validator_edges(make_item: Callable[..., Any]) -> None:
    assert validators.action_domain(
        {"effect": "mail.send", "business_id": "x", "target_instance": "y", "window_id": "none"}, "", "", ""
    )[0].startswith("key invalid")
    item = make_item().to_obj()
    item.update(
        job="S900000010",
        job_resolution="resolved",
        thread={"parent_job": "S900000011"},
        references=[
            {
                "kind": "cw_job",
                "value_norm": "S900000010",
                "location": "new",
                "evidence": "E2",
                "folded": False,
                "check_digit": "not_applicable",
                "readmodel_matches": 1,
                "resolved_job": "S900000010",
            }
        ],
    )
    assert "thread names another job" in validators.workitem_domain(item)


def test_contract_edges(examples: dict[str, Any]) -> None:
    naive = copy.deepcopy(examples["workitem.v1"])
    naive["created_at"] = "2026-11-30T14:01:20"
    assert contracts.check("workitem.v1", naive) == ["/created_at format"]
    with pytest.raises(KeyError):
        contracts.schema("nope.v1")
    with pytest.raises(DomainError) as exc:
        model.parse("nope.v1", {})
    assert exc.value.code == "contract.unknown"
    assert isinstance(model.Event.from_json(json.dumps(examples["event.v1"])), model.Event)
    assert contracts.domain_errors("metrics.v1", {}) == []


def test_model_edges() -> None:
    from build_contracts import make_action

    edocs = make_action("edocs.attach", "job:S900000010|doc:POD", "S900000010", "none", stage="L1")
    edocs.pop("stage")
    with pytest.raises(ValidationError, match="eDocs"):
        model.parse("action.v1", edocs)
    assert contracts.check("action.v1", edocs) != []
    ref = {
        "kind": "container",
        "value_norm": "ZXQU3805277",
        "location": "new",
        "evidence": "E2",
        "folded": False,
        "check_digit": "passed",
        "readmodel_matches": 2,
        "resolved_job": "S900000010",
    }
    with pytest.raises(ValidationError, match="single match"):
        model.ReferenceModel.from_obj(ref)
    good = {"stage": "rejected", "valid_until": "2026-12-30", "reason": "PRICE", "decided_by": "person"}
    assert model.Quote.from_obj(good).reason is not None
    for bad in (
        {"stage": "open", "reason": "PRICE", "decided_by": None},
        {"stage": "rejected", "reason": None, "decided_by": "person"},
        {"stage": "expired", "reason": None, "decided_by": "person"},
    ):
        with pytest.raises(ValidationError):
            model.Quote.from_obj({**good, **bad})


def test_fact_guard_and_small_helpers(make_item: Callable[..., Any]) -> None:
    with pytest.raises(DomainError) as exc:
        facts._move(make_item(), State.DONE, "jump", dt.datetime(2026, 11, 30, tzinfo=dt.UTC))
    assert exc.value.code == "facts.transition"
    with pytest.raises(DomainError):
        ConfusableTable.from_lines(["0041"], "fixture")
    assert awb.validate("not an awb") is CheckDigit.FAILED


def test_corroborating_token_with_two_jobs() -> None:
    rm = {
        "snapshot": {"sha256": "0" * 64},
        "jobs": [
            {"job_number": "S900000101", "status": "open", "containers": ["ZXQU3805277"]},
            {"job_number": "S900000102", "status": "open", "containers": ["ZXQU3805277"]},
        ],
    }
    index = ReadModelIndex.build(rm)
    c = Candidate(RefKind.CONTAINER, "ZXQU3805277", Location.NEW, False, False, CheckDigit.PASSED)
    ref = linking.resolve(c, index)
    assert (ref.readmodel_matches, ref.resolved_job) == (2, None)
    d = linking.decide([ref], thread_parent_job=None, trust=Trust.PASSED, high_risk=False, sender_org=None, index=index)
    assert (d.job_resolution, d.review_reason) == (JobResolution.AMBIGUOUS, ReviewReason.SEVERAL_MATCHES)
    assert ref.as_contract()["readmodel_matches"] == 2
