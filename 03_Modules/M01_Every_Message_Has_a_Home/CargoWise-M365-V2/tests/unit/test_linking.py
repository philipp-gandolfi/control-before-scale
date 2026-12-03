"""The strict link rule and the shadow-only party profile (Design 2A.7), on the EM03 realism read model."""

from typing import Any

import pytest

from emh.domain import linking
from emh.domain.enums import CheckDigit, Evidence, JobResolution, Location, RefKind, ReviewReason, Trust
from emh.domain.errors import DomainError
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs.recognize import Candidate, Recognizer

# EM03 MODEL job S900000001: open, container ZXQU3805277, PO-M-8401, customer CUS-ALD, carrier CAR-ASH
JOB, CONTAINER, PO, CUSTOMER = "S900000001", "ZXQU3805277", "POM8401", "CUS-ALD"


def refs(index: ReadModelIndex, *parts: tuple[str, Location], seen_in_thread: bool = False) -> list[linking.Reference]:
    rec = Recognizer(index=index)
    out: list[linking.Reference] = []
    for text, loc in parts:
        out += [linking.resolve(c, index, seen_in_thread=seen_in_thread) for c in rec.recognize(text, loc)]
    return out


def decide(index: ReadModelIndex, rs: list[linking.Reference], **kw: Any) -> linking.LinkDecision:
    args: dict[str, Any] = {"thread_parent_job": None, "trust": Trust.PASSED, "high_risk": False, "sender_org": None}
    args.update(kw)
    return linking.decide(rs, index=index, **args)


def test_index_from_em03(index: ReadModelIndex, em03_readmodel: dict[str, Any]) -> None:
    assert len(index.jobs) == len(em03_readmodel["jobs"]) == 50
    assert index.match(RefKind.CW_JOB, JOB) == {JOB}
    assert index.match(RefKind.CONTAINER, CONTAINER) == {JOB}
    assert index.match(RefKind.PO, PO) == {JOB}
    assert index.is_party(JOB, CUSTOMER)
    closed = next(j for j in em03_readmodel["jobs"] if j["status"] == "closed" and j["containers"])
    assert index.match(RefKind.CONTAINER, closed["containers"][0]) == frozenset()  # closed jobs: job number only
    assert index.match(RefKind.CW_JOB, closed["job_number"]) == {closed["job_number"]}


def test_duplicate_job_is_refused(em03_readmodel: dict[str, Any]) -> None:
    bad = dict(em03_readmodel, jobs=[em03_readmodel["jobs"][0], em03_readmodel["jobs"][0]])
    with pytest.raises(DomainError) as exc:
        ReadModelIndex.build(bad)
    assert exc.value.code == "readmodel.duplicate_job"


def test_strict_link(index: ReadModelIndex) -> None:
    rs = refs(index, (f"Where is {JOB}? Container {CONTAINER}.", Location.NEW), (f"RE: {JOB}", Location.SUBJECT))
    d = decide(index, rs, thread_parent_job=JOB)
    assert (d.job_resolution, d.job, d.profile) == (JobResolution.RESOLVED, JOB, "strict")
    assert {r.evidence for r in rs} == {Evidence.E2, Evidence.E3}


@pytest.mark.parametrize(
    ("parts", "reason"),
    [
        ([(f"RE: {JOB}", Location.SUBJECT)], ReviewReason.CORROBORATING_REFERENCE_ONLY),
        ([(f"Container {CONTAINER}", Location.NEW)], ReviewReason.CORROBORATING_REFERENCE_ONLY),
        ([(f"> Where is {JOB}?", Location.QUOTED)], ReviewReason.QUOTE_ONLY_REFERENCE),
        ([(f"{JOB}_invoice.pdf", Location.ATTACHMENT_NAME)], ReviewReason.ATTACHMENT_ONLY_REFERENCE),
    ],
)
def test_never_links_without_a_primary_job_number(
    index: ReadModelIndex, parts: list[tuple[str, Location]], reason: ReviewReason
) -> None:
    d = decide(index, refs(index, *parts))
    assert d.job_resolution is JobResolution.NONE
    assert (d.job_suggested, d.review_reason) == (JOB, reason)


def test_conflicts(index: ReadModelIndex) -> None:
    other_job = "S900000002"
    rs = refs(index, (f"{JOB} and {other_job}", Location.NEW))
    assert decide(index, rs).review_reason is ReviewReason.SEVERAL_MATCHES
    other_container = next(iter(c for c, jobs in index.by_kind[RefKind.CONTAINER].items() if JOB not in jobs))
    rs = refs(index, (f"{JOB} container {other_container}", Location.NEW))
    d = decide(index, rs)
    assert (d.job_resolution, d.review_reason) == (JobResolution.AMBIGUOUS, ReviewReason.SEVERAL_MATCHES)
    d = decide(index, refs(index, (JOB, Location.NEW)), thread_parent_job=other_job)
    assert (d.job_resolution, d.review_reason) == (JobResolution.AMBIGUOUS, ReviewReason.THREAD_JOB_CONFLICT)
    rs = refs(index, (f"{JOB}", Location.NEW), (f"> about {other_job}", Location.QUOTED))
    assert decide(index, rs).job_resolution is JobResolution.AMBIGUOUS  # every resolved token must agree


def test_trust_and_high_risk_block_the_link(index: ReadModelIndex) -> None:
    rs = refs(index, (JOB, Location.NEW))
    failed = decide(index, rs, trust=Trust.FAILED)
    assert (failed.job_resolution, failed.review_reason, failed.job_suggested) == (
        JobResolution.NONE,
        ReviewReason.TRUST_FAILED,
        JOB,
    )
    risky = decide(index, rs, high_risk=True)
    assert (risky.job_resolution, risky.job, risky.job_suggested) == (JobResolution.NONE, None, JOB)


def test_folding_and_quoting(index: ReadModelIndex) -> None:
    d = decide(index, refs(index, ("S9000\u200b00001", Location.NEW)))
    assert (d.job_resolution, d.review_reason) == (JobResolution.NONE, ReviewReason.FOLDED_REFERENCE)
    d = decide(index, refs(index, (JOB, Location.NEW), seen_in_thread=True))  # the token came from the thread
    assert (d.job_resolution, d.review_reason) == (JobResolution.NONE, ReviewReason.QUOTE_ONLY_REFERENCE)
    unassigned = Candidate(RefKind.CW_JOB, JOB, Location.NEW, True, True, CheckDigit.NOT_APPLICABLE)
    d = decide(index, [linking.resolve(unassigned, index)])
    assert d.review_reason is ReviewReason.UNASSIGNED_CODE_POINT


def test_party_profile_is_a_suggestion_only(index: ReadModelIndex) -> None:
    rs = refs(index, (f"Container {CONTAINER}, PO-M-8401", Location.NEW))
    d = decide(index, rs, sender_org=CUSTOMER)
    assert (d.job_resolution, d.job, d.job_suggested, d.profile) == (JobResolution.NONE, None, JOB, "party_corroborated")
    assert d.review_reason is ReviewReason.PARTY_PROFILE_SUGGESTION
    stranger = decide(index, rs, sender_org="CUS-ZZZ")
    assert stranger.review_reason is ReviewReason.CORROBORATING_REFERENCE_ONLY


def test_no_match_and_signatures(index: ReadModelIndex) -> None:
    d = decide(index, refs(index, ("Where is S909999999?", Location.NEW)))
    assert d.review_reason is ReviewReason.NO_MATCH
    d = decide(index, refs(index, (f"Call us. Ref {JOB}", Location.SIGNATURE)))
    assert (d.job_resolution, d.review_reason, d.job_suggested) == (JobResolution.NONE, None, None)
    d = decide(index, refs(index, (f"{JOB}", Location.NEW), ("Ref S900000002", Location.SIGNATURE)))
    assert d.job_resolution is JobResolution.RESOLVED  # signature numbers are never references
    assert decide(index, []).review_reason is None


def test_failed_check_digit_is_no_evidence(index: ReadModelIndex) -> None:
    c = Candidate(RefKind.CONTAINER, "ZXQU3805278", Location.NEW, False, False, CheckDigit.FAILED)
    r = linking.resolve(c, index)
    assert r.evidence is Evidence.NONE
    assert decide(index, [r]).review_reason is None
