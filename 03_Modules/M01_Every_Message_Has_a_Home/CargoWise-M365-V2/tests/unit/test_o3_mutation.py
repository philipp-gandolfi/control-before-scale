"""Tests for the survivors of the first mutation run of C1 v4 (O3; MUTANTS.md lists every survivor).

Each test pins a behavior the earlier tests left open: the stable code of each domain error, the exact bounds of
ranges, the values the domain builds (outcomes, candidates, windows, references, the read-model index) and the
problem lists of the domain validators. The free text of a domain error is not pinned: callers and tests match on
its code only (errors.py). Only synthetic MODEL data is used.
"""

import base64
import copy
import datetime as dt
import io
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from emh.domain import client_tier, facts, keys, linking, quotes, validators, window
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.enums import (
    CategoryCode,
    CheckDigit,
    ClientTier,
    Effect,
    Evidence,
    JobResolution,
    Location,
    MessageClass,
    RefKind,
    ReviewReason,
    State,
    Tier,
    Trust,
)
from emh.domain.errors import DomainError
from emh.domain.facts import Fact, FactKind, Outcome
from emh.domain.model import WorkItem
from emh.domain.normalize import ConfusableTable, normalize_for_recognition
from emh.domain.readmodel import JobFacts, ReadModelIndex
from emh.domain.refs import awb, iso6346, labeled
from emh.domain.refs.cw_job import JobNumberFormat
from emh.domain.refs.labeled import LabelSet
from emh.domain.refs.recognize import Candidate, Recognizer
from emh.domain.rules import MessageFeatures, RuleSet, When, classify

HOU = BranchCalendar.from_contract(
    {"time_zone": "America/Chicago", "business_days": ["Mon", "Tue", "Wed", "Thu", "Fri"], "opens": "08:00", "closes": "17:00"}
)

WI = "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f"
JOB, JOB2, JOB3 = "S900000001", "S900000002", "S900000003"
T0 = dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)
K = FactKind
ZWSP, BOM = chr(0x200B), chr(0xFEFF)


def code_of(call: Callable[[], object]) -> str:
    with pytest.raises(DomainError) as exc:
        call()
    return exc.value.code


def at(minutes: int) -> dt.datetime:
    return T0 + dt.timedelta(minutes=minutes)


def due(days: int) -> dt.datetime:
    return T0 + dt.timedelta(days=days)


# ---------------------------------------------------------------- stable codes


TWO_FIELDS = keys.canonical_tuple(("a", "b"))
CODES: list[tuple[str, Callable[[], object], str]] = [
    (
        "tier: unknown override",
        lambda: client_tier.apply_overrides({}, {"CUS-X": client_tier.Override(ClientTier.A, "x")}),
        "tier.override",
    ),
    ("tier: override without reason", lambda: client_tier.Override(ClientTier.A, "  "), "tier.override"),
    ("tier: negative volume", lambda: client_tier.assign_tiers({"CUS-X": -1}), "tier.volume"),
    ("tier: prefix clients differ", lambda: client_tier.folder_prefixes({"CUS-X": 1}, {}), "tier.prefix"),
    ("tier: three thresholds", lambda: client_tier.check_thresholds([0.5, 0.8, 0.95]), "tier.thresholds"),
    ("tier: equal thresholds", lambda: client_tier.check_thresholds([0.5, 0.5, 0.95, 0.99]), "tier.thresholds"),
    ("key: effect not an Effect", lambda: keys.ActionKey("category_set", "b", "t", "none"), "key.effect"),
    ("key: not base64", lambda: keys.ActionKey.from_tuple_b64("!!!!"), "key.base64"),
    ("key: arity", lambda: keys.ActionKey.from_tuple_b64(base64.b64encode(TWO_FIELDS).decode()), "key.arity"),
    ("key: lone surrogate", lambda: keys.canonical_tuple((chr(0xD800),)), "key.encoding"),
    ("key: empty field", lambda: keys.canonical_tuple(("",)), "key.empty_field"),
    ("key: field too long", lambda: keys.canonical_tuple(("x" * (keys.MAX_FIELD_BYTES + 1),)), "key.field_too_long"),
    ("key: truncated prefix", lambda: keys.decode_tuple(b"\x00\x00"), "key.truncated"),
    ("key: truncated field", lambda: keys.decode_tuple(b"\x00\x00\x00\x05ab"), "key.truncated"),
    ("key: stored field not UTF-8", lambda: keys.decode_tuple(b"\x00\x00\x00\x01\xff"), "key.encoding"),
    ("bid: work item", lambda: keys.draft_id("NOT-A-UUID", 1), "bid.workitem"),
    ("bid: wait cycle", lambda: keys.category_id(WI, 1000, CategoryCode.W1), "bid.wait_cycle"),
    ("bid: revision", lambda: keys.list_revision_id(WI, 0), "bid.revision"),
    ("bid: quote number", lambda: keys.quote_reminder_id("q-1", 7), "bid.quote"),
    ("bid: reminder day", lambda: keys.quote_reminder_id("Q-1", 365), "bid.reminder_day"),
    ("bid: template", lambda: keys.template_category_id("X", CategoryCode.W1), "bid.template"),
    ("bid: folder", lambda: keys.template_folder_id("ocean-import-clerk"), "bid.folder"),
    ("bid: area", lambda: keys.template_folder_id("ocean-import-clerk", area="5"), "bid.area"),
    ("bid: area 99", lambda: keys.template_folder_id("ocean-import-clerk", area="99"), "bid.area"),
    ("bid: client", lambda: keys.template_folder_id("ocean-import-clerk", client="cus"), "bid.client"),
    ("bid: purpose", lambda: keys.template_folder_id("ocean-import-clerk", client="CUS-X", purpose="1 PO"), "bid.purpose"),
    ("bid: filing", lambda: keys.folder_move_id(WI, 1000), "bid.filing"),
    ("bid: post", lambda: keys.teams_post_id(WI, 1000), "bid.post"),
    ("bid: escalation", lambda: keys.escalation_id(WI, 10), "bid.escalation"),
    ("bid: edocs", lambda: keys.edocs_attach_id(JOB, "0" * 63), "bid.edocs"),
    ("bid: job fact", lambda: keys.job_fact_id(JOB, "ETA", "x"), "bid.job_fact"),
    ("bid: job fact value", lambda: keys.job_fact_id(JOB, "eta", "a b"), "bid.job_fact"),
    ("confusables: one column", lambda: ConfusableTable.from_lines(["0041"], "18.0.0"), "confusables.format"),
    ("confusables: not hex", lambda: ConfusableTable.from_lines(["00G1 ; 0061"], "18.0.0"), "confusables.format"),
    (
        "confusables: two-code-point source",
        lambda: ConfusableTable.from_lines(["0041 0042 ; 0061"], "18.0.0"),
        "confusables.format",
    ),
    (
        "quote: expires before sent",
        lambda: quotes.reminder_dates(dt.date(2026, 12, 2), dt.date(2026, 12, 1), [7], calendar=HOU, before_end_business_days=2),
        "quote.validity",
    ),
    (
        "quote: reminder day 0",
        lambda: quotes.reminder_dates(dt.date(2026, 12, 1), dt.date(2027, 6, 1), [0], calendar=HOU, before_end_business_days=2),
        "quote.reminders",
    ),
    (
        "quote: reminder day 365",
        lambda: quotes.reminder_dates(dt.date(2026, 12, 1), dt.date(2027, 6, 1), [365], calendar=HOU, before_end_business_days=2),
        "quote.reminders",
    ),
    (
        "quote: duplicate day",
        lambda: quotes.reminder_dates(
            dt.date(2026, 12, 1), dt.date(2027, 6, 1), [7, 7], calendar=HOU, before_end_business_days=2
        ),
        "quote.reminders",
    ),
    ("window: alias zone", lambda: window.zone("US/Central"), "window.zone"),
    ("window: naive", lambda: window.window_id(dt.datetime(2026, 12, 1, 9), "America/Chicago", "day"), "window.naive"),  # noqa: DTZ001
    ("window: week 53 of 2027", lambda: window.parse("2027-W53@America/Chicago"), "window.week"),
    ("window: no such day", lambda: window.parse("2026-02-30@America/Chicago"), "window.day"),
    ("window: format", lambda: window.parse("2026-12@America/Chicago"), "window.format"),
]


@pytest.mark.parametrize(("call", "code"), [(c, k) for _, c, k in CODES], ids=[n for n, _, _ in CODES])
def test_every_domain_error_has_its_stable_code(call: Callable[[], object], code: str) -> None:
    assert code_of(call) == code


def test_the_code_comes_before_the_free_text() -> None:
    exc = DomainError("window.week", "for people")
    assert (exc.code, str(exc)) == ("window.week", "window.week: for people")
    assert window.check("2027-W53@America/Chicago")[0].startswith("window.week: ")


# ---------------------------------------------------------------- bounds of ranges


def test_business_id_counters_reach_their_upper_bound() -> None:
    assert keys.category_id(WI, 0, CategoryCode.W1).endswith("|wait:0|cat:W1")
    assert keys.category_id(WI, 999, CategoryCode.W1).endswith("|wait:999|cat:W1")
    assert code_of(lambda: keys.category_id(WI, -1, CategoryCode.W1)) == "bid.wait_cycle"
    assert keys.list_revision_id(WI, 1).endswith("|rev:1")
    assert keys.list_revision_id(WI, 999_999).endswith("|rev:999999")
    assert code_of(lambda: keys.list_revision_id(WI, 1_000_000)) == "bid.revision"
    assert keys.quote_reminder_id("Q-1", 1) == "quote:Q-1|reminder:1"
    assert keys.quote_reminder_id("Q-1", 364) == "quote:Q-1|reminder:364"
    assert code_of(lambda: keys.quote_reminder_id("Q-1", 0)) == "bid.reminder_day"
    assert keys.folder_move_id(WI, 999).endswith("|filing:999")
    assert keys.folder_move_reverse_id(WI, 1).endswith("|filing:1|reverse")
    assert keys.draft_id(WI, 999).endswith("|draft:999")
    assert keys.teams_post_id(WI, 999).endswith("|post:999")
    assert keys.escalation_id(WI, 9).endswith("|escalation:9")
    assert code_of(lambda: keys.draft_id(WI, 0)) == "bid.draft"


def test_a_key_field_may_have_exactly_the_maximum_bytes() -> None:
    longest = "x" * keys.MAX_FIELD_BYTES
    assert keys.canonical_tuple((longest,)) == keys.MAX_FIELD_BYTES.to_bytes(4, "big") + longest.encode()
    assert keys.decode_tuple(keys.canonical_tuple((longest, "b"))) == (longest, "b")


def test_a_key_field_must_be_a_string() -> None:
    with pytest.raises(TypeError):
        keys.ActionKey(Effect.CATEGORY_SET, 5, "t", "none")


def test_reminder_days_run_from_1_to_364_and_a_quote_may_expire_on_its_sending_day() -> None:
    sent = dt.date(2026, 12, 1)
    assert quotes.reminder_dates(sent, sent, [7], calendar=HOU, before_end_business_days=2) == []
    end = sent + dt.timedelta(days=400)
    assert [r.on for r in quotes.reminder_dates(sent, end, [364, 1], calendar=HOU, before_end_business_days=2)] == [
        sent + dt.timedelta(days=1),
        sent + dt.timedelta(days=364),
        HOU.business_days_before(end, 2),  # ENT28
    ]


def test_client_tier_folder_ranks_follow_volume_before_code() -> None:
    a = ClientTier.A
    assert client_tier.folder_prefixes({"CUS-A": 10, "CUS-B": 20}, {"CUS-A": a, "CUS-B": a}) == {"CUS-B": "A1", "CUS-A": "A2"}
    assert client_tier.folder_prefixes({"CUS-B": 5, "CUS-A": 5}, {"CUS-A": a, "CUS-B": a}) == {"CUS-A": "A1", "CUS-B": "A2"}


# ---------------------------------------------------------------- the fact machine


def run(item: WorkItem, *steps: Fact) -> WorkItem:
    for i, fact in enumerate(steps):
        item, _ = facts.apply(item, fact, at(i))
    return item


ASSIGN = Fact(K.OWNER_ASSIGNED)
THEY = Fact(K.INBOUND_REQUEST, due_at=due(1))
WE = Fact(K.OUR_REQUEST_SEEN, tier=Tier.W2, due_at=due(2))


def test_every_outcome_names_its_fact_and_whether_it_applied(make_item: Callable[..., WorkItem]) -> None:
    new = make_item()
    waiting = run(new, ASSIGN, WE)
    client_waits = run(new, ASSIGN, THEY)
    pod, bill = "POD", "BILL_OF_LADING"
    cases = [
        (new, Fact(K.OUT_OF_OFFICE), Outcome(K.OUT_OF_OFFICE, False, "never_close")),
        (new, Fact(K.PERSON_CONFIRMED), Outcome(K.PERSON_CONFIRMED, False, "no_effect_in_state")),
        (client_waits, Fact(K.DEADLINE_PASSED), Outcome(K.DEADLINE_PASSED, False, "overdue_is_a_projection")),
        (
            waiting,
            Fact(K.REQUESTED_ATTACHMENT, document_type=pod, requested_type=bill),
            Outcome(K.REQUESTED_ATTACHMENT, False, "other_document"),
        ),
        (
            waiting,
            Fact(K.READMODEL_CLEARED, document_type=pod, requested_type=bill),
            Outcome(K.READMODEL_CLEARED, False, "other_document"),
        ),
        (waiting, Fact(K.NOT_YET, due_at=due(3)), Outcome(K.NOT_YET, True, "not_yet_reset")),
        (waiting, Fact(K.DEADLINE_PASSED), Outcome(K.DEADLINE_PASSED, True, "transition")),
    ]
    for item, fact, expected in cases:
        after, outcome = facts.apply(item, fact, at(9))
        assert outcome == expected, fact
        assert (after == item) is not expected.applied
    reset = run(waiting, *[Fact(K.NOT_YET, due_at=due(3))] * 3)
    escalated, outcome = facts.apply(reset, Fact(K.NOT_YET, due_at=due(4)), at(9))
    assert outcome == Outcome(K.NOT_YET, True, "fourth_not_yet") and escalated.state is State.ESCALATED
    after, outcomes = facts.apply_message(waiting, [Fact(K.PERSON_CONFIRMED), Fact(K.OUT_OF_OFFICE)], at(9))
    assert after == waiting
    assert outcomes == [Outcome(K.PERSON_CONFIRMED, False, "outranked"), Outcome(K.OUT_OF_OFFICE, False, "never_close")]


def test_moves_clear_or_set_tier_and_deadline(make_item: Callable[..., WorkItem]) -> None:
    waiting = run(make_item(), ASSIGN, WE)
    reset = run(waiting, Fact(K.NOT_YET, due_at=due(5)))
    assert reset.due_at == due(5) and reset.tier is Tier.W2 and reset.not_yet_resets == 1
    done = run(waiting, Fact(K.READMODEL_CLEARED, document_type="POD", requested_type="POD"))
    assert (done.state, done.tier, done.due_at) == (State.DONE, None, None)
    answered = run(make_item(), ASSIGN, THEY, Fact(K.FIRST_SENT_REPLY))
    assert (answered.state, answered.tier, answered.due_at) == (State.ANSWERED, None, None)
    # an assigned item may still carry a tier and a deadline; noise clears both
    busy = make_item(**{"class": "noise_auto_reply"}, state="assigned", tier="W2", due_at="2026-12-01T15:00:00+00:00")
    noise = run(busy, Fact(K.NOISE_SIGNAL))
    assert (noise.state, noise.tier, noise.due_at) == (State.NOISE, None, None)


def test_history_keeps_every_transition_in_order(make_item: Callable[..., WorkItem]) -> None:
    item = run(make_item(), ASSIGN, THEY, Fact(K.FIRST_SENT_REPLY))
    assert [(h.from_, h.to, h.fact) for h in item.history or []] == [
        (State.NEW, State.ASSIGNED, "owner_assigned"),
        (State.ASSIGNED, State.WAITING_ON_US, "inbound_request"),
        (State.WAITING_ON_US, State.ANSWERED, "first_sent_reply"),
    ]


def test_review_and_wait_facts_need_their_fields(make_item: Callable[..., WorkItem]) -> None:
    assigned = run(make_item(), ASSIGN)
    review = run(assigned, Fact(K.SENT_TO_REVIEW, review_reason=ReviewReason.NO_MATCH, due_at=due(1)))
    cases = [
        (assigned, Fact(K.SENT_TO_REVIEW, review_reason=ReviewReason.NO_MATCH), "facts.review"),
        (assigned, Fact(K.SENT_TO_REVIEW, due_at=due(1)), "facts.review"),
        (assigned, Fact(K.OUR_REQUEST_SEEN, tier=Tier.TW, due_at=due(1)), "facts.tier"),
        (assigned, Fact(K.OUR_REQUEST_SEEN, due_at=due(1)), "facts.tier"),
        (review, Fact(K.REVIEW_CLOSED), "facts.closure"),
    ]
    for item, fact, code in cases:
        assert code_of(lambda item=item, fact=fact: facts.apply(item, fact, at(5))) == code


# ---------------------------------------------------------------- keys


def test_a_tuple_with_characters_outside_base64_is_refused_as_base64() -> None:
    good = keys.ActionKey(Effect.CATEGORY_SET, "b", "t", "none").tuple_b64()
    assert code_of(lambda: keys.ActionKey.from_tuple_b64(good + "!")) == "key.base64"
    assert code_of(lambda: keys.ActionKey.from_tuple_b64("AAAA" + ZWSP)) == "key.base64"


# ---------------------------------------------------------------- normalization


def test_confusable_table_lines() -> None:
    table = ConfusableTable.from_lines(
        [BOM + "0041 ; 0072 006E", "# a comment", "", "0042 ;\t0062\t;\tMA\t# with a type column"], "18.0.0"
    )
    assert table.mapping == {"A": "rn", "B": "b"}
    assert (table.unicode_version, table.sha256) == ("18.0.0", "")
    assert code_of(lambda: ConfusableTable.from_lines(["X041 ; 0061"], "18.0.0")) == "confusables.format"


def test_skeleton_maps_every_character() -> None:
    table = ConfusableTable.from_lines(["0430 ; 0061", "03BF ; 006F"], "18.0.0")
    assert table.skeleton(chr(0x0430) + "b" + chr(0x03BF)) == "abo"


def test_a_target_with_a_format_character_loses_it() -> None:
    table = ConfusableTable.from_lines([f"03A9 ; 004F {ord(ZWSP):04X}"], "18.0.0")
    norm = normalize_for_recognition(chr(0x03A9) + "1", table)
    assert (norm.text, norm.confusable, norm.folded) == ("O1", True, True)


# ---------------------------------------------------------------- recognizers


def test_check_digits_need_ascii_digits_in_place() -> None:
    arabic_indic = "".join(chr(0x0660 + d) for d in (1, 2, 3, 4, 5, 6, 7))
    with pytest.raises(ValueError, match=r"^need seven ASCII digits$"):
        awb.check_digit(arabic_indic)
    with pytest.raises(ValueError, match=r"^need 4 letters and 6 digits$"):
        iso6346.check_digit("ABCUX12345")
    assert awb.check_digit("1234567") == 1234567 % 7


def test_letter_values_skip_the_multiples_of_eleven() -> None:
    expected = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [10, *range(12, 22), *range(23, 33), *range(34, 39)], strict=True))
    assert iso6346._letter_values() == expected == iso6346.LETTER_VALUES


def test_job_number_format_matches_only_its_pattern() -> None:
    fmt = JobNumberFormat()
    assert fmt.matches(JOB)
    assert not fmt.matches("HELLO")
    assert not fmt.matches("S9" + "".join(chr(0x0660 + d) for d in range(8)))


def test_bill_labels_strip_only_a_real_prefix() -> None:
    assert labeled.canonical(RefKind.HBL, "HBL12") == "HBL12"  # too short to be a bill after its label
    assert labeled.canonical(RefKind.HBL, "HBL123") == "123"
    assert labeled.canonical(RefKind.HBL, "HBL-ABC") == "HBLABC"  # no digit after the label
    assert labeled.canonical(RefKind.MBL, "MBL-LM-850013") == "LM850013"
    assert labeled.canonical(RefKind.PO, "HBL123") == "HBL123"


def test_the_longest_label_wins() -> None:
    labels = LabelSet({RefKind.HBL: ("HB", "HB-1")})
    assert labels.find("HB-1234 5") == [(RefKind.HBL, "234")]
    assert LabelSet().find("HOUSE BILL HBL-HOU-26-5401") == [(RefKind.HBL, "HOU265401")]


def test_recognizer_candidates_are_exact_values(index: ReadModelIndex) -> None:
    container = "ZXQU3805277"
    check = iso6346.validate(container)
    assert Recognizer().recognize("AWB 176-12345675", Location.NEW) == [
        Candidate(RefKind.AWB, "176-12345675", Location.NEW, False, False, CheckDigit.PASSED)
    ]
    assert Recognizer().recognize(f"{JOB.lower()} and {container.lower()}", Location.SUBJECT) == [
        Candidate(RefKind.CW_JOB, JOB, Location.SUBJECT, True, False, CheckDigit.NOT_APPLICABLE),
        Candidate(RefKind.CONTAINER, container, Location.SUBJECT, True, False, check),
    ]
    # a bill number with its own label glued on is found through the read model, without the label
    assert Recognizer(index=index).recognize("HBLHOU265401", Location.NEW) == [
        Candidate(RefKind.HBL, "HOU265401", Location.NEW, False, False, CheckDigit.NOT_APPLICABLE)
    ]


# ---------------------------------------------------------------- the read-model index


SNAPSHOT_SHA = "ab" * 32
READMODEL = {
    "schema_version": "readmodel.v1",
    "environment": "fixture",
    "snapshot": {"exported_at": "2026-11-20T12:00:00Z", "row_counts": {"jobs": 2, "organizations": 0}, "sha256": SNAPSHOT_SHA},
    "jobs": [
        {"job_number": "S900000901", "status": "closed", "customer_org_code": "CUS-OLD", "containers": ["MSKU0000001"]},
        {
            "job_number": "S900000902",
            "status": "open",
            "customer_org_code": "CUS-AAA",
            "carrier_org_code": "CAR-BBB",
            "party_org_codes": ["AGT-CCC"],
            "containers": ["mscu1234565"],
            "air_waybills": ["176 1234 5675", "1761234"],
            "purchase_orders": ["PO 45-001/A"],
            "supplier_invoice_references": ["INV-77/1"],
            "house_bill_of_lading": "HBL-HOU-26-9901",
            "master_bill_of_lading": "MBL-LM-990001",
        },
    ],
}


def test_the_index_holds_every_value_of_open_jobs_and_the_job_numbers_of_all() -> None:
    index = ReadModelIndex.build(READMODEL)
    assert index.snapshot_sha256 == SNAPSHOT_SHA
    assert index.jobs == {
        "S900000901": JobFacts("S900000901", False, frozenset({"CUS-OLD"})),
        "S900000902": JobFacts("S900000902", True, frozenset({"CUS-AAA", "CAR-BBB", "AGT-CCC"})),
    }
    only = frozenset({"S900000902"})
    assert {k: dict(v) for k, v in index.by_kind.items()} == {
        RefKind.CW_JOB: {"S900000901": frozenset({"S900000901"}), "S900000902": only},
        RefKind.CONTAINER: {"MSCU1234565": only},
        RefKind.AWB: {"176-12345675": only, "1761234": only},
        RefKind.PO: {"PO45001A": only},
        RefKind.INVOICE: {"INV771": only},
        RefKind.HBL: {"HOU269901": only},
        RefKind.MBL: {"LM990001": only},
    }
    assert index.match(RefKind.AWB, "176-12345675") == only and index.match(RefKind.PO, "PO45001") == frozenset()
    assert index.is_party("S900000902", "AGT-CCC") and not index.is_party("S900000999", "AGT-CCC")


# ---------------------------------------------------------------- the link rule


def ref(index: ReadModelIndex, kind: RefKind, value: str, location: Location = Location.NEW, **kw: Any) -> linking.Reference:
    check = CheckDigit.NOT_APPLICABLE if kind in (RefKind.CW_JOB, RefKind.PO) else CheckDigit.PASSED
    return linking.resolve(Candidate(kind, value, location, False, False, check), index, **kw)


def decide(index: ReadModelIndex, refs: list[linking.Reference], **kw: Any) -> linking.LinkDecision:
    args: dict[str, Any] = {"thread_parent_job": None, "trust": Trust.PASSED, "high_risk": False, "sender_org": None}
    return linking.decide(refs, index=index, **(args | kw))


def unknown_container() -> str:
    first = "MSKU123456"
    return first + str(iso6346.check_digit(first))


def test_a_resolved_reference_keeps_its_value_and_its_contract_form(index: ReadModelIndex) -> None:
    r = ref(index, RefKind.CW_JOB, JOB)
    assert (r.value_norm, r.resolved_job, r.readmodel_matches, r.matched_jobs) == (JOB, JOB, 1, frozenset({JOB}))
    assert r.as_contract() == {
        "kind": "cw_job",
        "value_norm": JOB,
        "location": "new",
        "evidence": "E2",
        "folded": False,
        "check_digit": "not_applicable",
        "readmodel_matches": 1,
        "resolved_job": JOB,
    }
    several = linking.Reference(
        RefKind.CONTAINER,
        "ZXQU3805277",
        Location.NEW,
        Evidence.E2,
        False,
        CheckDigit.PASSED,
        2,
        None,
        False,
        frozenset({JOB2, JOB}),
    )
    assert several.as_contract()["matched_jobs"] == [JOB, JOB2]


def test_two_named_jobs_are_ambiguous_even_beside_an_unknown_job_number(index: ReadModelIndex) -> None:
    refs = [ref(index, RefKind.CW_JOB, JOB), ref(index, RefKind.CW_JOB, JOB2), ref(index, RefKind.CW_JOB, "S909999999")]
    d = decide(index, refs)
    assert (d.job_resolution, d.review_reason) == (JobResolution.AMBIGUOUS, ReviewReason.SEVERAL_MATCHES)


def test_corroborating_tokens_of_two_jobs_are_ambiguous(index: ReadModelIndex) -> None:
    c1 = next(iter(v for v, jobs in index.by_kind[RefKind.CONTAINER].items() if jobs == {JOB}))
    c2 = next(iter(v for v, jobs in index.by_kind[RefKind.CONTAINER].items() if jobs and JOB not in jobs))
    d = decide(index, [ref(index, RefKind.CONTAINER, c1), ref(index, RefKind.CONTAINER, c2)])
    assert d == linking.LinkDecision(JobResolution.AMBIGUOUS, None, None, ReviewReason.SEVERAL_MATCHES, None)


def test_the_party_profile_needs_a_party_kind_at_e2(index: ReadModelIndex) -> None:
    party = next(iter(index.jobs[JOB].parties))
    container = next(iter(v for v, jobs in index.by_kind[RefKind.CONTAINER].items() if jobs == {JOB}))
    subject_job = ref(index, RefKind.CW_JOB, JOB, Location.SUBJECT)  # E3: never a party token
    d = decide(index, [subject_job], sender_org=party)
    assert d == linking.LinkDecision(JobResolution.NONE, None, JOB, ReviewReason.CORROBORATING_REFERENCE_ONLY, None)
    quoted = ref(index, RefKind.CONTAINER, container, Location.QUOTED)  # a party kind, but no evidence
    d = decide(index, [quoted], sender_org=party)
    assert d == linking.LinkDecision(JobResolution.NONE, None, JOB, ReviewReason.QUOTE_ONLY_REFERENCE, None)
    d = decide(index, [ref(index, RefKind.CONTAINER, container)], sender_org=party)
    assert d == linking.LinkDecision(JobResolution.NONE, None, JOB, ReviewReason.PARTY_PROFILE_SUGGESTION, "party_corroborated")


def test_tokens_only_in_attachments_say_so(index: ReadModelIndex) -> None:
    container = next(iter(v for v, jobs in index.by_kind[RefKind.CONTAINER].items() if jobs == {JOB}))
    po = next(iter(v for v, jobs in index.by_kind[RefKind.PO].items() if jobs == {JOB}))
    refs = [
        ref(index, RefKind.CONTAINER, container, Location.ATTACHMENT_NAME),
        ref(index, RefKind.PO, po, Location.ATTACHMENT_TEXT),
    ]
    d = decide(index, refs)
    assert d == linking.LinkDecision(JobResolution.NONE, None, JOB, ReviewReason.ATTACHMENT_ONLY_REFERENCE, None)


def test_an_unknown_token_counts_only_in_the_message_own_text(index: ReadModelIndex) -> None:
    unknown = unknown_container()
    assert decide(index, [ref(index, RefKind.CONTAINER, unknown)]).review_reason is ReviewReason.NO_MATCH
    assert decide(index, [ref(index, RefKind.CONTAINER, unknown, Location.SUBJECT)]).review_reason is ReviewReason.NO_MATCH
    quoted = decide(index, [ref(index, RefKind.CONTAINER, unknown, Location.QUOTED)])
    assert quoted == linking.LinkDecision(JobResolution.NONE, None, None, None, None)


# ---------------------------------------------------------------- the work item contract


def linked(make_item: Callable[..., WorkItem], **extra: Any) -> dict[str, Any]:
    token = {
        "kind": "cw_job",
        "value_norm": JOB,
        "location": "new",
        "evidence": "E2",
        "folded": False,
        "check_digit": "not_applicable",
        "readmodel_matches": 1,
        "resolved_job": JOB,
    }
    return make_item(references=[token], job=JOB, job_resolution="resolved", **extra).to_obj()


def token(
    kind: str, value: str, *, evidence: str = "E2", matches: int = 1, resolved: str | None = JOB, **kw: Any
) -> dict[str, Any]:
    out = {
        "kind": kind,
        "value_norm": value,
        "location": "new",
        "evidence": evidence,
        "folded": False,
        "check_digit": "not_applicable" if kind == "cw_job" else "passed",
        "readmodel_matches": matches,
        "resolved_job": resolved,
    }
    return out | kw


def test_a_link_needs_its_job_number_at_e2(make_item: Callable[..., WorkItem]) -> None:
    item = linked(make_item)
    item["references"] = [token("cw_job", JOB, evidence="none")]
    with pytest.raises(ValidationError, match="a link needs a job number at E2 with one match"):
        WorkItem.from_obj(item)
    item["references"] = [token("container", "ZXQU3805277")]
    with pytest.raises(ValidationError, match="a link needs a job number at E2 with one match"):
        WorkItem.from_obj(item)


def test_every_problem_of_a_linked_item_is_named(make_item: Callable[..., WorkItem]) -> None:
    base = linked(make_item)
    assert validators.workitem_domain(base) == []
    cases = [
        (token("container", "ZXQU3805277", evidence="none", folded=True), "a linked item carries a folded reference"),
        (token("cw_job", "S909999999", matches=0, resolved=None), "an E2 job number does not name exactly one job"),
        (token("cw_job", JOB2), "a job number resolved to a different job than its text"),
        (
            token("container", "ZXQU3805277", matches=2, resolved=None, matched_jobs=[JOB2, JOB3]),
            "a token with several matches does not list the linked job among them",
        ),
        (token("container", "ZXQU3805277", resolved=JOB2), "resolved tokens name more than one job"),
    ]
    for extra, problem in cases:
        item = copy.deepcopy(base)
        item["references"].append(extra)
        assert validators.workitem_domain(item) == [problem]
    item = copy.deepcopy(base)
    item["thread"] = {"parent_job": JOB}
    assert validators.workitem_domain(item) == []


def test_every_problem_of_a_work_item_history_is_named(make_item: Callable[..., WorkItem]) -> None:
    base = make_item().to_obj()
    delivery = base["deliveries"][0]
    other = delivery | {"mailbox_code": "OCEAN-EXPORT-HOU01"}
    assert validators.workitem_domain(base | {"deliveries": [delivery, other]}) == []
    assert validators.workitem_domain(base | {"deliveries": [delivery, delivery]}) == ["duplicate delivery"]
    step = {"at": "2026-11-30T15:00:00+00:00"}
    to_done = [
        step | {"from": "new", "to": "assigned", "fact": "owner_assigned"},
        step | {"from": "assigned", "to": "waiting_on_us", "fact": "inbound_request"},
        step | {"from": "waiting_on_us", "to": "answered", "fact": "first_sent_reply"},
        step | {"from": "answered", "to": "done", "fact": "person_marked_answered"},
    ]
    by_phone = [*to_done[:2], step | {"from": "waiting_on_us", "to": "done", "fact": "answered_by_phone"}]
    done = base | {"state": "done"}

    def closed(method: str) -> dict[str, Any]:
        return {"method": method, "at": "2026-11-30T16:00:00+00:00"}

    assert validators.workitem_domain(done | {"history": by_phone, "closure": closed("person_answered_by_phone")}) == []
    assert validators.workitem_domain(done | {"history": to_done, "closure": closed("person_answered_by_phone")}) == [
        "a phone closure without its transition"
    ]
    assert validators.workitem_domain(done | {"history": by_phone, "closure": closed("person_confirmed")}) == [
        "a phone transition without the phone closure"
    ]
    assert validators.workitem_domain(base | {"history": to_done[:1]}) == ["history does not end in the current state"]


def test_an_event_may_correct_another_event_but_not_itself(examples: dict[str, Any]) -> None:
    event = dict(examples["event.v1"])
    assert validators.event_domain(event | {"corrects_event_id": "cw-model-000000002"}) == []
    assert validators.event_domain(event | {"corrects_event_id": event["event_id"]}) == ["an event cannot correct itself"]


def test_config_opening_hours_must_not_be_empty() -> None:
    cfg = {"calendar": {"time_zone": "America/Chicago", "opens": "08:00", "closes": "08:00"}, "mailboxes": [{"code": "A1"}]}
    assert validators.config_domain(cfg) == ["opens is not before closes"]


def test_scorecard_rows_at_their_bounds(examples: dict[str, Any], catalog: dict[str, Any]) -> None:
    card = copy.deepcopy(examples["scorecard.v1"])
    row = card["rows"][0]
    row.update(metric="share_linked_to_job", numerator=5, denominator=5)  # the minimum group; a share of exactly one
    assert validators.scorecard_domain(card, catalog) == []
    row.update(numerator=6)
    assert validators.scorecard_domain(card, catalog) == ["numerator above denominator"]
    row.update(metric="status_inquiries_per_shipment")  # a declared ratio may exceed one (C6 v1, decision 210)
    assert validators.scorecard_domain(card, catalog) == []
    misspelt = copy.deepcopy(catalog)
    next(m for m in misspelt["metrics"] if m["name"] == "share_linked_to_job")["unit"] = "Share"
    row.update(metric="share_linked_to_job")
    assert validators.scorecard_domain(card, misspelt) == ["numerator above denominator"]  # fails closed
    row.update(numerator=1, metric="no_such_metric")
    assert validators.scorecard_domain(card, catalog) == ["metric no_such_metric is not in the catalog"]
    row.update(numerator=9, metric="no_such_metric")  # an unknown metric is one finding, whatever its counts
    assert validators.scorecard_domain(card, catalog) == ["metric no_such_metric is not in the catalog"]
    row.update(metric="share_linked_to_job", suppressed=True, numerator=None, denominator=None)
    assert validators.scorecard_domain(card, catalog) == []  # a suppressed row has no counts to bound


def test_every_problem_of_a_template_is_named(template: dict[str, Any]) -> None:
    assert validators.template_domain(template) == []

    def problems(change: Callable[[dict[str, Any]], object]) -> list[str]:
        t = copy.deepcopy(template)
        change(t)
        return validators.template_domain(t)

    quotes_area = template["areas"][1]
    assert quotes_area["name"] == "20 Quotes"
    assert problems(lambda t: t["calendar"].update(opens="08:00", closes="08:00")) == ["opens is not before closes"]
    assert problems(lambda t: t["areas"][0].update(name="Clients")) == ["area 10 name does not start with its code"]
    assert problems(lambda t: t["quotes"].update(reminders_days=[21, 7, 28])) == ["reminder days are not in order"]
    assert problems(lambda t: t["client_tier"].update(thresholds=[0.5, 0.5, 0.95, 0.99])) == [
        "client tier thresholds do not rise"
    ]
    assert problems(lambda t: t["waiting"]["they_wait"].update(A="two_business_days")) == [
        "a larger client waits longer than a smaller one"
    ]
    assert problems(lambda t: t["waiting"].update(tier_shift={"B": 0, "C": 0, "D": 0, "E": 0})) == []  # a missing tier is 0
    assert problems(lambda t: t["routing"].update(unclear="99 Personal")) == [
        "route unclear -> 99 Personal names no managed folder of the template"
    ]
    assert problems(lambda t: t["routing"].update(quote_or_rate_request="20 Quotes/29 Lost")) == [
        "route quote_or_rate_request -> 20 Quotes/29 Lost names no managed folder of the template"
    ]
    assert problems(lambda t: t["areas"][1]["children"].append(dict(quotes_area["children"][0]))) == [
        "20 Quotes: child names and purposes must be unique"
    ]
    assert problems(lambda t: t["client_folder"]["children"].append(dict(template["client_folder"]["children"][0]))) == [
        "client folder: child names and purposes must be unique"
    ]
    assert problems(lambda t: t["archive"].update(move_to_archive_after_days={"until_edocs": 365, "after_edocs": 365})) == []


# ---------------------------------------------------------------- windows


class _NoOffset(dt.tzinfo):
    """A time zone that cannot say its offset: the instant is not aware."""

    def utcoffset(self, _d: dt.datetime | None) -> None:
        return None

    def dst(self, _d: dt.datetime | None) -> None:
        return None

    def tzname(self, _d: dt.datetime | None) -> str:
        return "unknown"


def test_an_instant_without_an_offset_is_not_aware() -> None:
    assert (
        code_of(lambda: window.window_id(dt.datetime(2026, 12, 1, 9, tzinfo=_NoOffset()), "America/Chicago", "day"))
        == "window.naive"
    )


def test_a_day_window_is_a_day() -> None:
    w = window.parse("2026-12-01@America/Chicago")
    assert w == window.Window("day", dt.date(2026, 12, 1), "America/Chicago")
    assert w is not None and w.days == 1 and w.ident() == "2026-12-01@America/Chicago"


# ---------------------------------------------------------------- rules


RULES = {
    "schema_version": "rules.v1",
    "ruleset": "model-rules",
    "version": "2026-11-28.1",
    "rules": [
        {
            "id": "scanned-documents",
            "priority": 10,
            "when": {"attachment_flag_any": ["image_only"]},
            "then": {"class": "document_received"},
        },
        {"id": "any-attachment", "priority": 20, "when": {"has_attachments": True}, "then": {"class": "document_requested"}},
    ],
}


def test_attachment_flags_match_only_when_one_is_present() -> None:
    ruleset = RuleSet.model_validate_json(json.dumps(RULES))
    verdict = classify(ruleset, MessageFeatures(language="en", attachment_flags=("image_only", "tnef")))
    assert verdict.message_class is MessageClass.DOCUMENT_RECEIVED
    verdict = classify(ruleset, MessageFeatures(language="en", attachment_flags=("tnef",)))
    assert verdict.message_class is MessageClass.UNCLEAR
    assert not When.model_validate_json('{"has_attachments": true}').empty()
    assert not When.model_validate_json('{"attachment_flag_any": ["tnef"]}').empty()


def test_rules_are_read_as_utf8_whatever_the_locale(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The rule files carry Spanish and French phrases; the platform's default text encoding must not matter.

    Checked twice: in a child process with the C locale and UTF-8 mode off, where the default is ASCII, and here, with
    pathlib's default (`io.text_encoding`, which `Path.read_text` asks when no encoding is given) set to ASCII.
    """
    path = tmp_path / "rules.yaml"
    phrase = "d" + chr(0xF3) + "nde est" + chr(0xE1)
    rule = {"id": "where-is", "priority": 1, "when": {"new_part_any": [phrase]}, "then": {"class": "status_inquiry"}}
    path.write_text(json.dumps(RULES | {"rules": [rule]}, ensure_ascii=False), encoding="utf-8")
    script = (
        "import sys; from pathlib import Path; from emh.domain.rules import RuleSet; "
        "print(RuleSet.load(Path(sys.argv[1])).rules[0].id)"
    )
    env = os.environ | {
        "LC_ALL": "C",
        "LANG": "C",
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
        "PYTHONPATH": os.pathsep.join(sys.path),
    }
    done = subprocess.run([sys.executable, "-c", script, str(path)], env=env, capture_output=True, text=True, check=False)  # noqa: S603
    assert (done.returncode, done.stdout.strip()) == (0, "where-is"), done.stderr
    monkeypatch.setattr(io, "text_encoding", lambda encoding, stacklevel=2: "ascii" if encoding is None else encoding)  # noqa: ARG005
    with pytest.raises(UnicodeDecodeError):
        path.read_text()  # the patched default is ASCII
    assert RuleSet.load(path).rules[0].when.new_part_any == [phrase]
