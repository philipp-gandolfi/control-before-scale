"""Fixtures of the filing tests: a SQL store that is closed even when a test fails."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from emh.adapters.fakes.targets import FakeWorld
from emh.adapters.sql.sqlite import SqliteStore


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


@pytest.fixture
def world(tmp_path: Path) -> Iterator[FakeWorld]:
    w = FakeWorld(tmp_path / "world.sqlite")
    yield w
    w.db.close()
