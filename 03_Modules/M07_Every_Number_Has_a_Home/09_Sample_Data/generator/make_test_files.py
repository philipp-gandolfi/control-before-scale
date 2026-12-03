#!/usr/bin/env python3
"""
Every Number Has a Home - test files built to fail (Beta edition)

Creates one folder per import test under test_files/. Each folder holds the
files to copy into the Inbox, and expected_results/import_tests.csv states
the expected status and message code. Run these tests after the regular
MODEL sequence (inbox_sequence) has been imported.

Usage:
    python3 make_test_files.py --data ./model_data
"""
from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path

SCOPE = "PILOTUSMODEL"
BASE_E01 = f"CW_Shipments_{SCOPE}_ASOF_20261105T120000Z.csv"
BASE_E02 = f"CW_Finance_{SCOPE}_P202610_ASOF_20261105T121500Z.csv"
BASE_CTRL_E01 = f"CW_ExportControls_{SCOPE}_ASOF_20261105T120000Z.csv"
BASE_CTRL_E02 = f"CW_ExportControls_{SCOPE}_ASOF_20261105T121500Z.csv"


def read(path: Path):
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    return rows[0], rows[1:]


def write(path: Path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\r\n")
        w.writerow(header)
        w.writerows(rows)


def control(inbox: Path, base_ctrl: str, fname: str, stamp: str, rows_count: int, overrides=None):
    header, rows = read(inbox / base_ctrl)
    r = dict(zip(header, rows[0]))
    iso = f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}Z"
    r.update({"ExportSetID": "TEST-" + stamp, "ExpectedFileName": fname, "SourceAsOfUTC": iso,
              "ExportedAtUTC": iso, "ExpectedRows": str(rows_count)})
    if overrides:
        r.update(overrides)
    return header, [[r[h] for h in header]]


def e01_totals(header, rows):
    i_teu, i_kg = header.index("AllocatedFCLTEU"), header.index("AirChargeableKg")
    return {"ControlHouseCount": str(len(rows)),
            "ControlFCLTEU": str(sum(int(r[i_teu] or 0) for r in rows)),
            "ControlAirKg": str(sum(int(r[i_kg] or 0) for r in rows))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="model_data")
    args = ap.parse_args()
    data = Path(args.data)
    inbox = data / "inbox_sequence"
    out = data / "test_files"
    if out.exists():
        shutil.rmtree(out)
    exp_dir = data / "expected_results"
    exp_dir.mkdir(parents=True, exist_ok=True)
    h1, r1 = read(inbox / BASE_E01)
    h2, r2 = read(inbox / BASE_E02)
    tests = []

    def add(test_id, slug, files, status, code, detail, proves, pre="Regular sequence imported"):
        folder = out / f"{test_id}_{slug}"
        for name, header, rows in files:
            write(folder / name, header, rows)
        tests.append({"TestID": test_id, "Folder": folder.name, "Precondition": pre,
                      "FilesToCopy": "; ".join(f[0] for f in files), "ExpectedStatus": status,
                      "ExpectedCode": code, "ExpectedDetail": detail, "WhatItProves": proves})

    def e01_set(stamp, header, rows, overrides=None):
        name = f"CW_Shipments_{SCOPE}_ASOF_{stamp}.csv"
        ov = e01_totals(header if "AllocatedFCLTEU" in header else h1, rows if "AllocatedFCLTEU" in header else r1)
        if overrides:
            ov.update(overrides)
        ch, cr = control(inbox, BASE_CTRL_E01, name, stamp, len(rows), ov)
        return name, [(name, header, rows), (f"CW_ExportControls_{SCOPE}_ASOF_{stamp}.csv", ch, cr)]

    # T01 file name not recognized
    add("T01", "IMP-001_name_not_recognized",
        [("Shipments_PILOTUSMODEL_20261106.csv", h1, r1)],
        "Rejected", "IMP-001", "File name does not follow the contract",
        "Only files that follow the naming contract are read.")

    # T02 no control file lists the file
    name = f"CW_Shipments_{SCOPE}_ASOF_20261106T120200Z.csv"
    add("T02", "IMP-002_no_control_file", [(name, h1, r1)],
        "Rejected", "IMP-002", "No control file lists this file",
        "A file without its control file is not imported.")

    # T03 header does not match
    h_bad = ["ATD" if c == "ATDLocalDate" else c for c in h1]
    _, files = e01_set("20261106T120300Z", h_bad, r1, e01_totals(h1, r1))
    add("T03", "IMP-003_columns_do_not_match", files, "Rejected", "IMP-003",
        "Column 12 is 'ATD'; the contract expects 'ATDLocalDate'",
        "A changed report layout is caught before any value is read.")

    # T04 fewer rows than the control file states
    rows = r1[:-5]
    name, files = e01_set("20261106T120400Z", h1, rows, e01_totals(h1, r1))
    files[1] = (files[1][0], files[1][1], [[v if h != "ExpectedRows" else str(len(r1)) for h, v in zip(files[1][1], files[1][2][0])]])
    add("T04", "IMP-004_row_count_differs", files, "Rejected", "IMP-004",
        f"Control file expects {len(r1)} rows; the file has {len(rows)}",
        "A truncated export is never accepted.")

    # T05 control total differs (finance)
    name = f"CW_Finance_{SCOPE}_P202610_ASOF_20261106T120500Z.csv"
    rev = sum(float(r[h2.index("AmountReport")]) for r in r2 if r[h2.index("LineClass")] == "Revenue")
    ch, cr = control(inbox, BASE_CTRL_E02, name, "20261106T120500Z", len(r2),
                     {"ControlRevenueUSD": f"{rev + 100:.2f}"})
    add("T05", "IMP-005_control_total_differs",
        [(name, h2, r2), (f"CW_ExportControls_{SCOPE}_ASOF_20261106T120500Z.csv", ch, cr)],
        "Rejected", "IMP-005", f"ControlRevenueUSD {rev + 100:,.2f} vs file {rev:,.2f}",
        "Finance totals must agree with the control file to the cent.")

    # T06 invalid date
    rows = [list(r) for r in r1]
    rows[6][h1.index("ATDLocalDate")] = "2026-02-30"
    _, files = e01_set("20261106T120600Z", h1, rows)
    add("T06", "IMP-006_invalid_date", files, "Rejected", "IMP-006",
        "Row 7, column ATDLocalDate: 2026-02-30 is not a calendar date",
        "Impossible dates are rejected, not rolled into the next month.")

    # T07 invalid number (thousands separator)
    rows = [list(r) for r in r2]
    rows[11][h2.index("AmountReport")] = "1,234.50"
    name = f"CW_Finance_{SCOPE}_P202610_ASOF_20261106T120700Z.csv"
    ch, cr = control(inbox, BASE_CTRL_E02, name, "20261106T120700Z", len(rows))
    add("T07", "IMP-007_invalid_number",
        [(name, h2, rows), (f"CW_ExportControls_{SCOPE}_ASOF_20261106T120700Z.csv", ch, cr)],
        "Rejected", "IMP-007", "Row 12, column AmountReport: 1,234.50 has a thousands separator",
        "Numbers are never repaired silently.")

    # T08 required value missing
    rows = [list(r) for r in r1]
    rows[2][h1.index("ShipmentID")] = ""
    _, files = e01_set("20261106T120800Z", h1, rows)
    add("T08", "IMP-008_required_value_missing", files, "Rejected", "IMP-008",
        "Row 3, column ShipmentID is empty", "A row without its key is rejected.")

    # T09 duplicate key
    rows = [list(r) for r in r1]
    rows.insert(10, list(rows[9]))
    _, files = e01_set("20261106T120900Z", h1, rows)
    add("T09", "IMP-009_duplicate_key", files, "Rejected", "IMP-009",
        f"Row 11 repeats ShipmentID {rows[9][h1.index('ShipmentID')]} from row 10",
        "A key appears once per file.")

    # T10 same content as an accepted file
    hc, rc = read(inbox / BASE_CTRL_E01)
    add("T10", "IMP-010_already_imported", [(BASE_E01, h1, r1), (BASE_CTRL_E01, hc, rc)],
        "Skipped", "IMP-010", "Same content as the file accepted for Nov. 5, 2026",
        "A file delivered twice is recognized and skipped.")

    # T11 older than the latest accepted file
    _, files = e01_set("20261031T110000Z", h1, r1)
    add("T11", "IMP-011_older_than_accepted", files, "Rejected", "IMP-011",
        "As of Oct. 31, 2026; the latest accepted shipments file is as of Nov. 5, 2026",
        "A late, older file cannot overwrite newer data.")

    # T12 data class does not match
    _, files = e01_set("20261106T121200Z", h1, r1, {"DataClass": "LIVE"})
    add("T12", "IMP-012_data_class_mismatch", files, "Rejected", "IMP-012",
        "Control file says LIVE; the data file is MODEL",
        "MODEL and LIVE data never mix.")

    with (exp_dir / "import_tests.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(tests[0].keys()), lineterminator="\r\n")
        w.writeheader()
        w.writerows(tests)
    print(f"{len(tests)} import tests written to {out}")


if __name__ == "__main__":
    main()
