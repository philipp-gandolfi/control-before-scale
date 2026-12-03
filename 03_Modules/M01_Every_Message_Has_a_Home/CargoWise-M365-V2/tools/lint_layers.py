"""Check the import contracts of pyproject.toml with import-linter (Engineering Standard 1.1, increment C2).

Usage: python3 -I tools/lint_layers.py    (exit code 0 when every contract is kept)
The package is found in `src/` next to this tool, so it runs in isolated mode without installing anything.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    return 0 if lint(ROOT / "pyproject.toml") else 1


def lint(config: Path) -> bool:
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from importlinter import api  # noqa: PLC0415, F401 - registers the readers and contract types
    from importlinter.application.use_cases import lint_imports  # noqa: PLC0415

    return bool(lint_imports(config_filename=str(config), cache_dir=None, no_logo=True))


if __name__ == "__main__":
    sys.exit(main())
