"""Recognizers: ISO 6346, AWB, CargoWise job numbers, labeled and dictionary references, normalization."""

import hashlib
from pathlib import Path
from typing import Any

import pytest

from emh.domain.enums import CheckDigit, Location, RefKind
from emh.domain.errors import DomainError
from emh.domain.normalize import EXPECTED_UCD, UCD_VERSION, ConfusableTable, normalize_for_recognition
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs import awb, iso6346, labeled
from emh.domain.refs.cw_job import JobNumberFormat
from emh.domain.refs.recognize import Recognizer

FIXTURE_CONFUSABLES = Path(__file__).resolve().parents[1] / "fixtures" / "confusables_subset.txt"


# ---------------------------------------------------------------- ISO 6346


def test_letter_values_skip_multiples_of_eleven() -> None:
    v = iso6346.LETTER_VALUES
    assert (v["A"], v["B"], v["K"], v["L"], v["U"], v["V"], v["Z"]) == (10, 12, 21, 23, 32, 34, 38)
    assert all(x % 11 for x in v.values())
    assert len(set(v.values())) == 26


def test_em03_containers_pass(em03_readmodel: dict[str, Any]) -> None:
    """Reviewer A computed these independently for EM03; the two implementations agree on every one."""
    containers = [c for j in em03_readmodel["jobs"] for c in j["containers"]]
    assert containers
    assert all(iso6346.validate(c) is CheckDigit.PASSED for c in containers)


def test_iso6346_refusals() -> None:
    assert iso6346.validate("ZXQU3805277") is CheckDigit.PASSED
    assert iso6346.validate("ZXQU3805278") is CheckDigit.FAILED
    assert iso6346.validate("ZXQX3805277") is CheckDigit.FAILED  # category must be U, J or Z
    assert iso6346.validate("zxqu3805277") is CheckDigit.FAILED
    assert iso6346.validate("ZXQU380527\uff17") is CheckDigit.FAILED  # a fullwidth digit is not ASCII
    with pytest.raises(ValueError, match="4 letters"):
        iso6346.check_digit("ZXQ3805277")


def test_iso6346_remainder_ten_is_written_as_zero() -> None:
    # search a serial whose weighted sum is 10 modulo 11; its check digit is 0
    for serial in range(1_000_000):
        first = f"ZXQU{serial:06d}"
        total = sum((iso6346.LETTER_VALUES[c] if c.isalpha() else int(c)) << i for i, c in enumerate(first))
        if total % 11 == 10:
            assert iso6346.check_digit(first) == 0
            assert iso6346.validate(first + "0") is CheckDigit.PASSED
            return
    pytest.fail("no serial with remainder 10")


# ---------------------------------------------------------------- AWB


def test_awb() -> None:
    assert awb.check_digit("7103979") == 7103979 % 7
    assert awb.validate("000-71039791") is CheckDigit.PASSED
    assert awb.validate("000-71039792") is CheckDigit.FAILED
    assert awb.validate("000-71039798") is CheckDigit.FAILED  # 8 is never a valid check digit
    assert awb.find("AWB 000-71039791 and 000 71041526, not 00071043") == ["000-71039791", "000-71041526"]
    with pytest.raises(ValueError, match="seven"):
        awb.check_digit("123")


# ---------------------------------------------------------------- CargoWise job numbers


def test_job_number_format_is_data() -> None:
    model = JobNumberFormat()
    assert model.find("re S900000010, also XS900000011 and S9000000123") == ["S900000010"]
    assert model.matches("S900000010")
    assert not model.matches("S90000001\uff10")  # fullwidth zero
    houston = JobNumberFormat(pattern=r"SHOU[0-9]{6}")  # a W6 answer would change only this pattern
    assert houston.find("job SHOU123456") == ["SHOU123456"]


# ---------------------------------------------------------------- labeled references


def test_labels_in_three_languages() -> None:
    found = labeled.LabelSet().find("PO 4500-12, Orden de compra: OC-778, bon de commande BC/99A, invoice no. IVM-7801")
    assert (RefKind.PO, "450012") in found
    assert (RefKind.PO, "OC778") in found
    assert (RefKind.PO, "BC99A") in found
    assert (RefKind.INVOICE, "IVM7801") in found
    assert labeled.LabelSet().find("PO Box 123 Houston") == []  # "BOX" has no digit, and 123 has no label
    assert not labeled.LabelSet().find("PO BOX")


def test_dictionary_recognition_needs_the_read_model(index: ReadModelIndex) -> None:
    text = "Please confirm PO-M-8401 and HBL-HOU-26-5401."
    without = Recognizer().recognize(text, Location.NEW)
    with_index = Recognizer(index=index).recognize(text, Location.NEW)
    assert not any(c.kind is RefKind.PO for c in without)  # PO-M-8401 has no label form: only the index knows it
    assert {(c.kind, c.value_norm) for c in without if c.kind is RefKind.HBL} == {(RefKind.HBL, "HOU265401")}
    kinds = {(c.kind, c.value_norm) for c in with_index}
    assert (RefKind.PO, "POM8401") in kinds
    assert (RefKind.HBL, "HOU265401") in kinds  # one canonical form on both sides (EM11 G-E06)


# ---------------------------------------------------------------- normalization


def test_unicode_profile_is_recorded() -> None:
    assert UCD_VERSION == EXPECTED_UCD == "15.1.0"


def test_normalization_flags() -> None:
    plain = normalize_for_recognition("S900000010")
    assert not plain.folded
    zwsp = normalize_for_recognition("S9000\u200b00010")
    assert zwsp.text == "S900000010"
    assert zwsp.folded and zwsp.removed_invisible
    wide = normalize_for_recognition("S90000001\uff10")
    assert wide.text == "S900000010"
    assert wide.folded and not wide.removed_invisible
    assert normalize_for_recognition("S90000\u037800010").unassigned  # U+0378 is unassigned in Unicode 15.1.0


def test_confusables_table_from_pinned_file() -> None:
    digest = hashlib.sha256(FIXTURE_CONFUSABLES.read_bytes()).hexdigest()
    table = ConfusableTable.from_file(FIXTURE_CONFUSABLES, digest, "fixture")
    assert table.mapping["\u0405"] == "S"  # Cyrillic DZE looks like S
    assert table.skeleton("\u0405") == "S"
    n = normalize_for_recognition("\u0405900000010", table)
    assert n.text == "S900000010"
    assert n.confusable and n.folded
    with pytest.raises(DomainError) as exc:
        ConfusableTable.from_file(FIXTURE_CONFUSABLES, "0" * 64, "fixture")
    assert exc.value.code == "confusables.pin"
    with pytest.raises(DomainError):
        ConfusableTable.from_lines(["0041 0042 ; 0041 ; MA"], "fixture")  # a source is one code point
    with pytest.raises(DomainError):
        ConfusableTable.from_lines(["zz ; 0041 ; MA"], "fixture")


# ---------------------------------------------------------------- recognition passes


def test_exact_and_folded_candidates() -> None:
    table = ConfusableTable.from_lines(FIXTURE_CONFUSABLES.read_text().splitlines(), "fixture")
    r = Recognizer(confusables=table)
    exact = r.recognize("Status of S900000010 please", Location.NEW)
    assert [(c.kind, c.value_norm, c.folded) for c in exact] == [(RefKind.CW_JOB, "S900000010", False)]
    hidden = r.recognize("Status of S9000\u200b00011 please", Location.NEW)
    assert [(c.value_norm, c.folded) for c in hidden] == [("S900000011", True)]
    homoglyph = r.recognize("Status of \u0405900000012", Location.NEW)
    assert [(c.value_norm, c.folded) for c in homoglyph] == [("S900000012", True)]
    unknown_glyph = Recognizer().recognize("Status of \u0405900000012", Location.NEW)
    assert unknown_glyph == []  # without the table: no candidate, so no link either
    both = r.recognize("ZXQU3805277 and ZXQU380527\u200b7", Location.NEW)
    assert [(c.value_norm, c.folded) for c in both] == [("ZXQU3805277", False)]  # exact occurrence wins
