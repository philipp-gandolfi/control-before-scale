"""The filing matrix (Design 4.1) as data: nine fields per data type, every class once, no duration but a proposal."""

import copy
import json
from typing import Any

import pytest
import yaml
from filing_support import MATRIX, ROOT
from pydantic import ValidationError

from emh.domain.enums import MessageClass
from emh.filing.matrix import EDOCS_TYPES, NEVER_BY_RULE, DataType, FilingMatrix, Home

RAW: dict[str, Any] = yaml.safe_load((ROOT / "config" / "examples" / "filing-matrix.yaml").read_text())


def load(data: dict[str, Any]) -> FilingMatrix:
    return FilingMatrix.model_validate_json(json.dumps(data))


def changed(path: tuple[Any, ...], value: Any) -> dict[str, Any]:
    data = copy.deepcopy(RAW)
    node = data
    for step in path[:-1]:
        node = node[step]
    node[path[-1]] = value
    return data


def test_the_model_matrix_has_nine_fields_for_every_data_type() -> None:
    assert sorted(r.data_type for r in MATRIX.rows) == sorted(DataType)
    fields = {"data_type", "home", "key", "owner", "retention", "label", "legal_hold", "access", "evidence"}
    assert all(fields <= set(r.model_dump()) for r in MATRIX.rows)
    assert set(MATRIX.classes) == set(MessageClass)
    assert all(MATRIX.classes[c] == "none" for c in NEVER_BY_RULE)


def test_retention_names_a_class_and_only_a_proposal_names_years() -> None:
    years = {r.data_type: r.retention.proposed_years for r in MATRIX.rows if r.retention.proposed_years}
    assert years == {DataType.SCORECARDS: 3}  # the three years for compliance to sign (Design 4.1)
    with pytest.raises(ValidationError, match="only a proposal names years"):
        load(changed(("rows", 0, "retention"), {"basis": "record_class", "record_class": "x_y", "proposed_years": 5}))
    with pytest.raises(ValidationError, match="only a proposal names years"):
        load(changed(("rows", 8, "retention"), {"basis": "proposal", "record_class": "management_report"}))
    with pytest.raises(ValidationError):
        load(changed(("rows", 0, "retention", "days"), 730))  # no field for a duration exists


def test_a_row_homed_in_edocs_names_where_the_record_lives_until_then() -> None:
    with pytest.raises(ValidationError, match="until ENT2"):
        load(changed(("rows", 0, "home_until_edocs"), None))
    with pytest.raises(ValidationError, match="until ENT2"):
        load(changed(("rows", 3, "home_until_edocs"), "mailbox_folder"))  # quotes live in the mailbox already
    with pytest.raises(ValidationError, match="cannot live in eDocs"):
        load(changed(("rows", 0, "home_until_edocs"), "cargowise_edocs"))


def test_the_matrix_is_complete_and_leaves_to_a_person_what_a_rule_must_not_decide() -> None:
    twice = copy.deepcopy(RAW)
    twice["rows"].append(copy.deepcopy(twice["rows"][0]))
    with pytest.raises(ValidationError, match="exactly one row"):
        load(twice)
    missing = copy.deepcopy(RAW)
    del missing["classes"]["unclear"]
    with pytest.raises(ValidationError, match="every message class"):
        load(missing)
    with pytest.raises(ValidationError, match="never a rule"):
        load(changed(("classes", "noise_spam_phish"), "noise"))
    with pytest.raises(ValidationError, match="does not recognize"):
        load(changed(("documents", "bill_of_entry"), "shipment_documents"))


def test_data_types_of_messages_and_attachments() -> None:
    assert MATRIX.data_type(MessageClass.CARRIER_NOTICE, has_job=True, internal=False) is DataType.SHIPMENT_CORRESPONDENCE
    assert MATRIX.data_type(MessageClass.STATUS_INQUIRY, has_job=False, internal=True) is DataType.INTERNAL_MAIL
    assert MATRIX.data_type(MessageClass.STATUS_INQUIRY, has_job=True, internal=True) is DataType.SHIPMENT_CORRESPONDENCE
    assert MATRIX.data_type(MessageClass.QUOTE_OR_RATE_REQUEST, has_job=False, internal=True) is DataType.QUOTES
    assert MATRIX.data_type(MessageClass.UNCLEAR, has_job=True, internal=False) is None
    assert MATRIX.document_type("proof_of_delivery") is DataType.SHIPMENT_DOCUMENTS
    assert MATRIX.document_type("certificate_of_origin") is DataType.SHIPMENT_DOCUMENTS
    assert MATRIX.document_type("terminal_sheet") is DataType.SHIPMENT_DOCUMENTS  # EM03 F07
    assert MATRIX.document_type(None) is None and MATRIX.document_type("bill_of_entry") is None


def test_em16_a_remittance_and_a_customs_hold_are_not_what_they_seemed() -> None:
    assert MATRIX.data_type(MessageClass.PAYMENT_OR_REMITTANCE, has_job=True, internal=False) is None  # G-F47: finance
    hold = MATRIX.data_type(MessageClass.EXCEPTION_CUSTOMS_HOLD, has_job=True, internal=False)
    assert hold is DataType.SHIPMENT_CORRESPONDENCE  # G-F48: a customs record needs its entry number
    assert DataType.CUSTOMS_RECORDS not in set(MATRIX.classes.values()) | set(MATRIX.documents.values())


def test_the_home_today_is_the_mailbox_until_edocs_writes() -> None:
    assert MATRIX.home_now(DataType.SHIPMENT_CORRESPONDENCE, edocs_write=False) is Home.MAILBOX_FOLDER
    assert MATRIX.home_now(DataType.SHIPMENT_CORRESPONDENCE, edocs_write=True) is Home.CARGOWISE_EDOCS
    assert MATRIX.home_now(DataType.SCORECARDS, edocs_write=False) is Home.SHAREPOINT_LIBRARY
    assert {r.data_type for r in MATRIX.rows if r.home is Home.CARGOWISE_EDOCS} == EDOCS_TYPES
