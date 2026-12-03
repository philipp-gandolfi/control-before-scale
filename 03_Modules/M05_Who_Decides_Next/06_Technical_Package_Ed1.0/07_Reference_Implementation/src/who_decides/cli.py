"""Command line: replay the MODEL shipment, write working files and schemas, check a roster.

    python -m who_decides replay
    python -m who_decides export OUT_DIR
    python -m who_decides schemas OUT_DIR
    python -m who_decides check-roster ROSTER.csv [--today YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

from . import canon
from .contracts import CONTRACTS, schema_text
from .export import write_files
from .roster import check_rows
from .scenario import replay

_COLUMNS = {"Mandate": "mandate", "Scope": "scope", "Primary": "primary", "Deputy": "deputy",
            "Limit": "limit", "Review": "review", "Critical": "critical"}


def read_roster(path: Path) -> list:
    """Read a roster CSV with the blank roster's headers."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return [{key: row.get(column, "") or "" for column, key in _COLUMNS.items()}
                for row in csv.DictReader(handle)]


def main(argv=None, out=sys.stdout) -> int:
    parser = argparse.ArgumentParser(prog="who_decides")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("replay")
    export = sub.add_parser("export")
    export.add_argument("folder", type=Path)
    schemas = sub.add_parser("schemas")
    schemas.add_argument("folder", type=Path)
    roster = sub.add_parser("check-roster")
    roster.add_argument("file", type=Path)
    roster.add_argument("--today", default=None)
    args = parser.parse_args(argv)

    if args.command == "replay":
        for row in replay().trace:
            marker = "" if row.outcome == row.expected else f"  (expected {row.expected})"
            print(f"{row.step}  {row.local:<32} {row.actor:<42} {row.action:<28} {row.outcome}{marker}",
                  file=out)
        return 0
    if args.command == "export":
        for path in write_files(args.folder):
            print(path.name, file=out)
        return 0
    if args.command == "schemas":
        args.folder.mkdir(parents=True, exist_ok=True)
        for name in sorted(CONTRACTS):
            (args.folder / f"{name}.v1.schema.json").write_text(schema_text(name), encoding="utf-8")
            print(f"{name}.v1.schema.json", file=out)
        return 0
    today = date.fromisoformat(args.today) if args.today else date.today()
    findings = check_rows(read_roster(args.file), today, canon.load("roster")["incompatible"])
    for finding in findings:
        print(f"row {finding['row']:>3}  {finding['code']:<16} {finding['message']}", file=out)
    print(f"{len(findings)} finding(s)", file=out)
    return 1 if findings else 0
