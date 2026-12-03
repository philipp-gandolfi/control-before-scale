"""Contracts: the package's schemas, the reference build, the pydantic mirror and the domain validators agree."""

import copy
import json
import typing
from enum import StrEnum
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator
from pydantic import BaseModel, ValidationError

from emh import contracts
from emh.domain import model, timestamps
from emh.domain.rules import RuleSet

ROOT = Path(__file__).resolve().parents[2]
CORE = ("action.v1", "workitem.v1", "event.v1")


def test_package_schemas_equal_the_reference_build(bc: Any) -> None:
    assert set(contracts.NAMES) == set(bc.SCHEMAS)
    for name in contracts.NAMES:
        assert contracts.schema(name) == json.loads(json.dumps(bc.SCHEMAS[name])), name
        Draft202012Validator.check_schema(contracts.schema(name))


def test_c03_every_schema_carries_its_revision(bc: Any) -> None:
    """C-03: the revision-4 build stamped `x-revision: 3` on the revision-4 schemas. The stamp is the revision now:
    6, and 7 for `scorecard.v1`, whose domain rule changed (C6 v2, EM22 G-F92), and for `workitem.v1`, whose subject
    may carry E2 in a message that starts a thread (C6 v2, decision 238)."""
    assert bc.REVISION == 6 and bc.REVISIONS == {"scorecard.v1": 7, "workitem.v1": 7}
    stamps = {name: contracts.schema(name)["x-revision"] for name in contracts.NAMES}
    assert stamps.pop("scorecard.v1") == 7 and stamps.pop("workitem.v1") == 7 and set(stamps.values()) == {6}


def test_c04_the_build_and_the_package_read_patterns_and_dates_alike(bc: Any) -> None:
    """C-04: the self-contained build carries its own copy of the translation and of the RFC 3339 profile."""
    for p in contracts.all_patterns():
        assert bc.python_pattern(p) == contracts.python_pattern(p)
    for v in ("2026-11-30T09:00:00-06:00", "2026-11-30T09:00:00.5Z", "2026-11-30T09:00+00:00", "20261130T090000+0000"):
        try:
            built = bc.rfc3339_date_time(v)
        except ValueError:
            built = None
        assert built == (timestamps.parse_date_time(v) if contracts.format_ok("date-time", v) else None), v
    assert not any("patternProperties" in json.dumps(contracts.schema(n)) for n in contracts.NAMES)


def test_examples_pass_both_layers(examples: dict[str, Any], template: dict[str, Any], catalog: dict[str, Any]) -> None:
    for name, inst in examples.items():
        contract = name.split("#")[0]
        assert contracts.check(contract, inst, catalog) == [], name
        if contract in CORE:
            model.parse(contract, inst)
    assert contracts.check("template.v1", template) == []


def test_every_rejecting_case_is_rejected(
    bc: Any, examples: dict[str, Any], template: dict[str, Any], catalog: dict[str, Any]
) -> None:
    cases = bc.rejecting(examples, template)
    assert len(cases) == 115  # revision 6: the 106 of revision 5, plus 8 for C-04; W33 for workitem.v1 revision 7
    for cid, contract, inst, why in cases:
        assert contracts.check(contract, inst, catalog) != [], f"{cid} accepted: {why}"


def test_pydantic_mirror_rejects_the_same_cases(bc: Any, examples: dict[str, Any], template: dict[str, Any]) -> None:
    core = [c for c in bc.rejecting(examples, template) if c[1] in CORE]
    assert len(core) == 66  # revision 6: the 57 of revision 5, plus 4 action, 2 work-item and 2 event cases for C-04;
    # W33 for workitem.v1 revision 7
    for cid, contract, inst, why in core:
        with pytest.raises(ValidationError):
            model.parse(contract, inst)
        assert cid, why


def _enum_values(annotation: Any) -> set[str] | None:
    for arg in typing.get_args(annotation) or (annotation,):
        if isinstance(arg, type) and issubclass(arg, StrEnum):
            return {e.value for e in arg}
        if typing.get_origin(arg) is typing.Literal:
            return {str(a) for a in typing.get_args(arg)}
    return None


def _compare(py: type[BaseModel], js: dict[str, Any], path: str) -> None:
    props = js.get("properties", {})
    names = {f.alias or n for n, f in py.model_fields.items()}
    assert names == set(props), f"{path}: fields differ: {names ^ set(props)}"
    required = {f.alias or n for n, f in py.model_fields.items() if f.is_required()}
    assert required == set(js.get("required", [])), f"{path}: required differs: {required ^ set(js.get('required', []))}"
    for n, f in py.model_fields.items():
        name = f.alias or n
        enum = props[name].get("enum")
        values = _enum_values(f.annotation)
        if enum is not None and values is not None:
            assert {e for e in enum if e is not None} == values, f"{path}.{name}: enum differs"


def test_pydantic_structure_matches_the_schemas() -> None:
    _compare(model.Action, contracts.schema("action.v1"), "action")
    _compare(model.ActionKeyModel, contracts.schema("action.v1")["properties"]["key"], "action.key")
    wi = contracts.schema("workitem.v1")
    _compare(model.WorkItem, wi, "workitem")
    _compare(model.ReferenceModel, wi["properties"]["references"]["items"], "workitem.references")
    _compare(model.Risk, wi["properties"]["risk"], "workitem.risk")
    _compare(model.Delivery, wi["properties"]["deliveries"]["items"], "workitem.deliveries")
    _compare(model.HistoryEntry, wi["properties"]["history"]["items"], "workitem.history")
    _compare(model.Event, contracts.schema("event.v1"), "event")


def test_explicit_null_where_the_schema_forbids_it(examples: dict[str, Any]) -> None:
    for field in ("stage", "updated_at", "reconcile"):
        bad = copy.deepcopy(examples["action.v1"])
        bad[field] = None
        assert contracts.check("action.v1", bad) != []
        with pytest.raises(ValidationError, match="absent but not null"):
            model.parse("action.v1", bad)


def test_config_files_validate(catalog: dict[str, Any]) -> None:
    cfg = yaml.safe_load((ROOT / "config/examples/pilot-hou01.yaml").read_text())
    assert contracts.check("config.v1", cfg) == []
    assert contracts.check("metrics.v1", catalog) == []
    assert RuleSet.load(ROOT / "config/rules/intent-model.v1.yaml").rules


def test_realism_data_fit_their_contracts(em03_readmodel: dict[str, Any]) -> None:
    assert contracts.check("readmodel.v1", em03_readmodel) == []
    production = dict(em03_readmodel, environment="production")
    assert contracts.check("readmodel.v1", production) != []  # fixture fields are refused in production
    lines = (ROOT / "corpus/realism/EM03_corpus_v1.jsonl").read_text(encoding="utf-8").splitlines()
    messages = [json.loads(x) for x in lines if x.strip()]
    assert len(messages) == 200
    assert all(contracts.check("corpus-message.v1", m) == [] for m in messages)


def test_scorecard_needs_its_catalog(examples: dict[str, Any]) -> None:
    assert contracts.check("scorecard.v1", examples["scorecard.v1"]) == ["scorecard needs its metric catalog"]
