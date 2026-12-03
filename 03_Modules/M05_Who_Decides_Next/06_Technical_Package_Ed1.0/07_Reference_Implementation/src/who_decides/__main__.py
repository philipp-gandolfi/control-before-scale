"""Run the command line with ``python -m who_decides``."""

import sys

from .cli import main

if __name__ == "__main__":  # pragma: no cover - thin entry point
    sys.exit(main())
