"""Record classes and labels, and the archive rule across configuration and template (Design 2B.6, 4.1, 4.2)."""

import copy
import datetime as dt
from typing import Any

import pytest
import yaml
from filing_support import MATRIX, ROOT, TEMPLATE

from emh.filing.matrix import Basis, DataType
from emh.filing.retention import archive_errors, folders, migration_count, retention

CONFIG: dict[str, Any] = yaml.safe_load((ROOT / "config" / "examples" / "pilot-hou01.yaml").read_text())


def test_every_data_type_has_a_record_class_and_compliance_sets_its_length() -> None:
    shipment = retention(MATRIX, DataType.SHIPMENT_CORRESPONDENCE)
    assert (shipment.record_class, shipment.label, shipment.basis, shipment.proposed_years) == (
        "shipment_correspondence",
        "Shipment record",
        Basis.RECORD_CLASS,
        None,
    )
    assert retention(MATRIX, DataType.CUSTOMS_RECORDS).basis is Basis.CBP_CLASS
    assert retention(MATRIX, DataType.SCORECARDS).proposed_years == 3
    assert retention(MATRIX, DataType.PST_ORIGINALS).legal_hold == "originals_held_in_place"
    assert retention(MATRIX, DataType.NOISE).label is None


def test_the_model_pilot_keeps_the_archive_rule() -> None:
    assert CONFIG["edocs_write"] is False and archive_errors(CONFIG, TEMPLATE) == []


def tagged(folder: str, kind: str) -> dict[str, Any]:
    t = copy.deepcopy(TEMPLATE)
    t["archive"]["exceptions"] = {folder: kind}
    return t


@pytest.mark.parametrize("folder", ["10 Clients", "21 Open", "2 Shipments", "91 Duplicates and noise"])
def test_no_short_tag_on_a_managed_folder_while_edocs_writes_are_off(folder: str) -> None:
    assert archive_errors(CONFIG, tagged(folder, "personal_1_year_move")) == [
        f"{folder}: a 365-day archive tag while eDocs writes are off"
    ]
    assert archive_errors(dict(CONFIG, edocs_write=True), tagged(folder, "personal_1_year_move")) == []


def test_the_person_s_own_folder_and_longer_tags_are_theirs() -> None:
    assert archive_errors(CONFIG, tagged("99 Personal", "personal_1_year_move")) == []
    assert archive_errors(CONFIG, tagged("99 Personal", "personal_tag_user_choice")) == []
    assert archive_errors(CONFIG, tagged("10 Clients", "personal_5_year_move")) == []
    assert archive_errors(CONFIG, tagged("10 Clients", "personal_never_move")) == []


def test_g_f46_a_tag_the_person_chooses_is_refused_on_a_managed_folder() -> None:
    assert archive_errors(CONFIG, tagged("2 Shipments", "personal_tag_user_choice")) == [
        "2 Shipments: a tag the person chooses may be shorter than 730 days while eDocs writes are off"
    ]
    assert archive_errors(dict(CONFIG, edocs_write=True), tagged("2 Shipments", "personal_tag_user_choice")) == []


def test_g_f46_an_exception_names_one_folder_of_the_template() -> None:
    assert archive_errors(CONFIG, tagged("2 Shipmentz", "personal_never_move")) == [
        "2 Shipmentz: an exception names no folder of the template"
    ]
    twice = tagged("99 Personal", "personal_tag_user_choice")
    twice["client_folder"]["children"][1]["name"] = "99 Personal"  # a managed child renamed like the person's area
    assert archive_errors(CONFIG, twice) == ["99 Personal: an exception names two folders of the template"]
    found = folders(TEMPLATE)
    assert found["2 Shipments"] == [("template:ocean-import-clerk|client:*|purpose:shipments", True)]
    assert found["91 Duplicates and noise"] == [("template:ocean-import-clerk|area:90|purpose:noise", True)]
    assert found["99 Personal"] == [("unmanaged:99", False)]


def test_a_short_default_age_is_refused_even_past_the_contract() -> None:
    t = copy.deepcopy(TEMPLATE)
    t["archive"]["move_to_archive_after_days"]["until_edocs"] = 365
    assert archive_errors(dict(CONFIG, edocs_write=True), t) == ["default archive age 365 days is below 730"]


def test_a_shorter_age_is_a_counted_migration() -> None:
    today = dt.date(2026, 12, 7)
    received = [dt.datetime(2025, 12, 6, 12, tzinfo=dt.UTC), dt.datetime(2025, 12, 8, 12, tzinfo=dt.UTC)]
    received += [dt.datetime(2024, 1, 2, 12, tzinfo=dt.UTC)]
    assert migration_count(received, after_days=365, today=today) == 2  # older than a year, shown before it applies
    assert migration_count([], after_days=365, today=today) == 0
