"""Checks an unpacked kit against its release record, RELEASE_<version>.md (CT13: one command for every file).

Every file the record lists must be there with the same size and SHA-256. Files the record does not list are
named but do not fail the check: test runs and setup runs leave files of their own.
Run from the kit root: python -m control_tower.kit verify
"""
from __future__ import annotations

import hashlib
import os
import re

from control_tower import __version__

ROW = re.compile(r"^\| `([^`]+)` \| ([\d,]+) \| `([0-9a-f]{64})` \|\s*$")
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache", ".ruff_cache", ".mypy_cache"}


def record_name(version: str = __version__) -> str:
    return f"RELEASE_{version}.md"


def listed(path: str) -> dict[str, tuple[int, str]]:
    rows: dict[str, tuple[int, str]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = ROW.match(line.rstrip("\n"))
            if m:
                rows[m.group(1)] = (int(m.group(2).replace(",", "")), m.group(3))
    return rows


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify(root: str, version: str = __version__) -> tuple[list[str], list[str], int]:
    """Returns (problems, files not in the record, number of files the record lists)."""
    name = record_name(version)
    record = os.path.join(root, name)
    if not os.path.isfile(record):
        return [f"{name} is missing: this folder is not release {version} as shipped"], [], 0
    rows = listed(record)
    if not rows:
        return [f"{name} lists no files"], [], 0
    problems = []
    for rel, (size, digest) in sorted(rows.items()):
        path = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(path):
            problems.append(f"{rel} is missing")
        elif os.path.getsize(path) != size:
            problems.append(f"{rel} has {os.path.getsize(path):,} bytes; the release has {size:,}")
        elif sha256(path) != digest:
            problems.append(f"{rel} differs from the release (SHA-256)")
    extra = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for n in files:
            rel = os.path.relpath(os.path.join(folder, n), root).replace(os.sep, "/")
            if rel not in rows and rel != name and not n.endswith(".pyc"):
                extra.append(rel)
    return problems, sorted(extra), len(rows)
