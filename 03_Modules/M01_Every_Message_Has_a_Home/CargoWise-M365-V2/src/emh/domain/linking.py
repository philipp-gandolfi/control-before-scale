"""Evidence levels and the automatic link rule (Design 2A.7, EM07 G-B04, EM09 G-C01, G-C05, G-C06).

Strict profile, the only one that links:
  1. every CargoWise job number at level E2 names exactly one job, and they all name the same one
  2. every other token agrees: a token with one match names that job, a token with several matches includes it
  3. the thread (E1) is absent or agrees
  4. no token needed folding, trust passed and the high-risk scan found nothing
E1 alone, E3 alone, a container, an AWB, a PO, an invoice, an HBL or an MBL never link. They corroborate.

The party-corroborated profile runs in shadow only: a container, AWB or PO at E2 names exactly one open job,
the sender's organization is a party of that job, trust passed, nothing is high risk and the thread agrees.
It suggests a job for the review list; it never links.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from emh.domain.enums import CheckDigit, Evidence, JobResolution, Location, RefKind, ReviewReason, Trust
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs.recognize import Candidate

NEVER_REFERENCE = frozenset({Location.SIGNATURE, Location.DISCLAIMER})
QUOTE_LIKE = frozenset({Location.QUOTED})
ATTACHMENT = frozenset({Location.ATTACHMENT_NAME, Location.ATTACHMENT_TEXT})
PARTY_PROFILE_KINDS = frozenset({RefKind.CONTAINER, RefKind.AWB, RefKind.PO})


@dataclass(frozen=True, slots=True)
class Reference:
    kind: RefKind
    value_norm: str
    location: Location
    evidence: Evidence
    folded: bool
    check_digit: CheckDigit
    readmodel_matches: int
    resolved_job: str | None
    unassigned: bool = False
    matched_jobs: frozenset[str] = field(default_factory=frozenset)

    def as_contract(self) -> dict[str, object]:
        out: dict[str, object] = {
            "kind": self.kind.value,
            "value_norm": self.value_norm,
            "location": self.location.value,
            "evidence": self.evidence.value,
            "folded": self.folded,
            "check_digit": self.check_digit.value,
            "readmodel_matches": self.readmodel_matches,
            "resolved_job": self.resolved_job,
        }
        if self.readmodel_matches > 1:  # the stored item lists what the token matched (EM11 G-E01)
            out["matched_jobs"] = sorted(self.matched_jobs)
        return out


def evidence_for(candidate: Candidate, *, seen_in_thread: bool, fresh_subject: bool = False) -> Evidence:
    """E2 only for an unfolded token that passed its check: in the new part and not quoted from the thread, or in the
    subject of a message that starts a thread (`fresh_subject`: no In-Reply-To, no References, no reply or forward
    prefix), because no earlier message can have put it there (C6 v2, decision 238). Any other subject is E3."""
    if candidate.folded or candidate.unassigned or candidate.check_digit is CheckDigit.FAILED:
        return Evidence.NONE
    if candidate.location is Location.NEW and not seen_in_thread:
        return Evidence.E2
    if candidate.location is Location.SUBJECT:
        return Evidence.E2 if fresh_subject else Evidence.E3
    return Evidence.NONE


def resolve(
    candidate: Candidate, index: ReadModelIndex, *, seen_in_thread: bool = False, fresh_subject: bool = False
) -> Reference:
    location = Location.QUOTED if seen_in_thread and candidate.location is Location.NEW else candidate.location
    matches = index.match(candidate.kind, candidate.value_norm)
    resolved = next(iter(matches)) if len(matches) == 1 else None
    return Reference(
        candidate.kind,
        candidate.value_norm,
        location,
        evidence_for(candidate, seen_in_thread=seen_in_thread, fresh_subject=fresh_subject),
        candidate.folded,
        candidate.check_digit,
        len(matches),
        resolved,
        candidate.unassigned,
        frozenset(matches),
    )


@dataclass(frozen=True, slots=True)
class LinkDecision:
    job_resolution: JobResolution
    job: str | None
    job_suggested: str | None
    review_reason: ReviewReason | None
    profile: str | None  # "strict", "party_corroborated" (shadow only) or None


def _none(reason: ReviewReason | None, suggested: str | None = None, profile: str | None = None) -> LinkDecision:
    return LinkDecision(JobResolution.NONE, None, suggested, reason, profile)


def _ambiguous(reason: ReviewReason) -> LinkDecision:
    return LinkDecision(JobResolution.AMBIGUOUS, None, None, reason, None)


def _agrees(refs: Sequence[Reference], job: str) -> bool:
    """Every token points at the job: one match names it, several matches include it (an LCL container)."""
    for r in refs:
        if r.readmodel_matches == 1 and r.resolved_job != job:
            return False
        if r.readmodel_matches > 1 and job not in r.matched_jobs:
            return False
    return True


def _strict(refs: Sequence[Reference], thread_parent_job: str | None) -> tuple[str | None, LinkDecision | None]:
    """The strict profile without trust and risk.

    Returns (job, None) when the rule names a job, (None, decision) when an E2 job number exists but the rule stops,
    and (None, None) when the message has no E2 job number at all.
    """
    primary = [r for r in refs if r.kind is RefKind.CW_JOB and r.evidence is Evidence.E2]
    if not primary:
        return None, None
    named = {r.resolved_job for r in primary if r.resolved_job is not None}
    if any(r.readmodel_matches > 1 for r in primary) or len(named) > 1:
        return None, _ambiguous(ReviewReason.SEVERAL_MATCHES)
    if any(r.readmodel_matches == 0 for r in primary):  # every E2 job number must name a job (EM09 G-C01)
        return None, _none(ReviewReason.NO_MATCH)
    job = next(iter(named))
    if not _agrees(refs, job):
        return None, _ambiguous(ReviewReason.SEVERAL_MATCHES)
    if thread_parent_job is not None and thread_parent_job != job:
        return None, _ambiguous(ReviewReason.THREAD_JOB_CONFLICT)
    return job, None


def decide(
    all_refs: Sequence[Reference],
    *,
    thread_parent_job: str | None,
    trust: Trust,
    high_risk: bool,
    sender_org: str | None,
    index: ReadModelIndex,
) -> LinkDecision:
    # Numbers in a signature or disclaimer are never references (2A.5).
    refs = [r for r in all_refs if r.location not in NEVER_REFERENCE]
    folded = any(r.folded or r.unassigned for r in refs)
    job, stop = (None, None) if folded else _strict(refs, thread_parent_job)

    # The high-risk scan sets the review reason itself. A cleanly named job is shown to the person who calls back.
    if high_risk:
        return _none(None, job)
    # Anything folded or unassigned goes to a person, and folding never suggests a job (EM09 G-C06).
    if folded:
        unassigned = any(r.unassigned for r in refs)
        return _none(ReviewReason.UNASSIGNED_CODE_POINT if unassigned else ReviewReason.FOLDED_REFERENCE)
    if job is not None:
        if trust is not Trust.PASSED:
            return _none(ReviewReason.TRUST_FAILED, job)
        return LinkDecision(JobResolution.RESOLVED, job, None, None, "strict")
    if stop is not None:
        return stop
    return _corroboration(refs, thread_parent_job=thread_parent_job, trust=trust, sender_org=sender_org, index=index)


def _corroboration(
    refs: Sequence[Reference],
    *,
    thread_parent_job: str | None,
    trust: Trust,
    sender_org: str | None,
    index: ReadModelIndex,
) -> LinkDecision:
    """No E2 job number: corroborating tokens may suggest a job, never link one."""
    if not refs:
        return _none(None)
    if trust is not Trust.PASSED:
        return _none(ReviewReason.TRUST_FAILED)  # no suggestion when trust failed (EM09 G-C05)
    resolved_jobs = {r.resolved_job for r in refs if r.resolved_job is not None}
    if len(resolved_jobs) > 1:
        return _ambiguous(ReviewReason.SEVERAL_MATCHES)
    if len(resolved_jobs) == 1:
        job = next(iter(resolved_jobs))
        if not _agrees(refs, job):
            return _ambiguous(ReviewReason.SEVERAL_MATCHES)
        if thread_parent_job is not None and thread_parent_job != job:
            return _ambiguous(ReviewReason.THREAD_JOB_CONFLICT)
        party = [r for r in refs if r.kind in PARTY_PROFILE_KINDS and r.evidence is Evidence.E2 and r.resolved_job == job]
        if party and sender_org is not None and index.is_party(job, sender_org):
            return _none(ReviewReason.PARTY_PROFILE_SUGGESTION, job, "party_corroborated")
        locations = {r.location for r in refs if r.resolved_job == job}
        if locations <= QUOTE_LIKE:
            return _none(ReviewReason.QUOTE_ONLY_REFERENCE, job)
        if locations <= ATTACHMENT:
            return _none(ReviewReason.ATTACHMENT_ONLY_REFERENCE, job)
        return _none(ReviewReason.CORROBORATING_REFERENCE_ONLY, job)
    if any(r.readmodel_matches > 1 for r in refs):
        return _ambiguous(ReviewReason.SEVERAL_MATCHES)
    own_text = [r for r in refs if r.location in (Location.NEW, Location.SUBJECT) and r.check_digit is not CheckDigit.FAILED]
    if any(r.readmodel_matches == 0 for r in own_text):
        return _none(ReviewReason.NO_MATCH)
    return _none(None)
