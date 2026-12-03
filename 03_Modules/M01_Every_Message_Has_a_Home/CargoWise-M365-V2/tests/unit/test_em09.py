"""The findings of review EM09 (Reviewer B, C1 v1), one test or more per finding, on synthetic MODEL data only."""

import base64
import copy
import datetime as dt
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from emh import contracts
from emh.domain import facts, keys, linking, model, validators, window
from emh.domain.enums import Effect, JobResolution, Location, MessageClass, RefKind, ReviewReason, State, Tier, Trust
from emh.domain.errors import DomainError
from emh.domain.facts import Fact, FactKind
from emh.domain.model import WorkItem
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs.labeled import LabelSet
from emh.domain.refs.recognize import Recognizer
from emh.domain.rules import MessageFeatures, Rule, RuleSet, classify

JOB, OTHER, CONTAINER, CUSTOMER = "S900000001", "S900000002", "ZXQU3805277", "CUS-ALD"
T0 = dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)


def refs(index: ReadModelIndex, *parts: tuple[str, Location]) -> list[linking.Reference]:
    rec = Recognizer(index=index)
    return [linking.resolve(c, index) for text, loc in parts for c in rec.recognize(text, loc)]


def decide(index: ReadModelIndex, rs: list[linking.Reference], **kw: Any) -> linking.LinkDecision:
    args: dict[str, Any] = {"thread_parent_job": None, "trust": Trust.PASSED, "high_risk": False, "sender_org": None}
    args.update(kw)
    return linking.decide(rs, index=index, **args)


@pytest.fixture
def shared_index(em03_readmodel: dict[str, Any]) -> ReadModelIndex:
    """The EM03 read model with the container of S900000001 also on the open job S900000002, as in LCL."""
    data = copy.deepcopy(em03_readmodel)
    other = next(j for j in data["jobs"] if j["job_number"] == OTHER)
    other["containers"] = [*other.get("containers", []), CONTAINER]
    other["status"] = "open"
    return ReadModelIndex.build(data)


# ---------------------------------------------------------------- G-C01


def test_g_c01_an_unmatched_second_job_number_stops_the_link(index: ReadModelIndex) -> None:
    d = decide(index, refs(index, (f"Please update {JOB} and S900000099", Location.NEW)))
    assert (d.job_resolution, d.job, d.review_reason) == (JobResolution.NONE, None, ReviewReason.NO_MATCH)


def test_g_c01_a_shared_container_agrees_only_if_it_includes_the_job(shared_index: ReadModelIndex) -> None:
    rs = refs(shared_index, (f"{JOB}, container {CONTAINER}", Location.NEW))
    container = next(r for r in rs if r.kind is RefKind.CONTAINER)
    assert container.readmodel_matches == 2 and container.resolved_job is None
    d = decide(shared_index, rs)
    assert (d.job_resolution, d.job) == (JobResolution.RESOLVED, JOB)  # an LCL container on several open jobs
    assert JOB in container.as_contract()["matched_jobs"]  # the stored item lists the evidence (EM11 G-E01)
    third = next(j for j in sorted(shared_index.jobs) if j not in (JOB, OTHER))
    d = decide(shared_index, refs(shared_index, (f"{third}, container {CONTAINER}", Location.NEW)))
    assert (d.job_resolution, d.review_reason) == (JobResolution.AMBIGUOUS, ReviewReason.SEVERAL_MATCHES)


def test_g_c01_the_stored_contract_needs_the_listed_jobs(examples: dict[str, Any]) -> None:
    w = examples["workitem.v1"]
    second = copy.deepcopy(w)
    second["references"].append(
        {"kind": "cw_job", "value_norm": "S900000099", "location": "new", "evidence": "E2", "folded": False,
         "check_digit": "not_applicable", "readmodel_matches": 0, "resolved_job": None}
    )  # fmt: skip
    shared = copy.deepcopy(w)
    shared["references"][1].update(readmodel_matches=2, resolved_job=None)
    for bad in (second, shared):
        assert contracts.check("workitem.v1", bad) != []
        with pytest.raises(ValidationError):
            model.parse("workitem.v1", bad)
    shared["references"][1]["matches_include_job"] = True  # a flag is no evidence (EM11 G-E01)
    assert contracts.check("workitem.v1", shared) != []
    with pytest.raises(ValidationError):
        model.parse("workitem.v1", shared)
    del shared["references"][1]["matches_include_job"]
    shared["references"][1]["matched_jobs"] = [w["job"], "S900000011"]
    assert contracts.check("workitem.v1", shared) == []
    model.parse("workitem.v1", shared)


# ---------------------------------------------------------------- G-C02, G-C03, G-C10


def _rule(when: dict[str, Any], cls: str) -> Rule:
    # strict JSON mode, as rule files are loaded
    return Rule.model_validate_json(json.dumps({"id": "rule-under-test", "priority": 1, "when": when, "then": {"class": cls}}))


def test_g_c02_only_report_types_count_as_automation() -> None:
    with pytest.raises(ValidationError, match="noise only from automation"):
        _rule({"content_type_prefix": "text"}, "noise_newsletter")
    assert _rule({"content_type_prefix": "multipart/report"}, "noise_ndr").when.automation_only()
    assert _rule({"content_type_prefix": "message/delivery-status"}, "noise_ndr").when.automation_only()


@pytest.mark.parametrize(
    "when",
    [{"language": ["en"]}, {"new_part_any": ["service@parallax-bin.example.net"]}, {"header_present": ["list_id"]}],
)
def test_g_c03_no_rule_emits_spam_or_phishing(when: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="security verdict"):
        _rule(when, "noise_spam_phish")


def test_g_c03_spam_is_never_stored_as_noise(make_item: Callable[..., WorkItem]) -> None:
    obj = make_item().to_obj() | {"state": "noise", "class": MessageClass.NOISE_SPAM_PHISH.value}
    with pytest.raises(ValidationError):
        WorkItem.from_obj(obj)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("El estado del contenedor es bueno, gracias.", MessageClass.UNCLEAR),
        ("Please tell me where isn't a problem.", MessageClass.UNCLEAR),
        ("where is my container", MessageClass.STATUS_INQUIRY),
        ("¿Cuál es el estado de la carga?", MessageClass.STATUS_INQUIRY),
    ],
)
def test_g_c10_phrases_match_whole_words(text: str, expected: MessageClass) -> None:
    rules = RuleSet.load(Path(__file__).resolve().parents[2] / "config/rules/intent-model.v1.yaml")
    assert classify(rules, MessageFeatures(language="en", new_part=text)).message_class is expected


# ---------------------------------------------------------------- G-C04


@pytest.mark.parametrize(
    "text", ["Please review INVALID12345 today", "OCEAN12345 is the booking", "OCT12345 cutoff", "POLICY12345 attached"]
)
def test_g_c04_a_label_never_eats_a_longer_word(text: str) -> None:
    assert LabelSet().find(text) == []


def test_g_c04_real_labels_still_match() -> None:
    assert (RefKind.PO, "12345") in LabelSet().find("PO12345 please")
    assert (RefKind.PO, "450012") in LabelSet().find("PO 4500-12 please")
    assert LabelSet().find("PO Box 123 Houston") == []


# ---------------------------------------------------------------- G-C05, G-C06


@pytest.mark.parametrize(
    ("kw", "reason"),
    [
        ({"trust": Trust.FAILED}, ReviewReason.TRUST_FAILED),
        ({"thread_parent_job": OTHER}, ReviewReason.THREAD_JOB_CONFLICT),
        ({"high_risk": True}, None),
    ],
)
def test_g_c05_the_party_profile_needs_every_condition(index: ReadModelIndex, kw: dict[str, Any], reason: Any) -> None:
    d = decide(index, refs(index, (f"Container {CONTAINER}", Location.NEW)), sender_org=CUSTOMER, **kw)
    assert d.profile is None and d.review_reason is reason
    assert d.job_suggested is None


def test_g_c06_folding_never_suggests_a_job(index: ReadModelIndex) -> None:
    d = decide(index, refs(index, ("Where is S9000\u200b00001 today", Location.NEW)))
    assert (d.review_reason, d.job_suggested) == (ReviewReason.FOLDED_REFERENCE, None)


# ---------------------------------------------------------------- G-C07


def test_g_c07_an_alias_zone_is_refused() -> None:
    at = dt.datetime(2026, 11, 30, 18, 0, tzinfo=dt.UTC)
    assert window.window_id(at, "America/Chicago", "week") == "2026-W49@America/Chicago"
    with pytest.raises(DomainError) as exc:
        window.window_id(at, "US/Central", "week")
    assert exc.value.code == "window.zone"
    assert window.check("2026-W49@US/Central") != []


def test_g_c07_package_and_reference_build_share_the_zone_list(bc: Any) -> None:
    assert window.CANONICAL_ZONES == bc.CANONICAL_ZONES


def test_g_c07_no_listed_zone_is_an_alias_in_the_system_database() -> None:
    zi = Path("/usr/share/zoneinfo/tzdata.zi")
    if not zi.exists():
        if os.environ.get("EMH_ALLOW_NO_TZDATA") != "1":  # CI must not turn green without the check (EM11)
            pytest.fail("no tzdata.zi: the alias cross-check cannot run; set EMH_ALLOW_NO_TZDATA=1 only on a dev machine")
        pytest.skip("EMH_ALLOW_NO_TZDATA=1 on a machine without tzdata.zi")
    aliases = {line.split()[2] for line in zi.read_text().splitlines() if line.startswith("L ")}
    assert not window.CANONICAL_ZONES & aliases


# ---------------------------------------------------------------- G-C08 and U2


def test_g_c08_an_unassigned_code_point_inside_a_token_goes_to_review(index: ReadModelIndex) -> None:
    d = decide(index, refs(index, ("Where is S9000\u037800001", Location.NEW)))
    assert (d.job_resolution, d.review_reason, d.job_suggested) == (
        JobResolution.NONE,
        ReviewReason.UNASSIGNED_CODE_POINT,
        None,
    )


def test_g_c08_a_lower_case_job_number_is_folded_not_lost(index: ReadModelIndex) -> None:
    rs = refs(index, (f"where is {JOB.lower()}", Location.NEW))
    assert rs and all(r.folded for r in rs)
    assert decide(index, rs).review_reason is ReviewReason.FOLDED_REFERENCE


def test_u2_a_character_outside_the_token_does_not_block_it(index: ReadModelIndex) -> None:
    d = decide(index, refs(index, (f"Status of {JOB} please\u200b", Location.NEW)))
    assert (d.job_resolution, d.job) == (JobResolution.RESOLVED, JOB)


# ---------------------------------------------------------------- G-C09 and U1


def test_g_c09_a_wait_opens_only_with_its_deadline(make_item: Callable[..., WorkItem]) -> None:
    item, _ = facts.apply(make_item(), Fact(FactKind.OWNER_ASSIGNED), T0)
    for kind, kw in ((FactKind.INBOUND_REQUEST, {}), (FactKind.OUR_REQUEST_SEEN, {"tier": Tier.W1})):
        with pytest.raises(DomainError) as exc:
            facts.apply(item, Fact(kind, **kw), T0)
        assert exc.value.code == "facts.due"


def test_u1_a_passed_reply_target_keeps_the_state(make_item: Callable[..., WorkItem]) -> None:
    item, _ = facts.apply(make_item(), Fact(FactKind.OWNER_ASSIGNED), T0)
    item, _ = facts.apply(item, Fact(FactKind.INBOUND_REQUEST, due_at=T0 + dt.timedelta(hours=2)), T0)
    same, outcome = facts.apply(item, Fact(FactKind.DEADLINE_PASSED), T0 + dt.timedelta(hours=3))
    assert (same.state, outcome.applied, outcome.reason) == (State.WAITING_ON_US, False, "overdue_is_a_projection")
    assert same.due_at is not None  # OD and the desk lead follow from due_at (Design 2B.4)


# ---------------------------------------------------------------- G-C11, G-C12


def test_g_c11_one_fact_in_two_unicode_forms_is_one_key() -> None:
    nfc = keys.ActionKey(Effect.EDOCS_ATTACH, "job:S900000001|note:CAFÉ", "MBX", "none")
    nfd = keys.ActionKey(Effect.EDOCS_ATTACH, "job:S900000001|note:CAFE\u0301", "MBX", "none")
    assert nfc.key_hash() == nfd.key_hash() and nfc == nfd
    assert keys.canonical_tuple(("CAFE\u0301",)) == keys.canonical_tuple(("CAFÉ",))


def test_g_c12_a_corrupt_stored_tuple_is_a_domain_error() -> None:
    blob = (4).to_bytes(4, "big") + bytes([0xFF, 0xFE, 0xFD, 0xFC])
    with pytest.raises(DomainError) as exc:
        keys.decode_tuple(blob)
    assert exc.value.code == "key.encoding"
    key = keys.ActionKey(Effect.LIST_CREATE, "workitem:6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f", "MBX", "none")
    errors = keys.check_stored(key, key.key_hash(), base64.b64encode(blob).decode(), key.label())
    assert errors and all(isinstance(e, str) for e in errors)


def test_g_c01_a_shared_container_also_stops_a_suggestion_it_does_not_include(shared_index: ReadModelIndex) -> None:
    third = next(j for j in sorted(shared_index.jobs) if j not in (JOB, OTHER))
    rs = refs(shared_index, (f"RE: {third}", Location.SUBJECT), (f"container {CONTAINER}", Location.NEW))
    d = decide(shared_index, rs)
    assert (d.job_resolution, d.review_reason, d.job_suggested) == (JobResolution.AMBIGUOUS, ReviewReason.SEVERAL_MATCHES, None)


def test_a_transition_outside_the_table_is_refused(examples: dict[str, Any]) -> None:
    bad = copy.deepcopy(examples["workitem.v1"])
    bad["history"].append({"at": "2026-11-30T15:00:00-06:00", "from": "new", "to": "done", "fact": "magic"})
    assert any("new->done not allowed" in e for e in validators.workitem_domain(bad))


def test_a_smaller_client_never_gets_faster_deadlines(template: dict[str, Any]) -> None:
    bad = copy.deepcopy(template)
    bad["waiting"]["tier_shift"] = {"A": 0, "B": 0, "C": 0, "D": 0, "E": -1}
    assert "a smaller client gets faster deadlines than a larger one" in validators.template_domain(bad)
