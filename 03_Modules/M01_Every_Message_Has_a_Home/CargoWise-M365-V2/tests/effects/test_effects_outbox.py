"""The outbox (Design 3.4, rules 1 and 2; 5.10): admission by mode, stage and tenant acceptance; one row per key."""

import datetime as dt
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from effects_support import CASES, EVERYTHING, T0, intended, payload, proposal

from emh.adapters.sql.sqlite import SqliteStore
from emh.domain.enums import SCORECARD_EFFECTS, Effect, Mode, Stage
from emh.effects.outbox import Admission, admit, record
from emh.ports.store import DuplicateKeyError, StoredAction, StoreError

ALL = frozenset(CASES)


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


@pytest.mark.parametrize("mode", [Mode.REPORT, Mode.SHADOW])
def test_report_and_shadow_record_shadow_rows_except_the_scorecard(mode: Mode) -> None:
    admission = Admission(mode, frozenset(Stage), ALL)
    for effect in CASES:
        row = admit(proposal(effect), admission)
        expected = "intended" if effect in SCORECARD_EFFECTS else "shadow"
        assert (row["status"], row["mode"], row["calls"], "stage" in row) == (expected, mode.value, 0, False)


def test_limited_admits_only_switched_on_stages() -> None:
    l1 = Admission(Mode.LIMITED, frozenset({Stage.L1}), ALL)
    assert admit(proposal(Effect.CATEGORY_SET), l1)["stage"] == "L1"
    assert admit(proposal(Effect.CATEGORY_SET), l1)["status"] == "intended"
    assert admit(proposal(Effect.DRAFT_CREATE), l1)["status"] == "shadow"
    assert admit(proposal(Effect.DRAFT_CREATE), l1)["stage"] == "L2"  # recorded in shadow, its stage named
    assert admit(proposal(Effect.FOLDER_ENSURE), l1)["status"] == "shadow"
    assert admit(proposal(Effect.LIST_CREATE), l1)["status"] == "intended"  # no stage: the List projection switch
    assert admit(proposal(Effect.EDOCS_ATTACH), l1)["status"] == "shadow"  # eDocs writes only in `write` (ENT2)


def test_an_effect_without_acceptance_stays_in_shadow() -> None:
    no_drafts = Admission(Mode.WRITE, frozenset(Stage), ALL - {Effect.DRAFT_CREATE})
    assert admit(proposal(Effect.DRAFT_CREATE), no_drafts)["status"] == "shadow"
    assert admit(proposal(Effect.EDOCS_ATTACH), no_drafts)["status"] == "intended"


def test_teams_posts_always_stay_in_shadow() -> None:
    row = dict(proposal(Effect.LIST_CREATE))
    from emh.domain.keys import ActionKey

    key = ActionKey(Effect.TEAMS_POST, row["key"]["business_id"] + "|post:1", row["key"]["target_instance"], "none")
    row |= {"key": key.as_dict(), "key_hash": key.key_hash(), "canonical_tuple_b64": key.tuple_b64(), "key_label": key.label()}
    admission = Admission(Mode.WRITE, frozenset(Stage), ALL | {Effect.TEAMS_POST})
    assert admit(row, admission)["status"] == "shadow"


def test_record_inserts_once_and_reports_the_status_the_key_holds(store: SqliteStore) -> None:
    assert record(store, proposal(Effect.CATEGORY_SET), {}, EVERYTHING, at=T0) == "intended"
    assert record(store, proposal(Effect.CATEGORY_SET), {}, EVERYTHING, at=T0) == "intended"
    shadow = Admission(Mode.SHADOW, frozenset(), ALL)
    assert record(store, proposal(Effect.DRAFT_CREATE), payload(Effect.DRAFT_CREATE), shadow, at=T0) == "shadow"


def test_a_shadow_row_is_promoted_when_the_mode_allows_its_effect(store: SqliteStore) -> None:
    shadow = Admission(Mode.SHADOW, frozenset(), ALL)
    limited = Admission(Mode.LIMITED, frozenset({Stage.L1}), ALL)
    later = T0 + dt.timedelta(days=14)
    assert record(store, proposal(Effect.CATEGORY_SET), {}, shadow, at=T0) == "shadow"
    assert record(store, proposal(Effect.CATEGORY_SET), {}, limited, at=later) == "intended"
    got = store.get(intended(Effect.CATEGORY_SET)["key_hash"])
    assert got is not None and (got.row["status"], got.row["mode"], got.row["stage"]) == ("intended", "limited", "L1")
    # a shadow decision never demotes a row that is already on its way
    assert record(store, proposal(Effect.CATEGORY_SET), {}, shadow, at=later) == "intended"


class _VanishingStore:
    """A store that reports a duplicate and then finds no row: a store fault, raised, never hidden."""

    def __init__(self, promote_wins: bool = False, *, row: Mapping[str, Any] | None = None) -> None:
        self.promote_wins = promote_wins
        self.row = row

    def insert(self, row: Mapping[str, Any], payload: Mapping[str, Any]) -> None:  # noqa: ARG002 - the protocol signature
        raise DuplicateKeyError(row["key_hash"])

    def get(self, key_hash: str) -> StoredAction | None:  # noqa: ARG002 - the protocol signature
        return None if self.row is None else StoredAction(self.row, {}, None)

    def promote(self, key_hash: str, *, mode: str, stage: str | None, payload: Mapping[str, Any], at: dt.datetime) -> bool:  # noqa: ARG002 - the protocol signature
        if self.row is not None:
            self.row = dict(self.row) | {"status": "published"}
        return self.promote_wins


def test_a_duplicate_without_a_row_is_a_store_fault() -> None:
    with pytest.raises(StoreError, match="without a row"):
        record(_VanishingStore(), proposal(Effect.CATEGORY_SET), {}, EVERYTHING, at=T0)  # type: ignore[arg-type]


def test_a_lost_promotion_reports_what_the_other_writer_left() -> None:
    lost = _VanishingStore(row=proposal(Effect.CATEGORY_SET))
    assert record(lost, proposal(Effect.CATEGORY_SET), {}, EVERYTHING, at=T0) == "published"  # type: ignore[arg-type]
