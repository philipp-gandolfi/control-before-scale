"""One rule decides each gate, so the developer and the CargoWise administrator read the same result."""

from __future__ import annotations

import csv
import io

import pytest
from conftest import FIXTURES

from eoh.acceptance import COLUMNS, evaluate, main, read

MATRIX = FIXTURES / "Acceptance_Matrix.csv"


def _rows():
    return read(MATRIX)


def _passed(row, when="2026-12-15T16:00:00Z"):
    return dict(row, **{
        "Actual result": "as expected",
        "Test environment": "Kinward Freight test Enterprise HOU-TEST",
        "Observed at UTC": when,
        "Evidence reference": f"EVID-{row['Case']}",
        "Observer": "CargoWise administrator",
        "Status": "PASS",
    })


def test_the_delivered_matrix_is_well_formed_and_every_gate_is_open():
    report = evaluate(_rows())
    assert report.problems == []
    assert report.gates == {"A0": "OPEN", "G1": "OPEN"}


def test_a0_passes_when_every_must_pass_row_passes_and_the_optional_row_is_not_applicable():
    rows = []
    for row in _rows():
        if row["Gate"] == "A0":
            row = _passed(row) if row["Must pass"] == "Yes" else dict(row, Status="N/A")
        rows.append(row)
    report = evaluate(rows)
    assert report.problems == [] and report.gates["A0"] == "PASS" and report.gates["G1"] == "OPEN"


def test_one_must_pass_failure_fails_the_gate():
    rows = [_passed(r) if r["Gate"] == "A0" else r for r in _rows()]
    rows[0] = dict(rows[0], Status="FAIL", **{"Actual result": "second order created", "Evidence reference": "EVID-F1"})
    assert evaluate(rows).gates["A0"] == "FAIL"


@pytest.mark.parametrize(
    "change, problem",
    [
        ({"Test environment": "MODEL replay"}, "MODEL environment"),
        ({"Observed at UTC": "15.12.2026 16:00"}, "Observed at UTC"),
        ({"Evidence reference": ""}, "PASS needs Evidence reference"),
        ({"Observer": ""}, "PASS needs Observer"),
    ],
)
def test_a_pass_without_a_dated_observation_outside_the_model_is_a_problem(change, problem):
    rows = _rows()
    rows[0] = dict(_passed(rows[0]), **change)
    assert any(problem in p for p in evaluate(rows).problems)


@pytest.mark.parametrize(
    "change, problem",
    [
        ({"Status": "N/A"}, "cannot be N/A"),
        ({"Status": "DONE"}, "status must be"),
        ({"Case": "A0-9"}, "case ID"),
        ({"Gate": "G9"}, "gate must be"),
        ({"Must pass": "maybe"}, "Must pass"),
        ({"Status": "FAIL"}, "FAIL needs Actual result"),
    ],
)
def test_malformed_rows_are_reported(change, problem):
    rows = _rows()
    rows[0] = dict(rows[0], **change)
    assert any(problem in p for p in evaluate(rows).problems)


def test_a_duplicate_case_is_reported():
    rows = _rows()
    rows.append(dict(rows[0]))
    assert any("duplicate case" in p for p in evaluate(rows).problems)


def test_unexpected_columns_are_refused(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("Case,Status\nA0-1.1,OPEN\n", encoding="utf-8")
    with pytest.raises(ValueError):
        read(path)


def test_the_command_reports_gates_and_exit_codes(tmp_path, capsys):
    assert main([str(MATRIX)]) == 0
    assert "A0: OPEN" in capsys.readouterr().out
    rows = _rows()
    rows[0] = dict(rows[0], Status="DONE")
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    bad = tmp_path / "matrix.csv"
    bad.write_text(buffer.getvalue(), encoding="utf-8-sig")
    assert main([str(bad)]) == 2
    assert main([]) == 2
