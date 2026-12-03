"""The lost-response fakes behave like their targets (Design 3.4, 5.6): refusals, reads and several matches.

The two-process tests drive the fakes in child processes; this file covers every fake path in the test process too.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from effects_support import CASES, FOLDER, MAILBOX, WORKITEM, intended, payload

from emh.adapters.fakes.targets import EdocsTarget, FakeLayout, FakeWorld, targets
from emh.domain.enums import Effect
from emh.ports.effects import CallRejectedError, ReadKind
from emh.templates.drift import drift
from emh.templates.plan import Planned


@pytest.fixture
def world(tmp_path: Path) -> Iterator[FakeWorld]:
    w = FakeWorld(tmp_path / "world.sqlite")
    yield w
    w.db.close()


def _read(world: FakeWorld, effect: Effect, **extra: object) -> ReadKind:
    return targets(world)[effect].read(intended(effect), payload(effect, **extra)).kind


def test_a_fault_plan_needs_a_known_kind(world: FakeWorld) -> None:
    with pytest.raises(ValueError, match="sometimes"):
        world.plan(Effect.DRAFT_CREATE, "sometimes")


def test_every_fake_reads_absent_before_its_effect(world: FakeWorld) -> None:
    world.set_labels(MAILBOX, WORKITEM, ["W2"])  # the removal is not done
    starts = {Effect.FOLDER_MOVE: "inbox", Effect.FOLDER_MOVE_REVERSE: FOLDER}  # nor the move, nor its reversal (C4)
    extras = {
        Effect.FOLDER_RENAME: {"folder_label": "nothing"},
        Effect.LIST_REVISE: {"item_label": "nothing"},
        Effect.SCORECARD_MAIL_SEND: {"draft_label": "nothing"},
    }
    for effect in CASES:
        if effect in starts:
            world.put_message(MAILBOX, WORKITEM, starts[effect])
        kind = _read(world, effect, **extras.get(effect, {}))
        assert kind is (ReadKind.UNREADABLE if effect is Effect.SCORECARD_MAIL_SEND else ReadKind.ABSENT), effect


def test_a_move_of_an_unknown_message_is_refused_and_unreadable(world: FakeWorld) -> None:
    t = targets(world)[Effect.FOLDER_MOVE]
    with pytest.raises(CallRejectedError, match="404"):
        t.call(intended(Effect.FOLDER_MOVE), payload(Effect.FOLDER_MOVE))
    assert t.read(intended(Effect.FOLDER_MOVE), payload(Effect.FOLDER_MOVE)).kind is ReadKind.UNREADABLE


def test_a_master_category_name_is_unique(world: FakeWorld) -> None:
    t = targets(world)[Effect.CATEGORY_ENSURE]
    t.call(intended(Effect.CATEGORY_ENSURE), payload(Effect.CATEGORY_ENSURE))
    with pytest.raises(CallRejectedError, match="409"):
        t.call(intended(Effect.CATEGORY_ENSURE), payload(Effect.CATEGORY_ENSURE))


def test_folders_refuse_a_sibling_name_and_a_rename_without_one_folder(world: FakeWorld) -> None:
    t = targets(world)[Effect.FOLDER_ENSURE]
    t.call(intended(Effect.FOLDER_ENSURE), payload(Effect.FOLDER_ENSURE))
    with pytest.raises(CallRejectedError, match="409"):
        t.call(intended(Effect.FOLDER_ENSURE), payload(Effect.FOLDER_ENSURE))
    with pytest.raises(CallRejectedError, match="404"):
        t.call(intended(Effect.FOLDER_RENAME), payload(Effect.FOLDER_RENAME, folder_label="nothing"))
    label = intended(Effect.FOLDER_ENSURE)["key_label"]
    targets(world)[Effect.FOLDER_RENAME].call(intended(Effect.FOLDER_RENAME), payload(Effect.FOLDER_RENAME, folder_label=label))
    assert _read(world, Effect.FOLDER_RENAME, folder_label=label) is ReadKind.PRESENT
    world.db.execute("INSERT INTO folder (mailbox, parent, name, prop) VALUES (?, 'x', 'copy', ?)", (MAILBOX, label))
    assert t.read(intended(Effect.FOLDER_ENSURE), payload(Effect.FOLDER_ENSURE)).kind is ReadKind.SEVERAL
    assert _read(world, Effect.FOLDER_RENAME, folder_label=label) is ReadKind.SEVERAL


def test_several_drafts_items_and_documents_are_an_incident(world: FakeWorld) -> None:
    for effect in (Effect.DRAFT_CREATE, Effect.LIST_CREATE, Effect.EDOCS_ATTACH):
        t = targets(world)[effect]
        t.call(intended(effect), payload(effect))
        world.db.execute("UPDATE faults SET remaining = 0")
        t.call(intended(effect), payload(effect))  # the second create a reconcile must never make
        assert t.read(intended(effect), payload(effect)).kind is ReadKind.SEVERAL, effect
    assert EdocsTarget.simulation == "SIMULATION"


def test_a_send_needs_one_unsent_draft_and_reads_its_sent_copy(world: FakeWorld) -> None:
    send = targets(world)[Effect.SCORECARD_MAIL_SEND]
    draft_label = intended(Effect.SCORECARD_MAIL_DRAFT)["key_label"]
    with pytest.raises(CallRejectedError, match="404"):
        send.call(intended(Effect.SCORECARD_MAIL_SEND), {"draft_label": draft_label})
    targets(world)[Effect.SCORECARD_MAIL_DRAFT].call(intended(Effect.SCORECARD_MAIL_DRAFT), {})
    send.call(intended(Effect.SCORECARD_MAIL_SEND), {"draft_label": draft_label})
    assert send.read(intended(Effect.SCORECARD_MAIL_SEND), {"draft_label": draft_label}).kind is ReadKind.PRESENT
    world.db.execute("INSERT INTO draft (mailbox, token, sent) VALUES (?, ?, 1)", (MAILBOX, draft_label))
    assert send.read(intended(Effect.SCORECARD_MAIL_SEND), {"draft_label": draft_label}).kind is ReadKind.SEVERAL


def test_a_revision_needs_one_unchanged_item(world: FakeWorld) -> None:
    revise = targets(world)[Effect.LIST_REVISE]
    item_label = intended(Effect.LIST_CREATE)["key_label"]
    with pytest.raises(CallRejectedError, match="404"):
        revise.call(intended(Effect.LIST_REVISE), payload(Effect.LIST_REVISE, item_label=item_label))
    targets(world)[Effect.LIST_CREATE].call(intended(Effect.LIST_CREATE), payload(Effect.LIST_CREATE))
    revise.call(intended(Effect.LIST_REVISE), payload(Effect.LIST_REVISE, item_label=item_label))
    with pytest.raises(CallRejectedError, match="412"):  # a second identical revision is refused: safe to repeat
        revise.call(intended(Effect.LIST_REVISE), payload(Effect.LIST_REVISE, item_label=item_label))
    assert _read(world, Effect.LIST_REVISE, item_label=item_label) is ReadKind.PRESENT


def test_a_scorecard_with_another_digest_reads_absent(world: FakeWorld) -> None:
    t = targets(world)[Effect.SCORECARD_PUBLISH]
    t.call(intended(Effect.SCORECARD_PUBLISH), payload(Effect.SCORECARD_PUBLISH, digest="old"))
    assert _read(world, Effect.SCORECARD_PUBLISH) is ReadKind.ABSENT
    assert world.file_digest("nowhere") is None and world.folder_of(MAILBOX, "nothing") is None


def test_a_missing_folder_is_drift(world: FakeWorld) -> None:
    planned = [Planned(Effect.FOLDER_ENSURE, "template:ocean-import-clerk|area:30", "30 Carriers and agents", "inbox")]
    assert [line.kind for line in drift(planned, MAILBOX, FakeLayout(world))] == ["missing"]
