"""Every acceptance case names a reference test that exists, and the working files match their fixtures."""

from __future__ import annotations

import ast
import json

import pytest
from conftest import FIXTURES, HERE, PACKAGE

from eoh.acceptance import read

ROOT = HERE.parent
ROWS = read(FIXTURES / "Acceptance_Matrix.csv")


def _functions(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["Case"])
def test_each_case_points_to_an_existing_reference_test(row):
    node = row["Reference test"]
    file_part, _, function = node.partition("::")
    path = ROOT / file_part
    assert path.exists(), node
    assert function in _functions(path), node


def test_every_gate_case_of_the_design_is_in_the_matrix():
    cases = {r["Case"] for r in ROWS}
    expected = {f"A0-1.{n}" for n in range(1, 9)} | {f"A0-2.{n}" for n in range(1, 9)} | {f"R{n:02d}" for n in range(1, 11)}
    assert cases == expected


@pytest.mark.parametrize("name", ["Acceptance_Matrix.csv"])
def test_the_package_copy_of_each_working_file_matches_the_fixture(name):
    copy = PACKAGE / "05_Working_Files" / name
    if not copy.exists():
        pytest.skip("code used outside the package folder")
    assert copy.read_bytes() == (FIXTURES / name).read_bytes()


def test_the_dcsa_fixture_file_is_valid_json():
    data = json.loads((ROOT / "fixtures" / "dcsa_tnt_220_model_events.json").read_text(encoding="utf-8"))
    assert len(data) == 15


def _working_file_references():
    folder = PACKAGE / "05_Working_Files"
    if not folder.exists():
        return []
    import csv

    refs = []
    for path in sorted(folder.glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if "Reference test" not in (reader.fieldnames or []):
                continue
            refs += [(path.name, row["Reference test"]) for row in reader if row["Reference test"].strip()]
    return refs


@pytest.mark.parametrize("source, node", _working_file_references() or [("none", "")], ids=lambda x: str(x))
def test_every_reference_test_named_in_a_working_file_exists(source, node):
    if source == "none":
        pytest.skip("code used outside the package folder")
    file_part, _, function = node.partition("::")
    path = ROOT / file_part
    assert path.exists() and function in _functions(path), f"{source}: {node}"
