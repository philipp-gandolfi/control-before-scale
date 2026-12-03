"""Check a filled acceptance matrix and state each gate's result by one rule.

    python -m eoh.acceptance ../05_Working_Files/Acceptance_Matrix.csv

A gate passes when every must-pass row of that gate is PASS with a dated observation and an
evidence reference. One must-pass FAIL fails the gate. Anything else leaves it OPEN. A row
observed in a MODEL environment never passes. Exit code 2 means the file itself has problems.
"""

from __future__ import annotations

import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

COLUMNS = [
    "Case",
    "Gate",
    "Must pass",
    "Owner",
    "Test action",
    "Pass evidence",
    "Reference test",
    "Actual result",
    "Test environment",
    "Observed at UTC",
    "Evidence reference",
    "Observer",
    "Status",
]
_UTC = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
_CASE = re.compile(r"^(A0-[12]\.[0-9]+|R[0-9]{2})$")


@dataclass(frozen=True)
class Report:
    gates: dict[str, str]
    problems: list[str]
    counts: dict[str, dict[str, int]]


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"unexpected columns: {reader.fieldnames}")
        return [dict(row) for row in reader]


def evaluate(rows: list[dict[str, str]]) -> Report:
    problems: list[str] = []
    gates: dict[str, list[tuple[bool, str]]] = {}
    seen: set[str] = set()
    for number, row in enumerate(rows, start=2):
        case, gate, status = row["Case"].strip(), row["Gate"].strip(), row["Status"].strip()
        where = f"line {number} ({case or 'no case'})"
        if not _CASE.match(case):
            problems.append(f"{where}: case ID must look like A0-1.1 or R01")
        if case in seen:
            problems.append(f"{where}: duplicate case")
        seen.add(case)
        if gate not in ("A0", "G1"):
            problems.append(f"{where}: gate must be A0 or G1")
        must = row["Must pass"].strip()
        if must not in ("Yes", "No"):
            problems.append(f"{where}: Must pass is Yes or No")
        if status not in ("OPEN", "PASS", "FAIL", "N/A"):
            problems.append(f"{where}: status must be OPEN, PASS, FAIL or N/A")
        if status == "PASS":
            for column in ("Actual result", "Test environment", "Evidence reference", "Observer"):
                if not row[column].strip():
                    problems.append(f"{where}: PASS needs {column}")
            if "MODEL" in row["Test environment"].upper():
                problems.append(f"{where}: a MODEL environment cannot pass")
            if not _UTC.match(row["Observed at UTC"].strip()):
                problems.append(f"{where}: PASS needs Observed at UTC as YYYY-MM-DDTHH:MM:SSZ")
        if status == "FAIL":
            for column in ("Actual result", "Evidence reference"):
                if not row[column].strip():
                    problems.append(f"{where}: FAIL needs {column}")
        if status == "N/A" and must == "Yes":
            problems.append(f"{where}: a must-pass case cannot be N/A")
        gates.setdefault(gate, []).append((must == "Yes", status))
    results: dict[str, str] = {}
    counts: dict[str, dict[str, int]] = {}
    for gate, entries in sorted(gates.items()):
        required = [status for must, status in entries if must]
        counts[gate] = {s: sum(1 for _, x in entries if x == s) for s in ("PASS", "FAIL", "OPEN", "N/A")}
        if any(s == "FAIL" for s in required):
            results[gate] = "FAIL"
        elif required and all(s == "PASS" for s in required):
            results[gate] = "PASS"
        else:
            results[gate] = "OPEN"
    return Report(results, problems, counts)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    report = evaluate(read(Path(args[0])))
    for gate, result in report.gates.items():
        c = report.counts[gate]
        print(f"{gate}: {result}  (PASS {c['PASS']}, FAIL {c['FAIL']}, OPEN {c['OPEN']}, N/A {c['N/A']})")
    for problem in report.problems:
        print(f"problem: {problem}")
    return 2 if report.problems else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
