"""Property tests from Engineering Standard v2, section 3, with hypothesis (O1).

Each test states a property for every input its strategies can draw. The `ci` profile in `tests/conftest.py`
derandomizes, runs a fixed number of examples per test and sets a deadline, so every run tests the same cases, and
a failure prints its shrunk example with a reproduction blob. Explicit `@example`s pin the cases a property must
always see: the boundary minutes of the tricky days, a refused step, and one path into every state of the fact
machine. `--hypothesis-profile=dev` runs more examples with the example database.
"""

import dataclasses
import datetime as dt
import string
from collections.abc import Callable
from pathlib import Path

import pytest
from hypothesis import event, example, given
from hypothesis import strategies as st

from emh import contracts
from emh.domain import facts, keys, linking, window
from emh.domain.enums import (
    CheckDigit,
    ClosureMethod,
    Effect,
    Evidence,
    HighRiskReason,
    JobResolution,
    Location,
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
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs import awb, iso6346
from emh.domain.refs.recognize import Candidate, Recognizer
from emh.domain.states import TRANSITIONS

# The hand-picked alphabet of C1 v3 (separators, umlauts, CJK, invisible and wide characters, an emoji), and any
# Unicode text: hypothesis's text never contains surrogates, so every field is valid UTF-8.
ALPHABET = string.ascii_letters + string.digits + "|:@-_ ./" + "äöü\u00dféñ漢字" + "\u200b\u00a0" + "😀"
FIELD = st.text(alphabet=ALPHABET, min_size=1, max_size=24) | st.text(min_size=1, max_size=24)
RARELY = st.integers(0, 9).map(lambda n: n == 0)  # a flag that is mostly off, as in mail


# ---------------------------------------------------------------- action key


@given(effect=st.sampled_from(list(Effect)), parts=st.tuples(FIELD, FIELD, FIELD), field=st.integers(0, 2))
def test_key_equality_sensitivity_and_no_shifting(effect: Effect, parts: tuple[str, str, str], field: int) -> None:
    key = keys.ActionKey(effect, *parts)
    twin = keys.ActionKey(effect, *parts)
    assert key == twin and key.key_hash() == twin.key_hash() and key.label() == twin.label()
    assert keys.ActionKey.from_tuple_b64(key.tuple_b64()) == key
    # each single field changes the hash
    changed = list(parts)
    changed[field] += "x"
    assert keys.ActionKey(effect, *changed).key_hash() != key.key_hash()
    # moving characters between neighbouring fields never collides
    a, b = parts[0], parts[1]
    if len(a) > 1:
        shifted = keys.ActionKey(effect, a[:-1], a[-1] + b, parts[2])
        assert shifted.key_hash() != key.key_hash()


# ---------------------------------------------------------------- windows


ZONES = [  # canonical only, with half-hour offsets and both hemispheres
    "America/Chicago",
    "Europe/Zurich",
    "America/New_York",
    "Asia/Kolkata",
    "America/Sao_Paulo",
    "America/St_Johns",
    "Australia/Sydney",
]
# hypothesis takes naive bounds and attaches the zone itself
FROM, UNTIL = dt.datetime(2026, 1, 1), dt.datetime(2027, 12, 31, 23, 59, 59, 999_999)  # noqa: DTZ001
INSTANTS = st.datetimes(min_value=FROM, max_value=UNTIL, timezones=st.just(dt.UTC))


@given(at=INSTANTS, zone=st.sampled_from(ZONES))
def test_window_matches_the_local_iso_calendar(at: dt.datetime, zone: str) -> None:
    local = at.astimezone(window.zone(zone))
    year, week, _ = local.isocalendar()
    wid = window.window_id(at, zone, "week")
    assert wid == f"{year:04d}-W{week:02d}@{zone}"
    w = window.parse(wid)
    assert w is not None and w.contains(at)
    day = window.parse(window.window_id(at, zone, "day"))
    assert day is not None and day.contains(at)


TRICKY_DAYS = ["2026-11-01", "2027-03-14", "2026-12-31", "2027-01-03", "2027-01-04"]  # DST end, DST start, week 53


@pytest.mark.parametrize("day", TRICKY_DAYS)
@given(minute=st.integers(min_value=0, max_value=36 * 60 - 1))
@example(minute=0)  # 18:00 the evening before
@example(minute=6 * 60 - 1)  # the last minute before local midnight
@example(minute=6 * 60)  # local midnight
@example(minute=7 * 60 + 30)  # 01:30, the hour that repeats when DST ends
@example(minute=8 * 60 + 30)  # 02:30, the hour that is skipped when DST starts
@example(minute=30 * 60 - 1)  # the last minute of the day
@example(minute=30 * 60)  # the next midnight
@example(minute=36 * 60 - 1)
def test_every_minute_of_a_tricky_day_has_exactly_one_window(day: str, minute: int) -> None:
    zone = "America/Chicago"
    first = dt.datetime.fromisoformat(day).replace(tzinfo=window.zone(zone)) - dt.timedelta(hours=6)
    at = first + dt.timedelta(minutes=minute)
    wid = window.window_id(at, zone, "week")
    w = window.parse(wid)
    assert w is not None and w.contains(at)
    neighbours = [
        window.parse(
            f"{(w.first_day + dt.timedelta(days=d)).isocalendar()[0]:04d}-W"
            f"{(w.first_day + dt.timedelta(days=d)).isocalendar()[1]:02d}@{zone}"
        )
        for d in (-7, 7)
    ]
    assert all(n is not None and not n.contains(at) for n in neighbours)


# ---------------------------------------------------------------- check digits


FIRST_TEN = st.builds(
    lambda owner, category, serial: owner + category + serial,
    st.text(string.ascii_uppercase, min_size=3, max_size=3),
    st.sampled_from("UJZ"),
    st.text(string.digits, min_size=6, max_size=6),
)


def _remainder(first_ten: str) -> int:
    return sum((iso6346.LETTER_VALUES[c] if c.isalpha() else int(c)) << i for i, c in enumerate(first_ten)) % 11


@given(first_ten=FIRST_TEN, pos=st.integers(4, 9), delta=st.integers(1, 9))
def test_iso6346_detects_every_single_substitution_unless_a_remainder_is_ten(first_ten: str, pos: int, delta: int) -> None:
    code = first_ten + str(iso6346.check_digit(first_ten))
    assert iso6346.validate(code) is CheckDigit.PASSED
    mutated = code[:pos] + str((int(code[pos]) + delta) % 10) + code[pos + 1 :]  # another serial digit
    if _remainder(code[:10]) != 10 and _remainder(mutated[:10]) != 10:
        assert iso6346.validate(mutated) is CheckDigit.FAILED


@given(prefix=st.integers(0, 999), serial=st.integers(0, 10**7 - 1))
def test_awb_pass_rates_are_one_in_ten_and_one_in_seven(prefix: int, serial: int) -> None:
    """Exactly one of the ten final digits passes, and it is the serial modulo 7. So a random final digit passes
    with probability exactly 1/10, and a random digit from 0 to 6 with exactly 1/7 (the bounds in awb.py)."""
    passing = [d for d in range(10) if awb.validate(f"{prefix:03d}-{serial:07d}{d}") is CheckDigit.PASSED]
    assert passing == [serial % 7]


@given(data=st.data())
def test_a_passed_check_digit_alone_never_links(index: ReadModelIndex, data: st.DataObject) -> None:
    """Containers and air waybills that pass their check digit corroborate; without a job number they never link,
    wherever they stand, however many there are, whatever the thread, the sender and the trust."""
    refs = []
    for _ in range(data.draw(st.integers(1, 3))):
        kind = data.draw(st.sampled_from([RefKind.CONTAINER, RefKind.AWB]))
        value = data.draw(st.sampled_from(sorted(index.by_kind[kind])))
        candidate = Candidate(kind, value, data.draw(st.sampled_from(list(Location))), False, False, CheckDigit.PASSED)
        refs.append(linking.resolve(candidate, index, seen_in_thread=data.draw(st.booleans())))
    parent = data.draw(st.none() | st.sampled_from(sorted(index.jobs)))
    sender = data.draw(st.none() | st.sampled_from(sorted({p for j in index.jobs.values() for p in j.parties})))
    trust = data.draw(st.sampled_from(list(Trust)))
    d = linking.decide(refs, thread_parent_job=parent, trust=trust, high_risk=False, sender_org=sender, index=index)
    assert d.job_resolution is not JobResolution.RESOLVED and d.job is None


# ---------------------------------------------------------------- normalization and linking


CONFUSABLES = Path(__file__).resolve().parents[1] / "fixtures" / "confusables_subset.txt"
TABLE = ConfusableTable.from_lines(CONFUSABLES.read_text(encoding="utf-8").splitlines(), "18.0.0")
INVISIBLE = ["\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad"]


@given(data=st.data())
def test_invisible_or_wide_characters_never_link(index: ReadModelIndex, data: st.DataObject) -> None:
    job = data.draw(st.sampled_from(sorted(index.jobs)))
    how = data.draw(st.sampled_from(["invisible", "unassigned", "fullwidth"]))
    if how == "fullwidth":
        i = data.draw(st.sampled_from([i for i, ch in enumerate(job) if ch.isdigit()]))
        text = job[:i] + chr(ord(job[i]) - ord("0") + 0xFF10) + job[i + 1 :]
    else:
        pos = data.draw(st.integers(1, len(job) - 1))
        inserted = data.draw(st.sampled_from(INVISIBLE)) if how == "invisible" else "\u0378"  # unassigned in 15.1.0
        text = job[:pos] + inserted + job[pos:]
    rec = Recognizer(index=index)
    refs = [linking.resolve(c, index) for c in rec.recognize(f"Status of {text} please", Location.NEW)]
    assert refs, text
    assert all(r.evidence is Evidence.NONE for r in refs)
    d = linking.decide(refs, thread_parent_job=None, trust=Trust.PASSED, high_risk=False, sender_org=None, index=index)
    assert d.job_resolution is not JobResolution.RESOLVED
    assert d.review_reason in (ReviewReason.FOLDED_REFERENCE, ReviewReason.UNASSIGNED_CODE_POINT)
    assert d.job_suggested is None  # folding never suggests a job (EM09 G-C06)
    if "\u0378" in text:
        assert d.review_reason is ReviewReason.UNASSIGNED_CODE_POINT


@given(
    s=st.text(alphabet=ALPHABET, max_size=30) | st.text(max_size=30),
    tail=st.sampled_from(["", "\u200b", "\u0378", "\uff11", "\u0421"]),
)
def test_recognition_normalization_is_idempotent(s: str, tail: str) -> None:
    """The package's own normalization, not just NFKC (EM09 G-C13), with and without the confusables subset."""
    for t in (None, TABLE):
        once = normalize_for_recognition(s + tail, t)
        twice = normalize_for_recognition(once.text, t)
        assert twice.text == once.text, (s, t is None)
        assert not twice.removed_invisible and not twice.unassigned


def _token(index: ReadModelIndex) -> st.SearchStrategy[linking.Reference]:
    """Any reference a message can carry: a known or unknown value, anywhere, sometimes folded or quoted."""
    jobs = sorted(index.jobs)

    def build(kind: RefKind, value: str, location: Location, flags: tuple[bool, bool, bool]) -> linking.Reference:
        folded, unassigned, seen = flags
        check = CheckDigit.NOT_APPLICABLE if kind in (RefKind.CW_JOB, RefKind.PO) else CheckDigit.PASSED
        return linking.resolve(Candidate(kind, value, location, folded, unassigned, check), index, seen_in_thread=seen)

    kinds = [RefKind.CW_JOB, RefKind.CONTAINER, RefKind.AWB, RefKind.PO]
    return st.sampled_from(kinds).flatmap(
        lambda kind: st.builds(
            build,
            st.just(kind),
            st.sampled_from(sorted(index.by_kind[kind]) or jobs) | st.just("S909999999"),
            st.sampled_from(list(Location)),
            st.tuples(RARELY, RARELY, RARELY),
        )
    )


@given(data=st.data())
def test_resolved_implies_the_strict_rule(index: ReadModelIndex, data: st.DataObject) -> None:
    jobs = sorted(index.jobs)
    parties = sorted({p for job in index.jobs.values() for p in job.parties}) or ["CUS-ZZZ"]
    refs = data.draw(st.lists(_token(index), max_size=4))
    if data.draw(st.booleans()):  # a clean job number in the new part: the one case the strict rule may link
        job = data.draw(st.sampled_from(jobs))
        clean = Candidate(RefKind.CW_JOB, job, Location.NEW, False, False, CheckDigit.NOT_APPLICABLE)
        refs.insert(data.draw(st.integers(0, len(refs))), linking.resolve(clean, index))
    parent = data.draw(st.none() | st.sampled_from(jobs))
    trust = data.draw(st.sampled_from([Trust.PASSED, Trust.PASSED, Trust.FAILED, Trust.NONE, Trust.NOT_EVALUATED]))
    high_risk = data.draw(RARELY)
    sender = data.draw(st.none() | st.sampled_from(parties))
    d = linking.decide(refs, thread_parent_job=parent, trust=trust, high_risk=high_risk, sender_org=sender, index=index)
    event(f"decision: {d.job_resolution.value}")
    own = [r for r in refs if r.location not in linking.NEVER_REFERENCE]
    if d.job_resolution is JobResolution.RESOLVED:
        assert trust is Trust.PASSED and not high_risk
        assert any(r.kind is RefKind.CW_JOB and r.evidence is Evidence.E2 and r.resolved_job == d.job for r in own)
        assert {r.resolved_job for r in own if r.resolved_job} == {d.job}
        assert parent in (None, d.job)
        assert not any(r.folded or r.unassigned for r in own)
        # EM09 G-C01: every E2 job number names exactly one job; a token with several matches includes the job.
        assert all(r.readmodel_matches == 1 for r in own if r.kind is RefKind.CW_JOB and r.evidence is Evidence.E2)
        assert all(d.job in r.matched_jobs for r in own if r.readmodel_matches > 1)
    else:
        assert d.job is None
    if d.profile == "party_corroborated":  # EM09 G-C05
        assert trust is Trust.PASSED and not high_risk and parent in (None, d.job_suggested)
    if any(r.folded or r.unassigned for r in own):  # EM09 G-C06
        assert d.job_suggested is None


# ---------------------------------------------------------------- the fact machine


T0 = dt.datetime(2026, 11, 30, 15, 0, tzinfo=dt.UTC)
DOCS = ["POD", "BILL_OF_LADING", "COMMERCIAL_INVOICE"]
DUE = T0 + dt.timedelta(days=1)  # replaced per step, so every deadline lies after its step
HIGH_RISK_REASON, HIGH_RISK_REASONS = ReviewReason.HIGH_RISK_BANK_CHANGE, (HighRiskReason.BANK_CHANGE,)


def _fact_of(kind: FactKind) -> st.SearchStrategy[Fact]:
    """A fact of one kind with the fields that kind carries, as the systems around the machine send them."""
    if kind in (FactKind.REQUESTED_ATTACHMENT, FactKind.READMODEL_CLEARED):
        return st.builds(Fact, st.just(kind), document_type=st.sampled_from(DOCS), requested_type=st.sampled_from(DOCS))
    if kind is FactKind.OUR_REQUEST_SEEN:
        return st.builds(Fact, st.just(kind), tier=st.sampled_from([Tier.W1, Tier.W2, Tier.W4]), due_at=st.just(DUE))
    if kind in (FactKind.NOT_YET, FactKind.INBOUND_REQUEST):
        return st.just(Fact(kind, due_at=DUE))
    if kind is FactKind.SENT_TO_REVIEW:
        return st.sampled_from(
            [
                Fact(kind, review_reason=ReviewReason.NO_MATCH, due_at=DUE),
                Fact(kind, review_reason=HIGH_RISK_REASON, due_at=DUE, risk_reasons=HIGH_RISK_REASONS),
            ]
        )
    if kind is FactKind.REVIEW_CLOSED:
        return st.builds(Fact, st.just(kind), closure=st.sampled_from(list(ClosureMethod)))
    return st.just(Fact(kind))


FACT = st.sampled_from(list(FactKind)).flatmap(_fact_of)
# A hint for the generator only, from the table in facts.py: the facts that move an item on from each state. Half
# of the steps follow it, so a walk leaves `new` and reaches every state within a few steps; the other half offer
# any fact. The hint never decides a result: when the machine refuses a step, the walk only loses its way.
HINT: dict[State, dict[FactKind, State]] = {
    State.NEW: {FactKind.OWNER_ASSIGNED: State.ASSIGNED},
    State.ASSIGNED: {
        FactKind.INBOUND_REQUEST: State.WAITING_ON_US,
        FactKind.OUR_REQUEST_SEEN: State.WAITING_ON_THEM,
        FactKind.SENT_TO_REVIEW: State.REVIEW,
        FactKind.NOISE_SIGNAL: State.NOISE,
    },
    State.WAITING_ON_US: {FactKind.FIRST_SENT_REPLY: State.ANSWERED, FactKind.ANSWERED_BY_PHONE: State.DONE},
    State.ANSWERED: {FactKind.PERSON_MARKED_ANSWERED: State.DONE},
    State.WAITING_ON_THEM: {
        FactKind.NOT_YET: State.WAITING_ON_THEM,
        FactKind.DEADLINE_PASSED: State.ESCALATED,
        FactKind.REQUESTED_ATTACHMENT: State.ANSWER_TO_REVIEW,
        FactKind.READMODEL_CLEARED: State.DONE,
        FactKind.PERSON_CONFIRMED: State.DONE,
    },
    State.ESCALATED: {
        FactKind.REQUESTED_ATTACHMENT: State.ANSWER_TO_REVIEW,
        FactKind.READMODEL_CLEARED: State.DONE,
        FactKind.PERSON_CONFIRMED: State.DONE,
    },
    State.ANSWER_TO_REVIEW: {
        FactKind.READMODEL_CLEARED: State.DONE,
        FactKind.PERSON_CONFIRMED: State.DONE,
        FactKind.PERSON_REJECTED: State.WAITING_ON_THEM,
    },
    State.REVIEW: {FactKind.REVIEW_DECIDED: State.ASSIGNED, FactKind.REVIEW_CLOSED: State.DONE},
    State.NOISE: {},
    State.DONE: {},
}


@st.composite
def _walk(draw: st.DrawFn, min_size: int, max_size: int) -> list[tuple[Fact, Fact | None]]:
    """Steps of a work item's life: a fact, and a second fact when one message carries two."""
    guess, steps = State.NEW, []
    for _ in range(draw(st.integers(min_size, max_size))):
        hint = HINT[guess]
        kind = draw(st.sampled_from(sorted(hint))) if hint and draw(st.booleans()) else draw(st.sampled_from(list(FactKind)))
        guess = hint.get(kind, guess)
        steps.append((draw(_fact_of(kind)), draw(st.none() | FACT)))
    return steps


CLASSES = ["status_inquiry", "noise_auto_reply", "bank_detail_change"]
APPLIED = {"transition", "not_yet_reset", "fourth_not_yet"}
NOT_APPLIED = {"never_close", "outranked", "no_effect_in_state", "other_document", "overdue_is_a_projection"}


def _dated(fact: Fact, step: int) -> Fact:
    return dataclasses.replace(fact, due_at=T0 + dt.timedelta(days=step + 1)) if fact.due_at is not None else fact


def _check_refusal(exc: DomainError) -> None:
    """A refusal names the rule it applies. The transition guard of `_move` is never what refuses: `apply` asks
    for a transition only in a state that allows it."""
    assert exc.code.startswith("facts.") and exc.code != "facts.transition", exc.code
    event(f"refused: {exc.code}")


def _check_outcomes(before: WorkItem, after: WorkItem, outcomes: list[Outcome]) -> None:
    """Never silent: a step changes the item exactly when a fact applied, and says why when none did."""
    assert all(o.reason in (APPLIED if o.applied else NOT_APPLIED) for o in outcomes), outcomes
    assert any(o.applied for o in outcomes) == (after != before), outcomes


@given(cls=st.sampled_from(CLASSES), steps=_walk(1, 14))
@example(  # a high-risk review cannot be decided away: refused with its stable code
    cls="bank_detail_change",
    steps=[
        (Fact(FactKind.OWNER_ASSIGNED), None),
        (Fact(FactKind.SENT_TO_REVIEW, review_reason=HIGH_RISK_REASON, due_at=DUE, risk_reasons=HIGH_RISK_REASONS), None),
        (Fact(FactKind.REVIEW_DECIDED), None),
        (Fact(FactKind.REVIEW_CLOSED, closure=ClosureMethod.PERSON_CONFIRMED), None),
        (Fact(FactKind.REVIEW_CLOSED, closure=ClosureMethod.CALLBACK_VERIFIED_NUMBER), None),
    ],
)
@example(  # four times "not yet": three resets, then the escalation
    cls="status_inquiry",
    steps=[
        (Fact(FactKind.OWNER_ASSIGNED), None),
        (Fact(FactKind.OUR_REQUEST_SEEN, tier=Tier.W2, due_at=DUE), None),
        *[(Fact(FactKind.NOT_YET, due_at=DUE), None)] * 4,
        (Fact(FactKind.REQUESTED_ATTACHMENT, document_type="POD", requested_type="POD"), Fact(FactKind.OUT_OF_OFFICE)),
    ],
)
def test_every_sequence_keeps_the_contract(
    make_item: Callable[..., WorkItem], cls: str, steps: list[tuple[Fact, Fact | None]]
) -> None:
    """Every sequence of facts keeps `workitem.v1`; refused steps carry a stable code and change nothing."""
    item = make_item(**{"class": cls})
    for step, (first, second) in enumerate(steps):
        fact = _dated(first, step)
        at = T0 + dt.timedelta(minutes=step)
        before = item
        try:
            if fact.kind in facts.MESSAGE_FACTS and second is not None:
                batch = [fact, _dated(second, step)] if second.kind in facts.MESSAGE_FACTS else [fact]
                item, outcomes = facts.apply_message(item, batch, at)
            else:
                item, outcome = facts.apply(item, fact, at)
                outcomes = [outcome]
        except DomainError as exc:
            _check_refusal(exc)
            continue
        except ValueError:  # the contract refuses the state, e.g. noise for a class that is not noise
            event("refused: contract")
            continue
        _check_outcomes(before, item, outcomes)
        if item is not before:
            assert contracts.check("workitem.v1", item.to_obj()) == []
            last = (item.history or [])[-1]
            assert (last.from_, last.to) in TRANSITIONS
        if fact.kind in facts.NEVER_CLOSE:
            assert item == before
        assert item.not_yet_resets <= facts.MAX_NOT_YET
        if item.state is State.DONE:
            assert item.closure is not None
            if item.risk.high_risk:
                assert item.closure.method in (
                    ClosureMethod.CALLBACK_VERIFIED_NUMBER,
                    ClosureMethod.DESK_LEAD_ALTERNATIVE_VERIFICATION,
                )
    event(f"end state: {item.state.value}")


A = Fact(FactKind.OWNER_ASSIGNED)
WAIT_US = Fact(FactKind.INBOUND_REQUEST, due_at=DUE)
WAIT_THEM = Fact(FactKind.OUR_REQUEST_SEEN, tier=Tier.W1, due_at=DUE)
PATHS: dict[State, tuple[str, list[Fact]]] = {  # one path into every state
    State.NEW: ("status_inquiry", []),
    State.ASSIGNED: ("status_inquiry", [A]),
    State.WAITING_ON_US: ("status_inquiry", [A, WAIT_US]),
    State.ANSWERED: ("status_inquiry", [A, WAIT_US, Fact(FactKind.FIRST_SENT_REPLY)]),
    State.WAITING_ON_THEM: ("status_inquiry", [A, WAIT_THEM]),
    State.ANSWER_TO_REVIEW: (
        "status_inquiry",
        [A, WAIT_THEM, Fact(FactKind.REQUESTED_ATTACHMENT, document_type="POD", requested_type="POD")],
    ),
    State.ESCALATED: ("status_inquiry", [A, WAIT_THEM, Fact(FactKind.DEADLINE_PASSED)]),
    State.REVIEW: ("status_inquiry", [A, Fact(FactKind.SENT_TO_REVIEW, review_reason=ReviewReason.NO_MATCH, due_at=DUE)]),
    State.NOISE: ("noise_auto_reply", [A, Fact(FactKind.NOISE_SIGNAL)]),
    State.DONE: ("status_inquiry", [A, WAIT_US, Fact(FactKind.ANSWERED_BY_PHONE)]),
}
OFFERS = st.tuples(*(_fact_of(kind) for kind in FactKind))  # one fact of every kind
WELL_FORMED: dict[FactKind, Fact] = {  # one fact of every kind with all the fields it needs
    **{kind: Fact(kind) for kind in FactKind},
    FactKind.REQUESTED_ATTACHMENT: Fact(FactKind.REQUESTED_ATTACHMENT, document_type="POD", requested_type="POD"),
    FactKind.READMODEL_CLEARED: Fact(FactKind.READMODEL_CLEARED, document_type="POD", requested_type="POD"),
    FactKind.OUR_REQUEST_SEEN: WAIT_THEM,
    FactKind.NOT_YET: Fact(FactKind.NOT_YET, due_at=DUE),
    FactKind.INBOUND_REQUEST: WAIT_US,
    FactKind.SENT_TO_REVIEW: Fact(FactKind.SENT_TO_REVIEW, review_reason=ReviewReason.NO_MATCH, due_at=DUE),
    FactKind.REVIEW_CLOSED: Fact(FactKind.REVIEW_CLOSED, closure=ClosureMethod.PERSON_CONFIRMED),
}


def _examples_into_every_state(test: Callable[..., None]) -> Callable[..., None]:
    for state, (cls, path) in PATHS.items():
        test = example(cls=cls, path=path, offers=tuple(WELL_FORMED[k] for k in FactKind), expect=state)(test)
    return test


PATH = _walk(0, 10).map(lambda steps: [f for f, _ in steps])


@given(cls=st.sampled_from(CLASSES[:2]), path=PATH, offers=OFFERS, expect=st.none())
@_examples_into_every_state
def test_every_state_and_fact_pair(
    make_item: Callable[..., WorkItem], cls: str, path: list[Fact], offers: tuple[Fact, ...], expect: State | None
) -> None:
    """Drive the machine into a state, then offer every fact kind: an applied fact takes an allowed transition,
    one that does not apply leaves the item as it was. The explicit examples reach each of the ten states."""
    assert set(PATHS) == set(State)
    item = make_item(**{"class": cls})
    for step, fact in enumerate(path):
        try:
            item, _ = facts.apply(item, _dated(fact, step), T0 + dt.timedelta(minutes=step))
        except (DomainError, ValueError):
            continue
    assert expect is None or item.state is expect
    event(f"state: {item.state.value}")
    for fact in offers:
        try:
            new, outcome = facts.apply(item, _dated(fact, len(path)), T0 + dt.timedelta(hours=1))
        except (DomainError, ValueError):
            continue
        if outcome.applied:
            assert (item.state, new.state) in TRANSITIONS
        else:
            assert new == item
