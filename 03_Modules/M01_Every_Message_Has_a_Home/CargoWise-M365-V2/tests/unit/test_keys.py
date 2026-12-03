"""Action key: layout, hash, label, business IDs (Design 3.3, ADR-002)."""

import base64
import hashlib
import re
from typing import Any

import pytest

from emh.domain import keys
from emh.domain.enums import CategoryCode, Effect
from emh.domain.errors import DomainError

WI = "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f"


def test_tuple_layout_is_length_prefixed_utf8() -> None:
    raw = keys.canonical_tuple(("ab", "c"))
    assert raw == b"\x00\x00\x00\x02ab\x00\x00\x00\x01c"
    assert keys.canonical_tuple(("ab", "c")) != keys.canonical_tuple(("a", "bc"))


def test_matches_the_published_example(examples: dict[str, Any]) -> None:
    ex = examples["action.v1"]
    k = ex["key"]
    key = keys.ActionKey(Effect(k["effect"]), k["business_id"], k["target_instance"], k["window_id"])
    assert key.key_hash() == ex["key_hash"]
    assert key.tuple_b64() == ex["canonical_tuple_b64"]
    assert key.label() == ex["key_label"]
    assert key.label()[14] == "5"  # UUID version 5
    assert key.key_hash() == hashlib.sha256(base64.b64decode(ex["canonical_tuple_b64"])).hexdigest()


def test_round_trip_and_refusals() -> None:
    key = keys.ActionKey(Effect.QUOTE_REMIND, "quote:Q-0042|reminder:21", "OCEAN-IMPORT-HOU01", "none")
    assert keys.ActionKey.from_tuple_b64(key.tuple_b64()) == key
    with pytest.raises(DomainError) as e1:
        keys.decode_tuple(b"\x00\x00\x00\x05ab")
    assert e1.value.code == "key.truncated"
    with pytest.raises(DomainError) as e2:
        keys.canonical_tuple(("",))
    assert e2.value.code == "key.empty_field"
    with pytest.raises(DomainError) as e3:
        keys.canonical_tuple(("x" * 1025,))
    assert e3.value.code == "key.field_too_long"
    with pytest.raises(DomainError) as e4:
        keys.canonical_tuple(("\ud800",))  # a lone surrogate is not UTF-8
    assert e4.value.code == "key.encoding"
    with pytest.raises(DomainError):
        keys.ActionKey.from_tuple_b64("not*base64")
    three = base64.b64encode(keys.canonical_tuple(("a", "b", "c"))).decode()
    with pytest.raises(DomainError) as e5:
        keys.ActionKey.from_tuple_b64(three)
    assert e5.value.code == "key.arity"


def test_key_has_exactly_four_fields() -> None:
    """Rule version, payload, person, attempt, runner, lease, Graph ID, subject and body stay out of the key."""
    assert keys.KEY_FIELDS == ("effect", "business_id", "target_instance", "window_id")


def test_check_stored_names_each_mismatch() -> None:
    key = keys.ActionKey(Effect.CATEGORY_SET, f"workitem:{WI}|wait:1|cat:TW", "OCEAN-IMPORT-HOU01", "none")
    other = keys.ActionKey(Effect.CATEGORY_SET, f"workitem:{WI}|wait:2|cat:TW", "OCEAN-IMPORT-HOU01", "none")
    assert keys.check_stored(key, key.key_hash(), key.tuple_b64(), key.label()) == []
    errors = keys.check_stored(key, other.key_hash(), other.tuple_b64(), other.label())
    assert errors == [
        "tuple does not encode the key",
        "key_hash is not SHA-256 of the tuple",
        "key_label is not the UUIDv5 of the tuple",
    ]


def test_business_ids() -> None:
    assert keys.category_id(WI, 2, CategoryCode.W1) == f"workitem:{WI}|wait:2|cat:W1"
    assert keys.list_create_id(WI) == f"workitem:{WI}"
    assert keys.list_revision_id(WI, 3) == f"workitem:{WI}|rev:3"
    assert keys.quote_reminder_id("Q-0042", 21) == "quote:Q-0042|reminder:21"
    # A folder keeps its key across template versions: version 2 renames through the map and creates nothing twice.
    assert (
        keys.template_folder_id("ocean-import-clerk", client="CUS-KEL", purpose="po")
        == "template:ocean-import-clerk|client:CUS-KEL|purpose:po"
    )
    assert keys.template_folder_id("ocean-import-clerk", area="20") == "template:ocean-import-clerk|area:20"
    assert keys.template_category_id("ocean-import-clerk", CategoryCode.HR) == "template:ocean-import-clerk|category:HR"
    assert keys.job_fact_id("S900000010", "eta", "2026-11-20T14:00") == "job:S900000010|eta:2026-11-20T14:00"
    assert keys.folder_move_id(WI, 1) == f"workitem:{WI}|filing:1"
    assert keys.folder_move_reverse_id(WI, 1) == f"workitem:{WI}|filing:1|reverse"
    assert keys.draft_id(WI, 1) == f"workitem:{WI}|draft:1"
    assert keys.escalation_id(WI, 2) == f"workitem:{WI}|escalation:2"
    doc = "ab" * 32
    assert keys.edocs_attach_id("S900000010", doc) == f"job:S900000010|doc:{doc}"
    assert keys.teams_post_id(WI, 1) == f"workitem:{WI}|post:1"


def test_every_builder_fits_its_effect_pattern() -> None:
    from emh.domain.model import BID_PATTERNS

    doc = "cd" * 32
    built = {
        Effect.CATEGORY_SET: keys.category_id(WI, 1, CategoryCode.TW),
        Effect.LIST_CREATE: keys.list_create_id(WI),
        Effect.LIST_REVISE: keys.list_revision_id(WI, 2),
        Effect.QUOTE_REMIND: keys.quote_reminder_id("Q-0042", 7),
        Effect.FOLDER_ENSURE: keys.template_folder_id("ocean-import-clerk", client="CUS-KEL", purpose="shipments"),
        Effect.CATEGORY_ENSURE: keys.template_category_id("ocean-import-clerk", CategoryCode.OD),
        Effect.FOLDER_MOVE: keys.folder_move_id(WI, 3),
        Effect.FOLDER_MOVE_REVERSE: keys.folder_move_reverse_id(WI, 3),
        Effect.DRAFT_CREATE: keys.draft_id(WI, 1),
        Effect.ESCALATE: keys.escalation_id(WI, 1),
        Effect.EDOCS_ATTACH: keys.edocs_attach_id("S900000010", doc),
        Effect.TEAMS_POST: keys.teams_post_id(WI, 2),
    }
    for effect, bid in built.items():
        pattern = next(p for effects, p in BID_PATTERNS.items() if effect in effects)
        assert re.fullmatch(pattern.removeprefix("^").removesuffix("$"), bid), (effect, bid)
    covered = set().union(*BID_PATTERNS)
    assert covered == set(Effect), set(Effect) - covered  # every effect has a business-ID pattern (EM09 U7)


@pytest.mark.parametrize(
    ("call", "code"),
    [
        (lambda: keys.category_id("not-a-uuid", 1, CategoryCode.W1), "bid.workitem"),
        (lambda: keys.category_id(WI, 1000, CategoryCode.W1), "bid.wait_cycle"),
        (lambda: keys.list_revision_id(WI, 0), "bid.revision"),
        (lambda: keys.quote_reminder_id("q 42", 7), "bid.quote"),
        (lambda: keys.quote_reminder_id("Q-1", 400), "bid.reminder_day"),
        (lambda: keys.template_folder_id("ocean-import-clerk"), "bid.folder"),
        (lambda: keys.template_folder_id("ocean-import-clerk", area="5"), "bid.area"),
        (lambda: keys.template_folder_id("ocean-import-clerk", client="cus kel"), "bid.client"),
        (lambda: keys.template_folder_id("ocean-import-clerk", area="20", purpose="Open"), "bid.purpose"),
        (lambda: keys.template_folder_id("ocean-import-clerk", area="99"), "bid.area"),
        (lambda: keys.template_folder_id("X", area="20"), "bid.template"),
        (lambda: keys.template_category_id("Ocean Import", CategoryCode.W1), "bid.template"),
        (lambda: keys.folder_move_id(WI, 0), "bid.filing"),
        (lambda: keys.draft_id(WI, 1000), "bid.draft"),
        (lambda: keys.escalation_id(WI, 10), "bid.escalation"),
        (lambda: keys.edocs_attach_id("S900000010", "not-a-hash"), "bid.edocs"),
        (lambda: keys.teams_post_id("S900000010", 1), "bid.workitem"),
        (lambda: keys.teams_post_id(WI, 0), "bid.post"),
        (lambda: keys.job_fact_id("S900000010", "eta", "2026 11 20"), "bid.job_fact"),
        (lambda: keys.job_fact_id("s9", "eta", "x"), "bid.job_fact"),
    ],
)
def test_business_id_refusals(call: Any, code: str) -> None:
    with pytest.raises(DomainError) as exc:
        call()
    assert exc.value.code == code
