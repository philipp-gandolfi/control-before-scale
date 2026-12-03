"""The gates of tools/tests_run.py (O2) and tools/mutation_gate.py (O3) compute what README and MUTANTS.md say."""

from pathlib import Path

import mutation_gate  # tools/mutation_gate.py
import pytest
import tests_run  # tools/tests_run.py

from emh import contracts


def test_the_mutation_score_is_detected_over_all_but_the_equivalent() -> None:
    results = {
        "m1": ("src/emh/domain/a.py", "killed"),
        "m2": ("src/emh/domain/a.py", "timeout"),
        "m3": ("src/emh/domain/a.py", "survived"),
        "m4": ("src/emh/domain/b.py", "survived"),
        "m5": ("src/emh/domain/b.py", "no tests"),
    }
    s = mutation_gate.score(results, {"m3", "m1"})
    assert (s.total, s.detected, s.equivalent) == (5, 2, 1)
    assert s.percent == pytest.approx(100 * 2 / (5 - 1))
    assert s.unexplained == ("m4", "m5")  # undetected and not listed
    assert s.stale == ("m1",)  # listed, but killed
    ok, lines = mutation_gate.report(results, {"m3", "m4", "m5"}, 50)
    assert ok and lines[-1].startswith("MS = (K + T) / (N - E) = (1 + 1) / (5 - 3) = 100.00 %")
    ok, _ = mutation_gate.report(results, {"m3"}, 50)
    assert not ok  # two survivors without a reason fail the gate whatever the score


def test_mutants_without_a_verdict_fail_the_gate() -> None:
    ok, lines = mutation_gate.report({"m1": ("src/emh/domain/a.py", "not checked")}, set(), 0)
    assert not ok and "Mutants without a verdict" in lines[-1]
    assert (
        mutation_gate.status(1) == "killed" and mutation_gate.status(0) == "survived" and mutation_gate.status(99) == "suspicious"
    )


def test_equivalents_come_from_their_section_only(tmp_path: Path) -> None:
    doc = tmp_path / "MUTANTS.md"
    doc.write_text(
        "## Result\n\n| `emh.domain.a.x_f__mutmut_9` | 1 |\n\n## Equivalent mutants\n\n| Mutant | Class |\n|---|---|\n"
        "| `emh.domain.a.x_f__mutmut_1` | same behavior |\n| `emh.domain.b.x_g__mutmut_2` | free text |\n\n## Later\n\n"
        "| `emh.domain.a.x_f__mutmut_3` | x |\n",
        encoding="utf-8",
    )
    assert mutation_gate.load_equivalents(doc) == {"emh.domain.a.x_f__mutmut_1", "emh.domain.b.x_g__mutmut_2"}
    assert mutation_gate.load_equivalents(tmp_path / "missing.md") == set()


def test_the_branch_gate_needs_both_the_total_and_the_branches() -> None:
    totals = {"covered_branches": 94, "num_branches": 100, "percent_covered": 98.0}
    assert not tests_run.branch_gate(totals, 95, 0)[0]  # the total passes, the branches alone do not
    assert tests_run.branch_gate(totals | {"covered_branches": 95}, 95, 0)[0]
    assert not tests_run.branch_gate(totals | {"covered_branches": 95}, 95, 2)[0]  # coverage report failed its own gate
    assert tests_run.branch_gate({"covered_branches": 0, "num_branches": 0, "percent_covered": 100.0}, 95, 0)[0]


def test_the_date_format_checks_strings_only() -> None:
    checker = contracts._format_checker()
    assert checker.conforms(20261201, "date") and checker.conforms(None, "date-time")
    assert checker.conforms("2026-12-01", "date") and not checker.conforms("2026-12-01T09:00:00", "date-time")
