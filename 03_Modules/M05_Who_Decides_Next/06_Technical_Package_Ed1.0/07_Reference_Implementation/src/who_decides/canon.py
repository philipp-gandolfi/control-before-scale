"""Load the canon: the single source for the MODEL case, roster and rules.

The canon lives in ``07_Reference_Implementation/canon``. Set ``WD_CANON`` to
read another folder, for example a copy with Kinward Freight's own roster in a test.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "canon"


def canon_dir() -> Path:
    """Return the canon folder, honoring the WD_CANON environment variable."""
    override = os.environ.get("WD_CANON")
    return Path(override) if override else DEFAULT_DIR


@lru_cache(maxsize=None)
def _load(folder: str, name: str) -> dict:
    with open(Path(folder) / f"{name}.json", encoding="utf-8") as handle:
        return json.load(handle)


def load(name: str) -> dict:
    """Load one canon file by name, without the .json suffix."""
    return _load(str(canon_dir()), name)


def clear_cache() -> None:
    """Forget loaded files, for tests that switch WD_CANON."""
    _load.cache_clear()
