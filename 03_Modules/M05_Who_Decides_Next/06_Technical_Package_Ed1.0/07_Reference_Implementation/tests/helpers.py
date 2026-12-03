"""Shared helpers for the test suite (standard library only)."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def utc(text: str) -> datetime:
    """Short UTC timestamps: utc('2027-02-01 14:10')."""
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def expand(cls):
    """Turn each entry of CASES into its own test method, so every case counts.

    CASES is a list of tuples whose first item is a short name; the remaining
    items are passed to the class's check() method.
    """
    for case in cls.CASES:
        name, args = case[0], case[1:]

        def test(self, args=args):
            self.check(*args)

        test.__name__ = f"test_{name}"
        test.__doc__ = f"{cls.__name__}: {name}"
        setattr(cls, test.__name__, test)
    return cls
