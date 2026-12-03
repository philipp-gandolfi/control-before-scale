"""The read-model loader and the pydantic mirror of readmodel.v1 (Design 3.2, O11, U16)."""

import copy
import datetime as dt
import hashlib
import json
from typing import Any, get_args
from zoneinfo import ZoneInfo

import pytest
from effects_support import AlarmLog
from pydantic import ValidationError
from receiving import readmodel

from emh.adapters.cargowise.export_reader import ReadModelLoader
from emh.contracts import check, schema
from emh.domain import model
from emh.domain.errors import DomainError

ZONE = ZoneInfo("America/Chicago")


def export_of(doc: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    body = {k: doc[k] for k in ("branch", "organizations", "jobs")}
    raw = json.dumps(body, sort_keys=True).encode()
    control = {
        "exported_at": doc["snapshot"]["exported_at"],
        "row_counts": {"jobs": len(body["jobs"]), "organizations": len(body["organizations"])},
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    return raw, control


def test_the_mirror_accepts_what_the_schema_accepts(em03_readmodel: dict[str, Any]) -> None:
    for doc in (readmodel(), em03_readmodel):
        assert check("readmodel.v1", doc) == []
        assert model.parse("readmodel.v1", doc, local_zone=ZONE).to_obj()["jobs"][0]["job_number"].startswith("S9")


def _bad_cases() -> list[tuple[str, dict[str, Any]]]:
    base = readmodel()
    cases: list[tuple[str, dict[str, Any]]] = []

    def case(name: str, edit: Any) -> None:
        doc = copy.deepcopy(base)
        edit(doc)
        cases.append((name, doc))

    case("a fixture field in production", lambda d: d.update(label="MODEL"))
    case("an unknown job property such as a body", lambda d: d["jobs"][0].update(body="MODEL"))
    case("an unknown organization property", lambda d: d["organizations"]["CUS-KEL"].update(email="x@example.org"))
    case("a bad job number", lambda d: d["jobs"][0].update(job_number="s9-01"))
    case("a job number with a final line break", lambda d: d["jobs"][0].update(job_number="S900000010\n"))
    case("an unknown role", lambda d: d["organizations"]["CUS-KEL"].update(role="friend"))
    case("a phone number in clear", lambda d: d["organizations"]["CUS-KEL"].update(verified_phone_ref="+15555550100"))
    case("a negative row count", lambda d: d["snapshot"]["row_counts"].update(jobs=-1))
    case("no snapshot hash", lambda d: d["snapshot"].pop("sha256"))
    case("a null where a value may only be absent", lambda d: d["jobs"][0].update(customer_org_code=None))
    case("a milestone without its time", lambda d: d["jobs"][0]["milestones"][0].pop("at"))
    case("an unknown mode", lambda d: d["jobs"][0].update(mode="rail"))
    case("a bad branch code", lambda d: d["branch"].update(code="HOU1"))
    case("an environment that does not exist", lambda d: d.update(environment="test"))
    case(
        "a fixture result in a production request",
        lambda d: d["jobs"][0].update(
            document_requests=[{"request_id": "REQ-1", "job": "S900000010", "document_type": "CIV",
                                "sent_at": "2026-11-20T08:00:00-06:00", "expected_state_at_snapshot": "we_wait"}]
        ),
    )  # fmt: skip
    return cases


@pytest.mark.parametrize(("name", "doc"), _bad_cases(), ids=[c[0] for c in _bad_cases()])
def test_both_layers_reject_the_same_cases(name: str, doc: dict[str, Any]) -> None:
    assert check("readmodel.v1", doc) != [], name
    with pytest.raises(ValidationError):
        model.parse("readmodel.v1", doc, local_zone=ZONE)


def test_an_unknown_offset_needs_the_branch_zone() -> None:
    doc = readmodel()
    doc["snapshot"]["exported_at"] = "2026-11-30T08:50:00-00:00"
    assert check("readmodel.v1", doc) == []  # the format is valid RFC 3339 (U16)
    with pytest.raises((ValidationError, DomainError)):
        model.parse("readmodel.v1", doc)
    parsed = model.parse("readmodel.v1", doc, local_zone=ZONE)
    at = dt.datetime.fromisoformat(parsed.to_obj()["snapshot"]["exported_at"])
    assert at == dt.datetime(2026, 11, 30, 14, 50, tzinfo=dt.UTC)  # the wall time in Houston (U16)


def _fields(node: dict[str, Any]) -> tuple[set[str], set[str]]:
    return set(node["properties"]), set(node.get("required", []))


def test_the_mirror_has_the_schema_fields_required_fields_and_enums() -> None:
    s = schema("readmodel.v1")
    job = s["$defs"]["job_production"]
    org = s["properties"]["organizations"]["additionalProperties"]
    pairs = [
        (model.ReadModel, s),
        (model.Snapshot, s["properties"]["snapshot"]),
        (model.Branch, s["properties"]["branch"]),
        (model.Organization, org),
        (model.Job, job),
        (model.Milestone, job["properties"]["milestones"]["items"]),
        (model.DocumentRequest, job["properties"]["document_requests"]["items"]),
        (model.FixtureDocumentRequest, s["$defs"]["job_fixture"]["properties"]["document_requests"]["items"]),
        (model.Notice, job["properties"]["recent_proactive_notifications"]["items"]),
    ]
    for cls, node in pairs:
        props, required = _fields(node)
        assert set(cls.model_fields) == props, cls.__name__
        assert {n for n, f in cls.model_fields.items() if f.is_required()} == required, cls.__name__
    assert set(get_args(model.OrgRole)) == set(org["properties"]["role"]["enum"])
    fixture = s["$defs"]["job_fixture"]["properties"]
    assert {k: v for k, v in job["properties"].items() if k != "document_requests"} == {
        k: v for k, v in fixture.items() if k != "document_requests"
    }


def test_a_good_export_comes_into_force() -> None:
    alarms = AlarmLog()
    loader = ReadModelLoader(alarms)
    raw, control = export_of(readmodel())
    assert loader.load(raw, control) is None and alarms.raised == []
    assert loader.current is not None and loader.current.readmodel["environment"] == "production"
    assert loader.current.index.is_party("S900000010", "CUS-KEL")


def _rejected(loader: ReadModelLoader, raw: bytes, control: dict[str, Any]) -> str | None:
    before = loader.current
    reason = loader.load(raw, control)
    assert loader.current is before  # the previous snapshot stays in force
    return reason


def test_every_mismatch_rejects_the_whole_export_and_keeps_the_snapshot() -> None:
    alarms = AlarmLog()
    loader = ReadModelLoader(alarms)
    raw, control = export_of(readmodel())
    assert loader.load(raw, control) is None
    assert _rejected(loader, raw, control | {"extra": 1}) == "readmodel.control"
    assert _rejected(loader, raw + b" ", control) == "readmodel.hash"
    bad = b"{not json"
    assert _rejected(loader, bad, control | {"sha256": hashlib.sha256(bad).hexdigest()}) == "readmodel.json"
    lst = b"[]"
    assert _rejected(loader, lst, control | {"sha256": hashlib.sha256(lst).hexdigest()}) == "readmodel.shape"
    assert _rejected(loader, raw, control | {"row_counts": {"jobs": 2, "organizations": 3}}) == "readmodel.rows"
    doc = readmodel()
    doc["jobs"][0]["body"] = "MODEL"
    raw2, control2 = export_of(doc)
    assert _rejected(loader, raw2, control2) == "readmodel.contract"
    doc = readmodel()
    doc["branch"]["time_zone"] = "Mars/Olympus_Mons"
    raw3, control3 = export_of(doc)
    assert _rejected(loader, raw3, control3) == "readmodel.mirror"
    doc = readmodel()
    doc["jobs"][1]["job_number"] = doc["jobs"][0]["job_number"]
    raw4, control4 = export_of(doc)
    assert _rejected(loader, raw4, control4) == "readmodel.duplicate_job"
    assert alarms.codes() == [
        "readmodel.control", "readmodel.hash", "readmodel.json", "readmodel.shape", "readmodel.rows",
        "readmodel.contract", "readmodel.mirror", "readmodel.duplicate_job",
    ]  # fmt: skip


def test_an_older_export_never_replaces_a_newer_snapshot() -> None:
    """C-06: exports come into force in the order of their export time, not of their arrival."""
    alarms = AlarmLog()
    loader = ReadModelLoader(alarms)
    older = readmodel()
    older["jobs"] = older["jobs"][:-1]
    raw_new, control_new = export_of(readmodel())
    raw_old, control_old = export_of(older)
    control_new["exported_at"] = "2026-11-30T09:00:00-06:00"
    control_old["exported_at"] = "2026-11-30T08:00:00-06:00"
    assert loader.load(raw_new, control_new) is None
    held = loader.current
    assert _rejected(loader, raw_old, control_old) == "readmodel.order"  # yesterday's file delivered again
    same_instant = control_old | {"exported_at": "2026-11-30T15:00:00Z"}  # the instant in force, other data
    assert _rejected(loader, raw_old, same_instant) == "readmodel.order"
    assert loader.load(raw_new, dict(control_new)) is None and loader.current is held  # the same delivery again
    earlier = control_new | {"exported_at": "2026-11-30T07:00:00-06:00"}
    assert loader.load(raw_new, earlier) is None and loader.current is held  # the same bytes, older: no change (EM14)
    assert alarms.codes() == ["readmodel.order", "readmodel.order"]


def test_the_same_data_exported_later_refreshes_the_snapshot() -> None:
    alarms = AlarmLog()
    loader = ReadModelLoader(alarms)
    raw, control = export_of(readmodel())
    assert loader.load(raw, control | {"exported_at": "2026-11-30T08:00:00-06:00"}) is None
    assert loader.load(raw, control | {"exported_at": "2026-11-30T09:00:00-06:00"}) is None
    assert loader.current is not None and loader.current.readmodel["snapshot"]["exported_at"] == "2026-11-30T09:00:00-06:00"
    assert alarms.raised == []


def test_the_order_compares_instants_and_reads_an_unknown_offset_in_the_branch_zone() -> None:
    """U16 with C-06: 08:50 written with -00:00 is 14:50 UTC in Houston, so 14:00 UTC is the older export."""
    loader = ReadModelLoader(AlarmLog())
    raw, control = export_of(readmodel())
    other = readmodel()
    other["jobs"] = other["jobs"][:-1]
    other_raw, other_control = export_of(other)
    assert loader.load(raw, control | {"exported_at": "2026-11-30T08:50:00-00:00"}) is None
    assert _rejected(loader, other_raw, other_control | {"exported_at": "2026-11-30T14:00:00Z"}) == "readmodel.order"
    assert loader.load(other_raw, other_control | {"exported_at": "2026-11-30T15:00:00Z"}) is None


def test_production_refuses_fixture_fields_and_fixtures_may_carry_them(em03_readmodel: dict[str, Any]) -> None:
    body = {k: v for k, v in em03_readmodel.items() if k not in ("schema_version", "environment", "snapshot")}
    raw = json.dumps(body, sort_keys=True).encode()
    control = {
        "exported_at": "2026-11-20T21:30:00-06:00",
        "row_counts": {"jobs": len(body["jobs"]), "organizations": len(body["organizations"])},
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    assert ReadModelLoader(AlarmLog()).load(raw, control) == "readmodel.shape"
    fixture = ReadModelLoader(AlarmLog(), environment="fixture")
    assert fixture.load(raw, control) is None
    assert fixture.current is not None and len(fixture.current.readmodel["jobs"]) == 50
