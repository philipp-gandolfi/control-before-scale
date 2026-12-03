"""Run every gate and write TESTS_RUN.md with the real output (increment C2; the tools beyond Python since C5).

Gates: pytest under coverage.py with branch coverage (O2), the coverage threshold `tool.coverage.report.fail_under`
from pyproject.toml, ruff check, ruff format --check, mypy --strict against the stub packages (O8), the layer
contracts with import-linter (C2, Engineering Standard 1.1), and the mutation gate (O3) on the last
`tools/mutation_gate.py run`, if this tree has one. The property tests run with hypothesis's `ci` profile (O1).
Every Python tool runs in isolated mode (`-I`) with this interpreter.

Since C5 also: Bicep build and lint, PSScriptAnalyzer and Pester on PowerShell 7.6, gitleaks, and the supply chain of
`tools/supply_chain.py` (lock, requirements, SBOM, pip-audit, bandit, check-jsonschema, the RFC 2606 domain scan).
The tools are found as EMH_BICEP, EMH_PWSH, EMH_GITLEAKS and EMH_UV or on PATH; EMH_PS_MODULES names a folder that
holds Pester and PSScriptAnalyzer, else the installed modules are used. `--python-only` leaves these gates out, as
the CI job `gates` does, which runs them in jobs of their own; a missing tool is a failed gate, never a skipped one.
"""

import argparse
import datetime as dt
import importlib.metadata as md
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-I"]
DISTRIBUTIONS = (
    "pydantic",
    "jsonschema",
    "PyYAML",
    "pytest",
    "hypothesis",
    "coverage",
    "mutmut",
    "mypy",
    "types-PyYAML",
    "types-jsonschema",
    "httpx",
    "import-linter",
    "opentelemetry-sdk",
    "azure-functions",
    "bandit",
    "pip-audit",
    "cyclonedx-bom",
    "check-jsonschema",
)


def run(cmd: list[str], env: dict[str, str] | None = None) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False, env=env)  # noqa: S603 - fixed commands
    return p.returncode, (p.stdout + p.stderr).strip()


def ruff() -> list[str]:
    """ruff from this interpreter if it is installed there, else the one on PATH."""
    if importlib.util.find_spec("ruff") is not None:
        return [*PY, "-m", "ruff"]
    return [shutil.which("ruff") or "ruff"]


def version(dist: str) -> str:
    try:
        return md.version(dist)
    except md.PackageNotFoundError:
        return "not installed"


def branch_gate(totals: dict[str, Any], fail_under: float, report_code: int) -> tuple[bool, str]:
    """coverage.py's total counts statements and branches together; the branches alone must reach the gate too."""
    branches = 100 * totals["covered_branches"] / totals["num_branches"] if totals["num_branches"] else 100.0
    ok = report_code == 0 and totals["percent_covered"] >= fail_under and branches >= fail_under
    text = (
        f"branches {branches:.1f}% ({totals['covered_branches']}/{totals['num_branches']}), "
        f"total {totals['percent_covered']:.1f}%, gate {fail_under:g}%"
    )
    return ok, text


def module_rows(files: dict[str, Any]) -> list[str]:
    rows = []
    for name, data in sorted(files.items()):
        s = data["summary"]
        branch = 100 * s["covered_branches"] / s["num_branches"] if s["num_branches"] else 100.0
        missing = [str(n) for n in data["missing_lines"]] + [f"{a}->{b}" for a, b in data.get("missing_branches", [])]
        rows.append(
            f"| `{name}` | {s['num_statements']} | {s['missing_lines']} | {s['num_branches']} | {s['covered_branches']} | "
            f"{s['num_partial_branches']} | {branch:.1f} | {s['percent_covered']:.1f} | {', '.join(missing) or '–'} |"
        )
    return rows


def hypothesis_rows(pytest_output: str) -> list[str]:
    """One row per property test from `--hypothesis-show-statistics`: how many examples ran, and why it stopped."""
    rows = []
    for block in re.split(r"\n(?=tests/\S+::\S+:\n)", pytest_output):
        head = re.match(r"(tests/\S+::(\S+)):\n", block)
        counts = re.search(r"(\d+) passing, (\d+) failing, and (\d+) invalid", block)
        stop = re.search(r"Stopped because (.+)", block)
        if head and counts:
            rows.append(f"| `{head.group(2)}` | {counts.group(1)} | {counts.group(2)} | {stop.group(1) if stop else '–'} |")
    return rows


def test_groups(collected: str) -> list[str]:
    """Tests per directory, from `pytest --collect-only -q`: one line per test ID."""
    ids = re.findall(r"^(tests/[^:\s]+)::", collected, flags=re.MULTILINE)
    counts: dict[str, int] = {}
    for path in ids:
        group = path.split("/")[1]
        counts[group] = counts.get(group, 0) + 1
    return [f"| {g} | `tests/{g}/` | {n} |" for g, n in sorted(counts.items())]


def tool(variable: str, name: str) -> str | None:
    return os.environ.get(variable) or shutil.which(name)


def bicep_gate(bicep: str) -> tuple[str, str]:
    infra = ROOT / "infra"
    params = sorted(infra.glob("params/*.bicepparam"))
    steps = [[bicep, "build", str(infra / "main.bicep"), "--stdout"], [bicep, "lint", str(infra / "main.bicep")]]
    steps += [[bicep, "build-params", str(p), "--stdout"] for p in params]
    for i, cmd in enumerate(steps):
        code, text = run(cmd)
        warnings = [line for line in text.splitlines() if ": Warning " in line or ": Error " in line]
        if code != 0 or (i > 0 and text and not text.lstrip().startswith(("{", "["))) or warnings:
            return f"FAIL ({code})", (warnings or text.splitlines() or ["no output"])[-1][:200]
    modules = len(list((infra / "modules").glob("*.bicep")))
    return "pass", f"main.bicep, {modules} modules and {len(params)} parameter files: built, linted, no warning"


def _module(name: str) -> str:
    folder = os.environ.get("EMH_PS_MODULES")
    return (
        f"Import-Module '{folder}/{name}/{name}.psd1' -ErrorAction Stop" if folder else f"Import-Module {name} -ErrorAction Stop"
    )


def pssa_gate(pwsh: str) -> tuple[str, str]:
    script = (
        f"{_module('PSScriptAnalyzer')}; $r = @(Invoke-ScriptAnalyzer -Path exchange/EmhExchange -Recurse "
        "-Settings exchange/PSScriptAnalyzerSettings.psd1); $r | ForEach-Object { $_.RuleName + ' ' + $_.Line }; "
        "'findings: ' + $r.Count; exit $r.Count"
    )
    code, text = run([pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script])
    return ("pass" if code == 0 else f"FAIL ({code})"), (text.splitlines() or ["no output"])[-1]


def pester_gate(pwsh: str) -> tuple[str, str]:
    script = (
        f"{_module('Pester')}; $c = New-PesterConfiguration; $c.Run.Path = 'exchange/tests'; $c.Run.PassThru = $true; "
        "$c.Output.Verbosity = 'None'; $r = Invoke-Pester -Configuration $c; "
        "'Pester ' + (Get-Module Pester).Version + ': ' + $r.PassedCount + ' passed, ' + $r.FailedCount + ' failed'; "
        "exit $r.FailedCount"
    )
    code, text = run([pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script])
    return ("pass" if code == 0 else f"FAIL ({code})"), (text.splitlines() or ["no output"])[-1]


def gitleaks_gate(gitleaks: str) -> tuple[str, str]:
    modes = ["dir", "git"] if (ROOT / ".git").exists() else ["dir"]
    details = []
    for mode in modes:
        code, text = run([gitleaks, mode, "--redact", "--no-banner", "--no-color", "--exit-code", "1", "."])
        found = [line.split("] ", 1)[-1] for line in text.splitlines() if "leaks found" in line or "no leaks" in line]
        details.append(
            f"{'tree' if mode == 'dir' else 'history'}: {(found or ['no output'])[-1].split('INF ')[-1].split('WRN ')[-1]}"
        )
        if code != 0:
            return f"FAIL ({code})", "; ".join(details)
    if modes == ["dir"]:
        details.append("no git history in this copy")
    return "pass", "; ".join(details)


def external_gates() -> tuple[list[tuple[str, str, str]], dict[str, str]]:
    rows: list[tuple[str, str, str]] = []
    versions: dict[str, str] = {}
    bicep, pwsh, gitleaks = tool("EMH_BICEP", "bicep"), tool("EMH_PWSH", "pwsh"), tool("EMH_GITLEAKS", "gitleaks")
    if bicep:
        rows.append(("bicep build and lint", *bicep_gate(bicep)))
        versions["Bicep"] = run([bicep, "--version"])[1].removeprefix("Bicep CLI version ")
    else:
        rows.append(("bicep build and lint", "FAIL (tool not found)", "set EMH_BICEP or put bicep on PATH"))
    if pwsh:
        rows.append(("PSScriptAnalyzer", *pssa_gate(pwsh)))
        rows.append(("Pester", *pester_gate(pwsh)))
        versions["PowerShell"] = run([pwsh, "-NoLogo", "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"])[1]
    else:
        rows += [(name, "FAIL (tool not found)", "set EMH_PWSH or put pwsh on PATH") for name in ("PSScriptAnalyzer", "Pester")]
    if gitleaks:
        rows.append(("gitleaks (tree and history)", *gitleaks_gate(gitleaks)))
        versions["gitleaks"] = run([gitleaks, "version"])[1]
    else:
        rows.append(("gitleaks (tree and history)", "FAIL (tool not found)", "set EMH_GITLEAKS or put gitleaks on PATH"))
    for check in ("lock", "requirements", "sbom", "pip-audit", "bandit", "check-jsonschema", "domains"):
        code, text = run([*PY, "tools/supply_chain.py", "--check", check])
        last = (text.splitlines() or ["no output"])[-1]
        rows.append((f"supply chain: {check}", "pass" if code == 0 else f"FAIL ({code})", last.split(": ", 2)[-1]))
    uv = tool("EMH_UV", "uv")
    if uv:
        versions["uv"] = run([uv, "--version"])[1].removeprefix("uv ")
    return rows, versions


def main() -> int:
    parser = argparse.ArgumentParser(description="Run every gate and write TESTS_RUN.md.")
    parser.add_argument("--python-only", action="store_true", help="leave out Bicep, PowerShell, gitleaks and the supply chain")
    args = parser.parse_args()
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    fail_under = float(config["tool"]["coverage"]["report"]["fail_under"])
    rows: list[tuple[str, str, str]] = []
    with tempfile.TemporaryDirectory(prefix="emh-coverage-") as tmp:
        env = {**os.environ, "COVERAGE_FILE": str(Path(tmp) / ".coverage")}  # no coverage data in the tree
        pytest_args = ["-m", "pytest", "-o", "addopts=", "-p", "no:cacheprovider", "-q", "--hypothesis-show-statistics"]
        code, pytest_out = run([*PY, "-m", "coverage", "run", *pytest_args], env)
        summary = re.findall(r"^=*\s*(\d+ passed.*?)\s*=*$", pytest_out, flags=re.MULTILINE)
        rows.append(("pytest under coverage.py", "pass" if code == 0 else f"FAIL ({code})", summary[-1] if summary else ""))
        report_code, report_text = run([*PY, "-m", "coverage", "report"], env)
        json_path = Path(tmp) / "coverage.json"
        run([*PY, "-m", "coverage", "json", "-q", "-o", str(json_path)], env)
        coverage = json.loads(json_path.read_text(encoding="utf-8"))
    collected = run([*PY, "-m", "pytest", "--collect-only", "-q", "-o", "addopts=", "-p", "no:cacheprovider"])[1]
    ok, branch_text = branch_gate(coverage["totals"], fail_under, report_code)
    rows.append((f"branch coverage >= {fail_under:g} %", "pass" if ok else "FAIL", branch_text))
    for name, cmd in [
        ("ruff check", [*ruff(), "check", "."]),
        ("ruff format --check", [*ruff(), "format", "--check", "."]),
        ("mypy --strict", [*PY, "-m", "mypy"]),
        ("import-linter (layers)", [*PY, "tools/lint_layers.py"]),
    ]:
        code, text = run(cmd)
        rows.append((name, "pass" if code == 0 else f"FAIL ({code})", text.splitlines()[-1] if text else ""))
    tool_versions: dict[str, str] = {}
    if not args.python_only:
        external, tool_versions = external_gates()
        rows += external
    mutation_code, mutation_text = run([*PY, "tools/mutation_gate.py", "check"])
    mutation_ran = (ROOT / "mutants").is_dir()
    if mutation_ran:
        last = next((line for line in mutation_text.splitlines() if line.startswith("MS = ")), mutation_text[-200:])
        rows.append(("mutation score (last mutmut run)", "pass" if mutation_code == 0 else f"FAIL ({mutation_code})", last))
    versions = {d: version(d) for d in DISTRIBUTIONS}
    versions["ruff"] = run([*ruff(), "--version"])[1].removeprefix("ruff ")
    versions.update(tool_versions)
    t = coverage["totals"]
    lines = [
        "# TESTS_RUN · increment C7 v2",
        "",
        f"Run on {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC with Python {platform.python_version()} on Linux. "
        "Everything below is the real output of `python3 -I tools/tests_run.py`"
        + (" with `--python-only`." if args.python_only else ", every gate, the tools beyond Python included."),
        "",
        "| Gate | Result | Last line |",
        "|---|---|---|",
        *[f"| {n} | {r} | `{last}` |" for n, r, last in rows],
        "",
        "**Versions:** " + ", ".join(f"{k} {v}" for k, v in versions.items()),
        "",
        "## Branch coverage per module (coverage.py, `branch = true`)",
        "",
        "Branch percent counts branches only; total is coverage.py's figure for statements and branches together. "
        f"The gate needs both at {fail_under:g} percent or more.",
        "",
        "| Module | Statements | Missed | Branches | Covered | Partial | Branch % | Total % | Missing |",
        "|---|---|---|---|---|---|---|---|---|",
        *module_rows(coverage["files"]),
        f"| **total** | {t['num_statements']} | {t['missing_lines']} | {t['num_branches']} | {t['covered_branches']} | "
        f"{t['num_partial_branches']} | **{100 * t['covered_branches'] / t['num_branches']:.1f}** | "
        f"**{t['percent_covered']:.1f}** | |",
        "",
        "`window.py` lines 48 and 49, the `ZoneInfoNotFoundError` guard that the zone set above it makes unreachable, "
        "carry `pragma: no cover`, which coverage.py honors.",
        "",
        "## Property tests (hypothesis, profile `ci`)",
        "",
        "| Test | Passing examples | Failing | Stopped because |",
        "|---|---|---|---|",
        *hypothesis_rows(pytest_out),
        "",
        "## Mutation gate",
        "",
    ]
    if mutation_ran:
        lines += ["Output of `python3 -I tools/mutation_gate.py check` on the last run (details in MUTANTS.md):", ""]
        lines += [line for line in mutation_text.splitlines() if line.startswith("|")]
        lines += ["", *[line for line in mutation_text.splitlines() if line.startswith("MS =")]]
    else:
        lines.append("No `mutants/` directory in this tree: run `python3 -I tools/mutation_gate.py run` (see MUTANTS.md).")
    lines += [
        "",
        "## Test groups",
        "",
        "| Group | Directory | Tests |",
        "|---|---|---|",
        *test_groups(collected),
        "",
        "## Gates this run does not do",
        "",
        "- Bicep what-if, which needs Azure (deploy.yml keeps it as an artifact); the T-SQL schema on SQL Server, which",
        "  the CI job `sql-server` runs (O16); the tenant tests of Design 5.10",
        "- the scorecard sweep clock tests (C6)",
        "",
        "## coverage report",
        "",
        "```",
        report_text,
        "```",
        "",
        "## pytest output (last lines)",
        "",
        "```",
        "\n".join(
            line
            for line in pytest_out.splitlines()
            if line.strip() and not line.startswith(("tests/", " ")) and "Hypothesis Statistics" not in line
        )[-1500:],
        "```",
        "",
    ]
    (ROOT / "TESTS_RUN.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(f"{n}: {r}" for n, r, _ in rows))
    return 0 if all(r == "pass" for _, r, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
