"""Run every gate of the reference implementation and write TESTS_RUN.md.

    python tools/tests_run.py

Gates: the test suite under branch coverage (at least 95 percent), the trace check against
05_Working_Files when the code sits in the package, and the acceptance-matrix check.
Rule mutants run separately (tools/rule_mutants.py) because they take longer.
"""

from __future__ import annotations

import platform
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT.parent


def run(args: list[str]) -> tuple[int, str]:
    result = subprocess.run([sys.executable, "-I", *args], cwd=ROOT, capture_output=True, text=True, timeout=900)
    return result.returncode, (result.stdout + result.stderr).strip()


def main() -> int:
    lines = ["# Tests run", ""]
    lines.append(
        f"Python {platform.python_version()} · pytest {metadata.version('pytest')} · jsonschema {metadata.version('jsonschema')}"
        f" · hypothesis {metadata.version('hypothesis')} · coverage {metadata.version('coverage')}"
    )
    lines.append("")
    code, out = run(["-m", "coverage", "run", "-m", "pytest"])
    passed = re.search(r"(\d+) passed", out)
    failed = re.search(r"(\d+) failed", out)
    lines.append(f"- Test suite: {passed.group(1) if passed else 0} passed, {failed.group(1) if failed else 0} failed (exit {code}).")
    ccode, cout = run(["-m", "coverage", "report"])
    total = [line for line in cout.splitlines() if line.startswith("TOTAL")]
    lines.append(f"- Branch coverage: `{total[0] if total else cout}` (gate 95 percent, exit {ccode}).")
    (ROOT / ".coverage").unlink(missing_ok=True)
    trace = PACKAGE / "05_Working_Files" / "MODEL_Order_Trace.csv"
    if trace.exists():
        tcode, tout = run(["-c", "import sys; sys.path.insert(0, 'src'); from eoh.replay import main; sys.exit(main(['--check', sys.argv[1]]))", str(trace)])
        lines.append(f"- Trace check, 05_Working_Files/MODEL_Order_Trace.csv: {tout.splitlines()[-1]} (exit {tcode}).")
    matrix = PACKAGE / "05_Working_Files" / "Acceptance_Matrix.csv"
    if matrix.exists():
        acode, aout = run(["-c", "import sys; sys.path.insert(0, 'src'); from eoh.acceptance import main; sys.exit(main([sys.argv[1]]))", str(matrix)])
        lines.append(f"- Acceptance matrix, 05_Working_Files/Acceptance_Matrix.csv: {'; '.join(aout.splitlines())} (exit {acode}).")
    mutants = ROOT / "RULE_MUTANTS.md"
    if mutants.exists():
        lines.append(f"- Rule mutants (last run, RULE_MUTANTS.md): {mutants.read_text(encoding='utf-8').strip().splitlines()[-1]}")
    lines += ["", "Everything above runs on invented MODEL data. Nothing touched a Kinward Freight system."]
    (ROOT / "TESTS_RUN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if code == 0 and ccode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
