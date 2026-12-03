"""Run every check and write TESTS_RUN.md from the actual output.

    python -B tools/record_run.py --python python3.11 --python python3.12 --python python3

Runs, per interpreter: the reference suite and the unchanged review sketch.
Then, once: pytest if installed, the generated-files check, the release check,
branch coverage if the coverage package is installed and the rule mutants.
Nothing is claimed that this script did not run.
"""

from __future__ import annotations

import argparse
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITE = ["-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."]


def run(command: list[str], cwd: Path = ROOT, timeout: int = 1200) -> tuple[int, str]:
    proc = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout + proc.stderr


def unittest_summary(output: str, code: int) -> str:
    ran = re.search(r"Ran (\d+) tests? in ([0-9.]+)s", output)
    skipped = re.search(r"skipped=(\d+)", output)
    verdict = "OK" if re.search(r"^OK", output, re.M) else "FAILED"
    text = f"Ran {ran.group(1)} tests in {ran.group(2)} s. {verdict}" if ran else "no unittest summary"
    return text + (f", {skipped.group(1)} skipped" if skipped else "") + f". Exit {code}."


def last_line(output: str) -> str:
    lines = [line for line in output.strip().splitlines() if line.strip()]
    return lines[-1] if lines else ""


def clean() -> None:
    for path in ROOT.rglob("__pycache__"):
        shutil.rmtree(path, ignore_errors=True)
    for name in (".coverage", ".pytest_cache"):
        target = ROOT / name
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        elif target.exists():
            target.unlink()


def has_module(python: str, module: str) -> str | None:
    probe = f"import importlib.metadata as m, {module}; print(m.version('{module}'))"
    proc = subprocess.run([python, "-W", "ignore", "-c", probe], cwd=ROOT, capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record the test run.")
    parser.add_argument("--python", action="append", default=None)
    parser.add_argument("--no-mutants", action="store_true")
    args = parser.parse_args(argv)
    pythons = args.python or [sys.executable]
    main_python = pythons[-1]
    started = datetime.now(timezone.utc)
    failures = 0

    suite_rows, sketch_rows = [], []
    for python in pythons:
        version = run([python, "-V"])[1].strip()
        resolved = Path(shutil.which(python) or python).name
        code, out = run([python, *SUITE])
        failures += code != 0
        suite_rows.append(f"| {version} | `{resolved}` | `{Path(python).name} {' '.join(SUITE)}` | {unittest_summary(out, code)} |")
        code, out = run([python, "-B", "-m", "unittest", "test_ehh_sketch", "-v"], cwd=ROOT / "baseline")
        failures += code != 0
        sketch_rows.append(f"| {version} | `cd baseline && {Path(python).name} -B -m unittest test_ehh_sketch -v` |"
                           f" {unittest_summary(out, code)} |")

    main_version = run([main_python, "-V"])[1].strip()
    extra = []
    pytest_version = has_module(main_python, "pytest")
    if pytest_version:
        code, out = run([main_python, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"])
        failures += code != 0
        extra.append(f"- pytest {pytest_version} with {main_version}: `python -B -m pytest -q -p no:cacheprovider tests`"
                     f" printed `{last_line(out)}` (exit {code}).")
    else:
        extra.append(f"- pytest is not installed for {main_version}. Not run.")
    jsonschema_version = has_module(main_python, "jsonschema")
    extra.append(f"- jsonschema {jsonschema_version} was installed, so the cross-check test ran against"
                 " Draft202012Validator." if jsonschema_version else
                 "- jsonschema is not installed, so the cross-check test was skipped, not failed.")

    code, out = run([main_python, "-B", "tools/build_all.py", "--check"])
    failures += code != 0
    build_line = f"`python -B tools/build_all.py --check` printed `{last_line(out)}` (exit {code})."
    code, out = run([main_python, "-B", "tools/build_all.py", "--release"])
    failures += code != 0
    release_line = f"`python -B tools/build_all.py --release` printed `{last_line(out)}` (exit {code})."

    coverage_version = has_module(main_python, "coverage")
    coverage_lines = []
    if coverage_version:
        with tempfile.TemporaryDirectory() as tmp:
            data = str(Path(tmp) / "coverage.data")
            code, _ = run([main_python, "-B", "-m", "coverage", "run", f"--data-file={data}", "--branch",
                           "--source=src/handoff_home", *SUITE[1:]])
            failures += code != 0
            report_exit, report = run([main_python, "-B", "-m", "coverage", "report",
                                       f"--data-file={data}", "-m", "--fail-under=100"])
            failures += report_exit != 0
        (ROOT / "COVERAGE.txt").write_text(
            f"coverage {coverage_version}, {main_version}, branch coverage of src/handoff_home\n"
            f"Command: python -B -m coverage run --branch --source=src/handoff_home -m unittest discover -s tests -t .\n"
            f"Then: python -B -m coverage report -m\n\n{report.strip()}\n", encoding="utf-8")
        total = last_line(report)
        coverage_lines.append(f"coverage {coverage_version} with {main_version}. Total line: `{total}`"
                              " (statements, missed, branches, partial branches, percent). Full report:"
                              " COVERAGE.txt. One import under TYPE_CHECKING carries `pragma: no cover`.")
    else:
        coverage_lines.append("The coverage package is not installed. Coverage was not measured. Do not print a percent.")

    if args.no_mutants:
        mutant_line = "Rule mutants were not run in this recording."
    else:
        code, out = run([main_python, "-B", "tools/run_mutants.py"], timeout=3600)
        failures += code != 0
        report = (ROOT / "RULE_MUTANTS.md").read_text(encoding="utf-8")
        result = re.search(r"Result: (.*?)\.", report)
        mutant_line = f"{result.group(1) if result else 'no result'}. Details: RULE_MUTANTS.md (exit {code})."

    lines = [
        "# TESTS_RUN",
        "",
        f"Recorded by tools/record_run.py on {started.strftime('%Y-%m-%d at %H:%M UTC')}."
        f" Machine: {platform.system()} {platform.machine()}. SQLite {sqlite3.sqlite_version}.",
        "Every line below comes from a command this script ran. MODEL data only. Nothing ran against a Kinward Freight system.",
        "",
        "## 1. Reference implementation",
        "",
        "| Interpreter | Executable | Command (from the project root) | Result |",
        "|---|---|---|---|",
        *suite_rows,
        "",
        "## 2. The review sketch, unchanged (baseline/)",
        "",
        "| Interpreter | Command | Result |",
        "|---|---|---|",
        *sketch_rows,
        "",
        "## 3. Other runners and the contract cross-check",
        "",
        *extra,
        "",
        "## 4. Generated files",
        "",
        build_line,
        "",
        "## 5. Release check",
        "",
        release_line,
        "",
        "## 6. Branch coverage",
        "",
        *coverage_lines,
        "",
        "## 7. Rule mutants",
        "",
        mutant_line,
        "",
        "## Not measured",
        "",
        "- Python 3.10, the declared minimum, was not available on this machine.",
        "- Windows and macOS.",
        "- Any Kinward Freight system, CargoWise object, test company, partner connection, entitlement or store. All stay OPEN.",
        "- Concurrency beyond one process. SQLite serializes writers with immediate transactions. The production store is OPEN.",
        "- Performance.",
    ]
    (ROOT / "TESTS_RUN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    clean()
    print("\n".join(lines))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
