"""The findings of review EM11 (Reviewer B, C1 v2) and Reviewer C's C-02, one test or more per finding, on MODEL data only."""

import copy
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from emh import contracts
from emh.domain import keys, linking, model, validators
from emh.domain.enums import Effect, JobResolution, Location, RefKind, ReviewReason, Trust
from emh.domain.errors import DomainError
from emh.domain.normalize import CONFUSABLES_SHA256, ConfusableTable, normalize_for_recognition
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs import labeled
from emh.domain.refs.labeled import LabelSet
from emh.domain.refs.recognize import Recognizer

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "data/unicode/18.0.0/confusables.txt"
JOB, OTHER, CONTAINER = "S900000001", "S900000002", "ZXQU3805277"
WI_A, WI_B = "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f", "9f1d3b2a-1c0d-4e8f-8f1c-2d0e7a524c8e"


def _rejected(contract: str, obj: dict[str, Any]) -> None:
    assert contracts.check(contract, obj) != []
    with pytest.raises(ValidationError):
        model.parse(contract, obj)


def _accepted(contract: str, obj: dict[str, Any]) -> None:
    assert contracts.check(contract, obj) == []
    model.parse(contract, obj)


def decide(index: ReadModelIndex, rs: list[linking.Reference]) -> linking.LinkDecision:
    return linking.decide(rs, index=index, thread_parent_job=None, trust=Trust.PASSED, high_risk=False, sender_org=None)


@pytest.fixture
def shared_index(em03_readmodel: dict[str, Any]) -> ReadModelIndex:
    data = copy.deepcopy(em03_readmodel)
    other = next(j for j in data["jobs"] if j["job_number"] == OTHER)
    other["containers"] = [*other.get("containers", []), CONTAINER]
    other["status"] = "open"
    return ReadModelIndex.build(data)


@pytest.fixture(scope="module")
def table() -> ConfusableTable:
    return ConfusableTable.pinned(TABLE)


# ---------------------------------------------------------------- G-E01


def test_g_e01_a_shared_container_must_list_the_linked_job(examples: dict[str, Any]) -> None:
    lcl = examples["workitem.v1#shared_container"]
    _accepted("workitem.v1", lcl)
    assert lcl["job"] in lcl["references"][1]["matched_jobs"]
    dishonest = copy.deepcopy(lcl)
    dishonest["references"][1]["matched_jobs"] = ["S900000001", "S900000002", "S900000003"]
    _rejected("workitem.v1", dishonest)
    short = copy.deepcopy(lcl)
    short["references"][1]["matched_jobs"] = [lcl["job"], "S900000011"]
    _rejected("workitem.v1", short)
    flag = copy.deepcopy(lcl)
    del flag["references"][1]["matched_jobs"]
    flag["references"][1]["matches_include_job"] = True
    _rejected("workitem.v1", flag)


def test_g_e01_the_runtime_lists_what_it_matched(shared_index: ReadModelIndex) -> None:
    rec = Recognizer(index=shared_index)
    rs = [linking.resolve(c, shared_index) for c in rec.recognize(f"Please update {JOB}, container {CONTAINER}", Location.NEW)]
    d = decide(shared_index, rs)
    assert (d.job_resolution, d.job) == (JobResolution.RESOLVED, JOB)
    stored = next(r for r in rs if r.kind is RefKind.CONTAINER).as_contract()
    assert stored["matched_jobs"] == sorted([JOB, OTHER]) and stored["readmodel_matches"] == 2
    single = next(r for r in rs if r.kind is RefKind.CW_JOB).as_contract()
    assert "matched_jobs" not in single


# ---------------------------------------------------------------- G-E02


def test_g_e02_a_job_number_resolves_only_to_itself(examples: dict[str, Any]) -> None:
    w = examples["workitem.v1"]
    _accepted("workitem.v1", w)
    swapped = copy.deepcopy(w)
    swapped["references"][0]["value_norm"] = "S900000099"
    _rejected("workitem.v1", swapped)


# ---------------------------------------------------------------- G-E03, U10


def test_g_e03_a_child_folder_is_keyed_by_its_purpose() -> None:
    po = keys.template_folder_id("ocean-import-clerk", client="CUS-KEL", purpose="po")
    billing = keys.template_folder_id("ocean-import-clerk", client="CUS-KEL", purpose="billing")
    assert po != billing
    assert po == "template:ocean-import-clerk|client:CUS-KEL|purpose:po"
    with pytest.raises(DomainError, match=r"bid\.purpose"):
        keys.template_folder_id("ocean-import-clerk", client="CUS-KEL", purpose="1 PO")


def test_u10_no_key_reaches_area_99() -> None:
    with pytest.raises(DomainError, match=r"bid\.area"):
        keys.template_folder_id("ocean-import-clerk", area="99")
    assert keys.template_folder_id("ocean-import-clerk", area="90") == "template:ocean-import-clerk|area:90"


def test_g_e03_the_template_names_each_purpose_once(template: dict[str, Any]) -> None:
    assert validators.template_domain(template) == []
    assert [c["purpose"] for c in template["client_folder"]["children"]] == ["po", "shipments", "pod", "billing"]
    twice = copy.deepcopy(template)
    twice["client_folder"]["children"][1]["purpose"] = "po"
    assert any("unique" in e for e in validators.template_domain(twice))
    private = copy.deepcopy(template)
    private["areas"][-1]["children"] = [{"name": "91 Private", "purpose": "private"}]
    assert any("unmanaged" in e for e in validators.template_domain(private))


def test_g_e03_an_upgrade_renames_folders_but_never_a_category(template: dict[str, Any]) -> None:
    v3 = copy.deepcopy(template)
    v3["version"] = template["version"] + 1
    v3["client_folder"]["children"][0]["name"] = "1 Orders"  # a rename keeps the purpose and the key
    assert validators.template_upgrade_errors(template, v3) == []
    renamed = copy.deepcopy(v3)
    renamed["categories"][0]["name"] = "W1 Waiting one day"
    assert any("cannot be renamed" in e for e in validators.template_upgrade_errors(template, renamed))
    assert validators.template_upgrade_errors(template, copy.deepcopy(template)) == ["an upgrade raises the version"]
    other = copy.deepcopy(v3)
    other["template"] = "air-export-clerk"
    assert validators.template_upgrade_errors(template, other) == ["an upgrade keeps the template name"]


# ---------------------------------------------------------------- G-E04, U9


def test_g_e04_two_work_items_on_one_job_never_share_a_post_key() -> None:
    a = keys.ActionKey(Effect.TEAMS_POST, keys.teams_post_id(WI_A, 1), "TEAMS-HOU01", "none")
    b = keys.ActionKey(Effect.TEAMS_POST, keys.teams_post_id(WI_B, 1), "TEAMS-HOU01", "none")
    assert a.key_hash() != b.key_hash()


# ---------------------------------------------------------------- G-E05


def test_g_e05_the_phone_edge_needs_the_phone_closure(examples: dict[str, Any]) -> None:
    phone = examples["workitem.v1#phone"]
    _accepted("workitem.v1", phone)
    other = copy.deepcopy(phone)
    other["closure"]["method"] = "readmodel_cleared"
    _rejected("workitem.v1", other)


# ---------------------------------------------------------------- G-E06


def test_g_e06_a_bill_is_found_with_or_without_its_label(index: ReadModelIndex) -> None:
    labels = LabelSet()
    assert labels.find("See HBL HOU-26-5401 today") == [(RefKind.HBL, "HOU265401")]
    assert labels.find("See HBL-HOU-26-5401 today") == [(RefKind.HBL, "HOU265401")]
    assert labels.find("PO 4500-12") == [(RefKind.PO, "450012")]
    assert labels.find("HBL-related question for 2026") == []
    assert labeled.canonical(RefKind.HBL, "HBL-HOU-26-5401") == labeled.canonical(RefKind.HBL, "HOU-26-5401") == "HOU265401"
    assert labeled.canonical(RefKind.PO, "PO-M-8401") == "POM8401"  # only bills lose their label
    for text in ("See HBL HOU-26-5401 for S900000001", "See HBL-HOU-26-5401 for S900000001"):
        rs = [linking.resolve(c, index) for c in Recognizer(index=index).recognize(text, Location.NEW)]
        hbl = next(r for r in rs if r.kind is RefKind.HBL)
        assert (hbl.readmodel_matches, hbl.resolved_job) == (1, JOB)  # the real bill, not an invented token


# ---------------------------------------------------------------- G-E07


def test_g_e07_one_ceiling_for_reminder_days(bc: Any) -> None:
    def action(day: int) -> dict[str, Any]:
        out: dict[str, Any] = bc.make_action(
            "quote.remind", f"quote:Q100|reminder:{day}", "OCEAN-IMPORT-HOU01", "none", status="shadow", mode="shadow"
        )
        return out

    assert contracts.check("action.v1", action(364)) == []
    assert contracts.check("action.v1", action(365)) != []
    assert keys.quote_reminder_id("Q100", 364) == "quote:Q100|reminder:364"
    with pytest.raises(DomainError, match=r"bid\.reminder_day"):
        keys.quote_reminder_id("Q100", 365)


# ---------------------------------------------------------------- C-02, U6, O5: the pinned Unicode 18.0.0 table


def test_o5_the_pinned_table_loads_and_a_changed_file_is_refused(table: ConfusableTable, tmp_path: Path) -> None:
    assert (table.unicode_version, table.sha256, len(table.mapping)) == ("18.0.0", CONFUSABLES_SHA256, 6712)
    changed = tmp_path / "confusables.txt"
    changed.write_bytes(TABLE.read_bytes().replace(b"# Version: 18.0.0", b"# Version: 18.0.1", 1))
    with pytest.raises(DomainError, match=r"confusables\.pin"):
        ConfusableTable.pinned(changed)


def test_c02_ascii_references_stay_as_written(table: ConfusableTable) -> None:
    assert table.mapping["0"] == "O" and table.mapping["1"] == "l"  # why recognition maps only outside ASCII
    text = "Status of S900000417, container MAEU1234567, HBL-HOU-26-5401, PO 4500-12"
    norm = normalize_for_recognition(text, table)
    assert (norm.text, norm.folded, norm.confusable) == (text, False, False)


def test_c02_a_lookalike_job_number_goes_to_review(table: ConfusableTable, index: ReadModelIndex) -> None:
    rec = Recognizer(index=index, confusables=table)
    clean = [linking.resolve(c, index) for c in rec.recognize(f"Where is {JOB}?", Location.NEW)]
    d = decide(index, clean)
    assert (d.job_resolution, d.job) == (JobResolution.RESOLVED, JOB)
    dze = JOB.replace("S", "\u0405", 1)  # CYRILLIC CAPITAL LETTER DZE for the S: folds into a real job number
    folded = [linking.resolve(c, index) for c in rec.recognize(f"Where is {dze}?", Location.NEW)]
    d = decide(index, folded)
    assert (d.job_resolution, d.job, d.review_reason) == (JobResolution.NONE, None, ReviewReason.FOLDED_REFERENCE)
    assert d.job_suggested is None
    omicron = JOB.replace("0", "\u039f", 2)  # GREEK OMICRON for zeros folds into letters: no job number, no link
    d = decide(index, [linking.resolve(c, index) for c in rec.recognize(f"Where is {omicron}?", Location.NEW)])
    assert (d.job_resolution, d.job) == (JobResolution.NONE, None)


def test_u6_recognition_is_idempotent_on_every_table_entry(table: ConfusableTable) -> None:
    for ch in table.mapping:
        once = normalize_for_recognition(ch, table)
        assert normalize_for_recognition(once.text, table).text == once.text, hex(ord(ch))


def test_u6_the_case_folded_skeleton_is_for_domains(table: ConfusableTable) -> None:
    assert table.skeleton("kinward-0nline").casefold() == table.skeleton("kinward-online").casefold()
    assert normalize_for_recognition("kinward-0nline", table).text == "kinward-0nline"  # recognition leaves it alone
