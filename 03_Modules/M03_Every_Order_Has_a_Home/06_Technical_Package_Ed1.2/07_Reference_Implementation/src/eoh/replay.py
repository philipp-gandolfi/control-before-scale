"""Replay EO-MODEL-0241 and write or check the model trace.

    python -m eoh.replay                      print the trace
    python -m eoh.replay --check PATH         compare PATH with the replay (exit 1 on any difference)
    python -m eoh.replay --write PATH         write the trace (UTF-8 with BOM, CRLF, for Excel)
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

from .scenario import replay, t
from .text import to_local

HEADER = [
    "Step",
    "Model time UTC",
    "Model time Houston",
    "Scope",
    "Model event",
    "View: Org A shipping contact",
    "View: Org A billing contact",
    "View: Org B",
    "Customer notices",
    "Kinward Freight evidence, owner and action",
    "Related case",
    "Status",
]


def rows() -> list[list[str]]:
    out = []
    for result in replay():
        step = result.step
        local = to_local(t(step.at), "America/Chicago")
        out.append(
            [
                step.step_id,
                step.at,
                local.strftime("%Y-%m-%d %H:%M %Z"),
                step.scope,
                step.event,
                result.views["A-SHIP"],
                result.views["A-BILL"],
                result.views["B-SHIP"],
                "; ".join(result.notices) if result.notices else "None",
                step.kinward,
                step.case,
                "MODEL",
            ]
        )
    return out


def render_csv() -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(HEADER)
    writer.writerows(rows())
    return buffer.getvalue().encode("utf-8-sig")


def check(path: Path) -> list[str]:
    expected = render_csv()
    actual = path.read_bytes()
    if actual == expected:
        return []
    got = list(csv.reader(io.StringIO(actual.decode("utf-8-sig"))))
    want = list(csv.reader(io.StringIO(expected.decode("utf-8-sig"))))
    problems = []
    for index in range(max(len(got), len(want))):
        a = got[index] if index < len(got) else None
        b = want[index] if index < len(want) else None
        if a != b:
            problems.append(f"row {index + 1}: file {a!r} != replay {b!r}")
    return problems or ["byte difference (line endings or BOM)"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", type=Path)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args(argv)
    if args.write:
        args.write.write_bytes(render_csv())
        print(f"wrote {args.write}")
        return 0
    if args.check:
        problems = check(args.check)
        for problem in problems:
            print(problem)
        print("trace matches the replay" if not problems else f"{len(problems)} difference(s)")
        return 1 if problems else 0
    for row in rows():
        print(" | ".join(row))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
