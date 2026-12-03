"""Run the suite once, measure branch coverage and write TESTS_RUN.md.

    python tools/tests_run.py            run, print the summary
    python tools/tests_run.py --write    also rewrite TESTS_RUN.md

Coverage needs the optional package coverage (pip install coverage). Without
it the run still counts and traces every test and says that coverage was not
measured. The release build requires 100 percent branch coverage.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import platform
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


class Collector(unittest.TestResult):
    """Remember the outcome of every test by its method name."""

    def __init__(self):
        super().__init__()
        self.outcomes = {}

    def _note(self, test, outcome):
        self.outcomes[test.id()] = outcome

    def addSuccess(self, test):
        super().addSuccess(test)
        self._note(test, "passed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._note(test, "failed")

    def addError(self, test, err):
        super().addError(test, err)
        self._note(test, "error")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._note(test, "skipped: " + reason)


def run(measure: bool = True):
    cov = None
    if measure:
        try:
            import coverage
        except ImportError:
            cov = None
        else:
            cov = coverage.Coverage(branch=True, source=[str(SRC / "who_decides")], data_file=None)
            cov.start()
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    result = Collector()
    suite.run(result)
    files = None
    if cov is not None:
        cov.stop()
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "cov.json"
            cov.json_report(outfile=str(out))
            report = json.loads(out.read_text(encoding="utf-8"))
        files = {Path(name).name: data["summary"] for name, data in sorted(report["files"].items())}
        files["TOTAL"] = report["totals"]
    return result, files


def summary(result, files) -> dict:
    counts = collections.Counter(o.split(":")[0] for o in result.outcomes.values())
    total = files["TOTAL"] if files else None
    return {
        "tests": len(result.outcomes),
        "passed": counts["passed"],
        "failed": counts["failed"] + counts["error"],
        "skipped": counts["skipped"],
        "branch_coverage": None if total is None else round(total["percent_covered"], 1),
    }


def write_report(result, files, facts) -> None:
    sys.path.insert(0, str(SRC))
    from who_decides import canon
    by_name = collections.defaultdict(list)
    for test_id, outcome in result.outcomes.items():
        by_name[test_id.rsplit(".", 1)[-1]].append(outcome)
    modules = collections.Counter(test_id.split(".")[1] for test_id in result.outcomes)
    cov_text = (f"Branch coverage {facts['branch_coverage']:.1f} percent." if facts["branch_coverage"] is not None
                else "Coverage not measured (package coverage not installed).")
    lines = [
        "# Tests run",
        "",
        f"Run on {dt.date.today().isoformat()} with Python {platform.python_version()} on {platform.system()}. "
        f"Command: `python tools/tests_run.py --write`, which runs the same suite as "
        f"`python -m unittest discover -s tests -t .` and measures branch coverage.",
        "",
        f"**Result: {facts['tests']} tests, {facts['passed']} passed, {facts['failed']} failed, "
        f"{facts['skipped']} skipped. {cov_text}**",
        "",
        "## Tests by file",
        "",
        "| File | Tests |",
        "|---|---|",
    ]
    lines += [f"| tests/{name}.py | {count} |" for name, count in sorted(modules.items())]
    if files:
        lines += ["", "## Branch coverage by module", "",
                  "| Module | Statements | Missed | Branches | Partial | Covered |", "|---|---|---|---|---|---|"]
        for name, data in files.items():
            lines.append(f"| {name} | {data['num_statements']} | {data['missing_lines']} | {data['num_branches']} | "
                         f"{data['num_partial_branches']} | {data['percent_covered']:.1f}% |")
    lines += ["", "## Acceptance cases and their tests", "",
              "| Case | Test | Outcome |", "|---|---|---|"]
    for case in canon.load("acceptance_cases")["cases"]:
        for name in case["tests"]:
            outcome = ", ".join(sorted(set(by_name.get(name, ["missing"]))))
            lines.append(f"| {case['id']} | {name} | {outcome} |")
    skipped = [(t, o) for t, o in result.outcomes.items() if o.startswith("skipped")]
    lines += ["", "## Skipped", ""]
    lines += [f"- {t}: {o[9:]}" for t, o in skipped] or ["None."]
    (ROOT / "TESTS_RUN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="rewrite TESTS_RUN.md")
    args = parser.parse_args(argv)
    result, files = run()
    facts = summary(result, files)
    print(json.dumps(facts))
    if args.write:
        write_report(result, files, facts)
    complete = facts["branch_coverage"] in (None, 100.0)
    return 0 if facts["failed"] == 0 and complete else 1


if __name__ == "__main__":
    sys.exit(main())
