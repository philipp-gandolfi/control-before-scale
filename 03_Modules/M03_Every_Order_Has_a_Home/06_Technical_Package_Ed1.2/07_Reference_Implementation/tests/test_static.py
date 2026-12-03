"""The domain reads no clock, no randomness and no network, and has no runtime dependency."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "eoh"
FILES = sorted(SRC.rglob("*.py"))
FORBIDDEN_CALLS = {("datetime", "now"), ("datetime", "utcnow"), ("datetime", "today"), ("date", "today"), ("time", "time"), ("time", "monotonic")}
FORBIDDEN_MODULES = {"random", "secrets", "socket", "urllib", "http", "requests", "httpx", "subprocess"}


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(SRC)))
def test_no_clock_randomness_or_network(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            assert (node.value.id, node.attr) not in FORBIDDEN_CALLS, f"{path.name}: {node.value.id}.{node.attr}"
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for name in names:
                assert name.split(".")[0] not in FORBIDDEN_MODULES, f"{path.name} imports {name}"


@pytest.mark.parametrize("path", [p for p in FILES if "contracts" not in p.parts], ids=lambda p: str(p.relative_to(SRC)))
def test_only_the_contract_layer_may_use_jsonschema(path):
    assert "jsonschema" not in path.read_text(encoding="utf-8")
