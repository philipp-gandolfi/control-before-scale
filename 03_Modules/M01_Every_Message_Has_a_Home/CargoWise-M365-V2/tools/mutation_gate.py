"""The mutation gate (O3): mutmut on src/emh/domain, the mutation score, and the equivalent mutants.

Usage:
    python3 -I tools/mutation_gate.py run      fresh `mutants/` directory, `mutmut run`, then the gate
    python3 -I tools/mutation_gate.py check    the gate on the results already in `mutants/`

The mutation score, as in MUTANTS.md:

    MS = (K + T) / (N - E) x 100 %

    N  every mutant mutmut generated in src/emh/domain
    K  killed: at least one test failed
    T  timeout: the tests ran past mutmut's limit, so the mutant was detected as well
    E  equivalent: a survivor that behaves exactly like the original, listed with its reason in MUTANTS.md

A survivor or a mutant without tests that is not listed as equivalent stays in the denominator and counts against
the score. The gate passes when every mutant has a verdict, every survivor is explained, and MS reaches
`tool.emh.mutation.threshold` in pyproject.toml. The results stay in `mutants/`, which is never part of the package.
"""

import json
import re
import shutil
import subprocess
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTANTS = ROOT / "mutants"
MUTMUT = shutil.which("mutmut", path=str(Path(sys.executable).parent)) or shutil.which("mutmut") or "mutmut"

# mutmut 3.9.0 (mutmut/stats.py, status_by_exit_code): the verdict from the exit code of a mutant's test run.
STATUS_BY_EXIT_CODE: dict[int | None, str] = {
    1: "killed",
    3: "killed",
    0: "survived",
    5: "no tests",
    33: "no tests",
    34: "skipped",
    36: "timeout",
    24: "timeout",
    -24: "timeout",
    152: "timeout",
    255: "timeout",
    37: "caught by type check",
    -11: "segfault",
    -9: "segfault",
    2: "interrupted",
    None: "not checked",
}
DETECTED = ("killed", "timeout")
UNDETECTED = ("survived", "no tests")
_EQUIVALENT_ROW = re.compile(r"^\|\s*`(emh\.domain\.[^`]+)`\s*\|")


def status(code: int | None) -> str:
    return STATUS_BY_EXIT_CODE.get(code, "suspicious")


def load_results(mutants: Path = MUTANTS) -> dict[str, tuple[str, str]]:
    """Mutant name -> (module, verdict), from mutmut's meta files."""
    results: dict[str, tuple[str, str]] = {}
    for meta in sorted(mutants.glob("src/emh/domain/**/*.py.meta")):
        module = meta.relative_to(mutants).as_posix().removesuffix(".meta")
        data = json.loads(meta.read_text(encoding="utf-8"))
        for name, code in data["exit_code_by_key"].items():
            results[name] = (module, status(code))
    return results


def load_equivalents(path: Path) -> set[str]:
    """The mutant names in the table under the heading `## Equivalent mutants` of MUTANTS.md."""
    names: set[str] = set()
    inside = False
    if not path.exists():
        return names
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Equivalent mutants"
            continue
        m = _EQUIVALENT_ROW.match(line) if inside else None
        if m:
            names.add(m.group(1))
    return names


@dataclass(frozen=True, slots=True)
class Score:
    counts: Counter[str]
    total: int
    equivalent: int
    unexplained: tuple[str, ...]  # undetected and not listed as equivalent
    stale: tuple[str, ...]  # listed as equivalent but detected or unknown

    @property
    def detected(self) -> int:
        return sum(self.counts[s] for s in DETECTED)

    @property
    def percent(self) -> float:
        denominator = self.total - self.equivalent
        return 100.0 * self.detected / denominator if denominator else 100.0


def score(results: dict[str, tuple[str, str]], equivalents: set[str]) -> Score:
    counts = Counter(verdict for _, verdict in results.values())
    undetected = {name for name, (_, verdict) in results.items() if verdict in UNDETECTED}
    return Score(
        counts=counts,
        total=len(results),
        equivalent=len(undetected & equivalents),
        unexplained=tuple(sorted(undetected - equivalents)),
        stale=tuple(sorted(equivalents - undetected)),
    )


def per_module(results: dict[str, tuple[str, str]], equivalents: set[str]) -> dict[str, Score]:
    modules = sorted({module for module, _ in results.values()})
    return {m: score({n: r for n, r in results.items() if r[0] == m}, equivalents) for m in modules}


def report(results: dict[str, tuple[str, str]], equivalents: set[str], threshold: float) -> tuple[bool, list[str]]:
    total = score(results, equivalents)
    lines = [
        "| Module | Mutants | Killed | Timeout | Survived | No tests | Equivalent | Score |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for module, s in per_module(results, equivalents).items():
        lines.append(
            f"| `{module}` | {s.total} | {s.counts['killed']} | {s.counts['timeout']} | {s.counts['survived']} | "
            f"{s.counts['no tests']} | {s.equivalent} | {s.percent:.1f} % |"
        )
    c = total.counts
    lines.append(
        f"| **total** | {total.total} | {c['killed']} | {c['timeout']} | {c['survived']} | {c['no tests']} | "
        f"{total.equivalent} | **{total.percent:.1f} %** |"
    )
    incomplete = {s: n for s, n in c.items() if s not in (*DETECTED, *UNDETECTED)}
    ok = bool(results) and not incomplete and not total.unexplained and total.percent >= threshold
    lines += [
        "",
        f"MS = (K + T) / (N - E) = ({c['killed']} + {c['timeout']}) / ({total.total} - {total.equivalent}) = "
        f"{total.percent:.2f} %; gate {threshold:g} %: {'pass' if ok else 'FAIL'}",
    ]
    if incomplete:
        lines.append(f"Mutants without a verdict: {incomplete}")
    if total.unexplained:
        lines.append(f"Survivors not explained in MUTANTS.md ({len(total.unexplained)}): " + ", ".join(total.unexplained))
    if total.stale:
        lines.append(f"Listed as equivalent but not surviving ({len(total.stale)}): " + ", ".join(total.stale))
    return ok, lines


def run_mutmut() -> int:
    if MUTANTS.exists():
        shutil.rmtree(MUTANTS)  # a fresh run: mutmut keeps old verdicts otherwise
    return subprocess.run([sys.executable, "-I", MUTMUT, "run"], cwd=ROOT, check=False).returncode  # noqa: S603 - fixed command


def main(argv: list[str]) -> int:
    if argv not in (["run"], ["check"]):
        print(__doc__)
        return 2
    if argv == ["run"] and run_mutmut() != 0:
        print("mutmut run failed")
        return 1
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["emh"]["mutation"]
    results = load_results()
    if not results:
        print("no mutation results in mutants/: run `python3 -I tools/mutation_gate.py run` first")
        return 1
    ok, lines = report(results, load_equivalents(ROOT / config["equivalents"]), float(config["threshold"]))
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
