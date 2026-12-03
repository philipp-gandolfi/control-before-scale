"""The writers the app wires (C7): only the tenant-tested effects of EMH_WRITERS, the locator through the work item's
delivery hash, category names from the template, and the draft's text composed again from the read model."""

import hashlib
from collections.abc import Iterator
from pathlib import Path

import pytest
from app_support import MAILBOX
from graph_write_fake import DRIVE
from test_app_settings import ENV

from emh.adapters.graph import writers as w
from emh.adapters.sql.sqlite import SqliteStore
from emh.app import writers
from emh.app.settings import from_env
from emh.domain.enums import Effect, Mode, Stage
from emh.ports.effects import CallRejectedError

WORKITEM = "7f3c1a2b-4d5e-4f60-8a71-0b2c3d4e5f60"
COPY = "AAMkAGI-MODEL-copy-1"
DEPARTED = {"event": "vessel_departed", "at": "2026-12-01T08:00:00Z"}
JOB = {"job_number": "S900000010", "eta": "2026-12-14T00:00:00Z", "milestones": [DEPARTED]}
CONFIG = {"mailboxes": [{"code": MAILBOX, "team_code": "HOU01-OI"}]}


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    h = hashlib.sha256(COPY.encode("utf-8")).hexdigest()
    s.put_workitem(
        WORKITEM,
        {"workitem_id": WORKITEM, "job": JOB["job_number"], "deliveries": [{"mailbox_code": MAILBOX, "immutable_id_hash": h}]},
    )
    s.remember(MAILBOX, COPY)
    s.remember(MAILBOX, COPY)  # the second write of the same locator is the same row
    yield s
    s.close()


def test_the_writer_settings_open_limited_and_write_only_with_a_writer() -> None:
    s = from_env(ENV | {"EMH_WRITERS": "category.set, draft.create", "EMH_STAGES": "L1", "EMH_MODE": "limited"})
    assert (s.writers, s.stages, s.mode, s.scorecard_drive) == (
        frozenset({Effect.CATEGORY_SET, Effect.DRAFT_CREATE}), frozenset({Stage.L1}), Mode.LIMITED, None
    )  # fmt: skip
    drive = from_env(ENV | {"EMH_WRITERS": "scorecard.publish", "EMH_SCORECARD_DRIVE": DRIVE, "EMH_MODE": "write"})
    assert drive.scorecard_drive == DRIVE and drive.mode is Mode.WRITE
    assert from_env(ENV).writers == frozenset()


def test_the_locator_finds_the_copy_through_the_delivery_hash_and_nothing_else(store: SqliteStore) -> None:
    locate = writers.locator(store)
    assert locate(MAILBOX, WORKITEM) == COPY
    assert locate("HOU01-OCEAN-EXPORT", WORKITEM) is None
    unread = "11111111-0000-4000-8000-000000000000"  # a delivery in the mailbox whose copy V2 never read: no locator
    store.put_workitem(unread, {"workitem_id": unread, "deliveries": [{"mailbox_code": MAILBOX, "immutable_id_hash": "a" * 64}]})
    assert locate(MAILBOX, unread) is None
    assert locate(MAILBOX, "00000000-0000-4000-8000-000000000000") is None
    assert store.locate(MAILBOX, "0" * 64) is None


def test_the_draft_text_is_composed_again_from_the_read_model_and_refused_without_its_job(store: SqliteStore) -> None:
    compose = writers.composer(store, CONFIG, {"jobs": [JOB]}, "https://track.example.com/s")
    action = {"key": {"business_id": f"workitem:{WORKITEM}|draft:1", "target_instance": MAILBOX}}
    text = compose(action, {"text_id": "status.v1", "language": "es"})
    assert "S900000010" in text and "vessel departed" in text and text.endswith("HOU01-OI")
    with pytest.raises(CallRejectedError, match="no longer known"):
        writers.composer(store, CONFIG, {"jobs": []}, "https://track.example.com/s")(action, {})
    with pytest.raises(CallRejectedError, match="payment_field"):  # the portal hint names a bank: refused, as at proposal
        writers.composer(store, CONFIG, {"jobs": [JOB]}, "https://bank.example.com/s")(action, {})


def test_only_the_tenant_tested_effects_get_a_writer() -> None:
    base = from_env(
        ENV | {"EMH_WRITERS": "category.set,folder.move,draft.create,scorecard.publish", "EMH_SCORECARD_DRIVE": DRIVE}
    )
    wired = writers.targets(
        base, lambda: "MODEL-token", locate=lambda _c, _w: None, names={}, compose=None, clock=lambda: 0.0, transport=None
    )
    assert set(wired) == {Effect.CATEGORY_SET, Effect.FOLDER_MOVE, Effect.SCORECARD_PUBLISH}  # no composer: no draft writer
    composed = writers.targets(
        base, lambda: "x", locate=lambda _c, _w: None, names={}, compose=lambda _a, _p: "MODEL", clock=lambda: 0.0
    )
    assert isinstance(composed[Effect.DRAFT_CREATE], w.DraftWriter) and isinstance(
        composed[Effect.SCORECARD_PUBLISH], w.ScorecardFileWriter
    )
    assert (
        writers.targets(from_env(ENV), lambda: "x", locate=lambda _c, _w: None, names={}, compose=None, clock=lambda: 0.0) == {}
    )
    no_drive = from_env(ENV | {"EMH_WRITERS": "category.set"})
    assert set(writers.targets(no_drive, lambda: "x", locate=lambda _c, _w: None, names={}, compose=None, clock=lambda: 0.0)) == {
        Effect.CATEGORY_SET
    }
    assert writers.category_names({"categories": [{"code": "W1", "name": "W1 Waiting 1 day", "color": "preset1"}]}) == {
        "W1": "W1 Waiting 1 day"
    }
    assert writers.category_names({}) == {}
