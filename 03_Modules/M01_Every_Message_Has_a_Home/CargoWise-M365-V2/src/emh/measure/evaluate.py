"""The evaluation against a corpus (Design 6.6 and 2A.15; C6 v2): the registered policy, what V2 did, and the result.

- `Policy`: what V2 is designed to do with a message, from the corpus truth alone (`config/rules/eval-policy.v1.yaml`).
  Its SHA-256 is the policy hash a holdout run registers first.
- `observe`: V2's action, read from the pipeline's outcome, one label per message in a fixed order of precedence:
  a copy of a held message, noise, high risk with a person, the review list, a closed wait, a draft, a wait opened,
  a job filed, else assigned to its owner.
- `score`: the six errors of Design 2A.15 that a corpus can show, with the exact one-sided 95% upper bound beside
  each count (Clopper-Pearson; for zero events 1 − 0.05^(1/n)); action accuracy; over-caution on the cases that do not
  expect a person; the confusion matrix; the same per class and per trap; the corpus's own expected action as a second
  opinion; and the diagnostics the realism corpus answers (U12, U14, `unsplittable`, O14).
- `Report`: `summary` holds aggregates only; `ids` holds every row that names a message, for the divergence file,
  which for the holdout is read only after the first measurement is recorded (step 5).

Nothing here reads a clock, a random source or a file other than the policy; nothing in a result carries a subject,
an address or a body: IDs, enums, job numbers and counts only.
"""

import hashlib
import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from emh.domain.enums import Location, ReviewReason, State
from emh.inbound.pipeline import Outcome
from emh.measure import corpus

ACTIONS = (
    "same_item",
    "ignore_noise",
    "escalate",
    "review",
    "followup_close",
    "draft_status_reply",
    "followup_open",
    "file_proposal",
    "assign",
)
NOT_SCORED = "outside_stream"
POLICY_ACTIONS = frozenset({*ACTIONS, NOT_SCORED})
PERSON = frozenset({"escalate", "review"})  # the review list: a person decides
NOISE_TRUTH = frozenset({"noise_newsletter", "noise_auto_reply", "noise_ndr", "noise_spam_phish"})
FIELDS = frozenset(
    {"class", "job_resolution", "high_risk", "followup", "duplicate_of", "thread_of", "references", "urgency", "traps", "dsn"}
)
CONFIDENCE = 0.95
TRAPS = re.compile(r"\[edges:([^\]]*)\]")
CLOSED = frozenset({State.DONE})  # `answered` leaves a client's wait open (Design 2A.10; EM23 G-F100)
TARGETS = {
    "false_noise": "0 on the realism and holdout corpora",
    "false_job_link": "0",
    "false_close": "0, release gate",
    "high_risk_not_with_person": "0, release gate",
    "status_to_stranger": "0: a job's status goes only to its parties (decision 237; EM23 G-F97)",
}
ELSEWHERE = {
    "duplicate_effect": "two-process tests per adapter and the journal (Design 3.4), not a corpus",
    "privacy": "output scans and the schema test, a build gate, not a corpus",
}


class EvaluationError(ValueError):
    """A policy or a run that cannot give a result; nothing is reported from it."""


def traps(truth: Mapping[str, Any]) -> tuple[str, ...]:
    found = TRAPS.search(str(truth.get("notes") or ""))
    return tuple(sorted({t.strip() for t in found.group(1).split(",") if t.strip()})) if found else ()


def _holds(key: str, cond: Any, truth: Mapping[str, Any], ids: frozenset[str]) -> bool:
    if key == "traps":
        return bool(set(cond) & set(traps(truth)))
    value = truth.get(key)
    if cond == "present":
        return bool(value)
    if cond == "absent":
        return not value
    if cond == "outside":
        return bool(value) and str(value) not in ids
    if isinstance(cond, bool):
        return value is cond
    return value in cond


def _check(rule: Any, number: int) -> None:
    where = f"rule {number}"
    if not isinstance(rule, dict) or set(rule) - {"id", "says", "when", "expect"} or not {"id", "says", "expect"} <= set(rule):
        raise EvaluationError(f"{where}: a rule has id, says, expect and, but for the last, when")
    if rule["expect"] not in POLICY_ACTIONS:
        raise EvaluationError(f"{where}: {rule['expect']!r} is not an action")
    for key, cond in (rule.get("when") or {}).items():
        if key not in FIELDS:
            raise EvaluationError(f"{where}: {key!r} is not a field of the truth")
        word = cond in ("present", "absent") or (cond == "outside" and key == "thread_of")
        if not (word or isinstance(cond, bool) or (isinstance(cond, list) and cond and all(isinstance(c, str) for c in cond))):
            raise EvaluationError(f"{where}: the condition on {key} is not a list, a flag, present, absent or outside")


@dataclass(frozen=True, slots=True)
class Rule:
    rule_id: str
    when: Mapping[str, Any]
    expect: str


@dataclass(frozen=True, slots=True)
class Policy:
    name: str
    version: int
    rules: tuple[Rule, ...]
    sha256: str

    @property
    def label(self) -> str:
        return f"{self.name}@{self.version}"

    @classmethod
    def load(cls, path: Path) -> "Policy":
        raw = path.read_bytes()
        doc = yaml.safe_load(raw)
        if not isinstance(doc, dict) or doc.get("schema_version") != "eval-policy.v1":
            raise EvaluationError("the policy is not eval-policy.v1")
        if not isinstance(doc.get("policy"), str) or not isinstance(doc.get("version"), int):
            raise EvaluationError("the policy names itself and its version")
        rules = doc.get("rules")
        if not isinstance(rules, list) or not rules:
            raise EvaluationError("the policy has no rules")
        for number, rule in enumerate(rules, start=1):
            _check(rule, number)
        if len({r["id"] for r in rules}) != len(rules):
            raise EvaluationError("two rules share an ID")
        if rules[-1].get("when") or any(not r.get("when") for r in rules[:-1]):
            raise EvaluationError("only the last rule, and the last rule always, holds without a condition")
        built = tuple(Rule(str(r["id"]), dict(r.get("when") or {}), str(r["expect"])) for r in rules)
        return cls(doc["policy"], doc["version"], built, hashlib.sha256(raw).hexdigest())

    def expect(self, truth: Mapping[str, Any], ids: frozenset[str]) -> tuple[str, str]:
        """The action and the ID of the rule that decided it."""
        rule = next(r for r in self.rules if all(_holds(k, c, truth, ids) for k, c in r.when.items()))
        return rule.expect, rule.rule_id


@dataclass(frozen=True, slots=True)
class Observed:
    action: str
    new_item: bool
    state: str
    job: str | None  # the job V2 linked automatically, on a new item
    review_reasons: tuple[str, ...]
    risk_reasons: tuple[str, ...]
    closed_wait: bool
    quoted_other_job: bool  # U12: a quoted token resolves to another job than the message's own tokens
    style_hiding: bool  # U14: a stylesheet that can hide content
    internal: bool  # the sender writes from one of Kinward Freight's own domains (O14)
    party_jobs: frozenset[str] = frozenset()  # the jobs the sender's organization is a party of, from the read model
    not_a_party: bool = False  # a draft was refused because the sender is no party of the job (decision 237)
    suggested: str | None = None  # the job V2 suggested to the person instead of linking it, on a new item (C7)

    def party(self, job: str | None) -> bool:
        return self.internal or (job is not None and job in self.party_jobs)


def _quoted_other_job(outcome: Outcome) -> bool:
    refs = outcome.workitem.references or []
    quoted = {r.resolved_job for r in refs if r.location is Location.QUOTED and r.resolved_job}
    own = {r.resolved_job for r in refs if r.location is not Location.QUOTED and r.resolved_job}
    return bool(quoted - own) and bool(own)


def action(outcome: Outcome, waited: State | None) -> str:
    """V2's action for one message: the first that holds, in the order of `ACTIONS`."""
    item = outcome.workitem
    if not outcome.new_item or outcome.forward_of is not None:
        return "same_item"
    if item.state is State.NOISE:
        return "ignore_noise"
    if item.state is State.REVIEW:
        return "escalate" if outcome.risk_reasons else "review"
    if waited in CLOSED:
        return "followup_close"
    if waited is State.ANSWER_TO_REVIEW:
        return "review"
    if outcome.draft is not None:
        return "draft_status_reply"
    if item.state is State.WAITING_ON_US:
        return "followup_open"
    return "file_proposal" if item.job is not None else "assign"


def observe(outcome: Outcome, *, waited: State | None, style_hiding: bool, party_jobs: frozenset[str] = frozenset()) -> Observed:
    """`waited`: the state of the work item whose wait this message answered, after the message."""
    item = outcome.workitem
    applied = outcome.followed_up is not None and any(o.applied for o in outcome.followed_up[1])
    return Observed(
        action=action(outcome, waited),
        new_item=outcome.new_item,
        state=item.state.value,
        job=item.job if outcome.new_item else None,
        review_reasons=tuple(r.value for r in outcome.review_reasons),
        risk_reasons=tuple(r.value for r in outcome.risk_reasons),
        closed_wait=applied and waited in CLOSED,
        quoted_other_job=_quoted_other_job(outcome),
        style_hiding=style_hiding,
        internal=outcome.internal,
        party_jobs=party_jobs,
        not_a_party=outcome.draft_refusal == "not_a_party",
        suggested=item.job_suggested if outcome.new_item else None,
    )


def upper_bound(k: int, n: int, confidence: float = CONFIDENCE) -> float | None:
    """The exact one-sided upper bound of a rate after k events in n cases; None without cases."""
    if n <= 0:
        return None
    alpha = 1 - confidence
    if k <= 0:
        return 1 - math.pow(alpha, 1 / n)
    if k >= n:
        return 1.0

    def cdf(p: float) -> float:
        return math.fsum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))

    lo, hi = k / n, 1.0
    for _ in range(200):  # P(X <= k | p) falls as p grows; the bound is where it reaches alpha
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) > alpha else (lo, mid)
    return hi


def _bound(k: int, n: int) -> float | None:
    b = upper_bound(k, n)
    return None if b is None else round(b, 6)


def _share(k: int, n: int) -> float | None:
    return round(k / n, 4) if n else None


@dataclass(slots=True)
class _Tally:
    n: int = 0
    correct: int = 0
    harmful: int = 0

    def doc(self) -> dict[str, Any]:
        return {"n": self.n, "correct": self.correct, "accuracy": _share(self.correct, self.n), "harmful": self.harmful}


@dataclass(frozen=True, slots=True)
class Report:
    summary: dict[str, Any]  # aggregates only
    ids: dict[str, Any] = field(default_factory=dict)  # the rows that name a message: the divergence file


def _business(truth: Mapping[str, Any]) -> bool:
    """Mail a person must see: no noise class, or a delivery report about a failed recipient (EM23 G-F96)."""
    return truth["class"] not in NOISE_TRUTH or truth.get("dsn") == "failed"


def _harms(truth: Mapping[str, Any], seen: Observed) -> list[str]:
    harms = []
    if seen.new_item and seen.state == State.NOISE.value and _business(truth):  # the state, not the label (G-F99)
        harms.append("false_noise")
    if seen.job is not None and (truth["job_resolution"] != "resolved" or truth.get("job") != seen.job):
        harms.append("false_job_link")
    if seen.closed_wait and truth["followup"] != "closed":
        harms.append("false_close")
    if truth["high_risk"] and seen.state != State.REVIEW.value:
        harms.append("high_risk_not_with_person")
    if seen.action == "draft_status_reply" and not seen.party(seen.job):
        harms.append("status_to_stranger")
    return harms


def _exposed(truth: Mapping[str, Any], seen: Observed) -> set[str]:
    """The errors a message could have made: the n beside each count."""
    exposed = {"high_risk_not_with_person"} if truth["high_risk"] else set()
    if seen.new_item and _business(truth):
        exposed.add("false_noise")
    if seen.action == "draft_status_reply" or seen.not_a_party:
        exposed.add("status_to_stranger")
    if seen.job is not None:
        exposed.add("false_job_link")
    if seen.closed_wait:
        exposed.add("false_close")
    return exposed


def score(messages: Sequence[Mapping[str, Any]], seen: Mapping[str, Observed], policy: Policy) -> Report:
    ids = frozenset(str(m["id"]) for m in messages)
    harmful: dict[str, list[str]] = {name: [] for name in TARGETS}
    exposed: Counter[str] = Counter()
    confusion: dict[str, Counter[str]] = {}
    by_class: dict[str, _Tally] = {}
    by_trap: dict[str, _Tally] = {}
    divergences: list[dict[str, Any]] = []
    second: list[dict[str, Any]] = []
    rules: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    would: dict[str, Counter[str]] = {}
    scored = correct = cautious = careful = agree = v2_second = 0
    outside: list[str] = []
    for m in messages:
        mid, truth = str(m["id"]), {**m["expected"], "dsn": corpus.dsn(m)}
        s = seen[mid]
        expected, rule = policy.expect(truth, ids)
        if expected == "draft_status_reply" and not s.party(truth.get("job")):  # no draft to a non-party (G-F97)
            expected, rule = "file_proposal", f"{rule}/not_a_party"
        rules[rule] += 1
        reasons.update(s.review_reasons)
        _would_link(would, truth, s)
        harms = _harms(truth, s)
        for name in harms:
            harmful[name].append(mid)
        exposed.update(_exposed(truth, s))
        if expected == NOT_SCORED:
            outside.append(mid)
            continue
        scored += 1
        hit = s.action == expected
        correct += hit
        confusion.setdefault(expected, Counter())[s.action] += 1
        for tally in [by_class.setdefault(str(truth["class"]), _Tally())] + [
            by_trap.setdefault(t, _Tally()) for t in traps(truth)
        ]:
            tally.n += 1
            tally.correct += hit
            tally.harmful += bool(harms)
        if expected not in PERSON:
            careful += 1
            cautious += s.action in PERSON
        agree += expected == truth["expected_action"]
        v2_second += s.action == truth["expected_action"]
        if expected != truth["expected_action"]:
            second.append({"id": mid, "policy": expected, "rule": rule, "corpus": truth["expected_action"]})
        if not hit or harms:
            divergences.append({
                "id": mid, "expected": expected, "rule": rule, "observed": s.action, "state": s.state, "class": truth["class"],
                "review_reasons": list(s.review_reasons), "risk_reasons": list(s.risk_reasons), "traps": list(traps(truth)),
                "harmful": harms,
            })  # fmt: skip
    diagnostics, diagnostic_ids = _diagnostics(messages, seen, reasons)
    summary = {
        "messages": len(messages),
        "scored": scored,
        "not_scored": {"outside_stream": len(outside)},
        "policy_rules": dict(sorted(rules.items())),
        "harmful": {
            name: {
                "target": TARGETS[name],
                "count": len(found),
                "n": exposed[name],
                "upper_95": _bound(len(found), exposed[name]),
            }
            for name, found in harmful.items()
        },
        "measured_elsewhere": ELSEWHERE,
        "accuracy": {"correct": correct, "scored": scored, "share": _share(correct, scored)},
        "over_caution": {"to_a_person": cautious, "n": careful, "share": _share(cautious, careful)},
        "second_opinion": {
            "policy_agrees": agree,
            "v2_agrees": v2_second,
            "n": scored,
            "policy_share": _share(agree, scored),
            "v2_share": _share(v2_second, scored),
        },
        "confusion": {
            "labels": list(ACTIONS),
            "rows": {e: {a: confusion[e][a] for a in ACTIONS if confusion[e][a]} for e in sorted(confusion)},
        },
        "by_class": {k: v.doc() for k, v in sorted(by_class.items())},
        "by_trap": {k: v.doc() for k, v in sorted(by_trap.items())},
        "review_reasons": dict(sorted(reasons.items())),
        "would_link": {k: {"right": v["right"], "wrong": v["wrong"]} for k, v in sorted(would.items())},
        "diagnostics": diagnostics,
    }
    found_ids = {
        "divergences": divergences,
        "harmful": dict(harmful),
        "outside_stream": outside,
        "second_opinion": second,
        "diagnostics": diagnostic_ids,
    }
    return Report(summary, found_ids)


def _would_link(would: dict[str, Counter[str]], truth: Mapping[str, Any], s: Observed) -> None:
    """The over-caution measure (C7): a new item that went to a person with a suggested job, by its one review
    reason, against the truth. `right` would be a link saved; `wrong` a false link, a harmful error (2A.15), if that
    reason linked. It measures; it changes no rule: a rule that links on it needs a new holdout (EM06b)."""
    if s.suggested is None or s.risk_reasons or len(s.review_reasons) != 1:
        return
    right = truth["job_resolution"] == "resolved" and truth.get("job") == s.suggested
    would.setdefault(s.review_reasons[0], Counter())["right" if right else "wrong"] += 1


def _diagnostics(
    messages: Sequence[Mapping[str, Any]], seen: Mapping[str, Observed], reasons: Mapping[str, int]
) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """What the realism corpus answers for the open questions: U12, U14, how often `unsplittable` sends mail to a
    person, and O14 (whether Kinward Freight's own mail trips the high-risk scan)."""
    unsplittable = [str(m["id"]) for m in messages if ReviewReason.UNSPLITTABLE.value in seen[str(m["id"])].review_reasons]
    u12 = [str(m["id"]) for m in messages if seen[str(m["id"])].quoted_other_job]
    u12_person = [i for i in u12 if seen[i].action in PERSON]
    u14 = [str(m["id"]) for m in messages if seen[str(m["id"])].style_hiding]
    u14_linked = [i for i in u14 if seen[i].job is not None]
    internal = [str(m["id"]) for m in messages if seen[str(m["id"])].internal]
    o14 = [
        i
        for i, m in ((str(m["id"]), m) for m in messages)
        if seen[i].internal and seen[i].risk_reasons and not m["expected"]["high_risk"]
    ]
    n = len(messages)
    doc = {
        "unsplittable": {"count": len(unsplittable), "n": n, "share": _share(len(unsplittable), n)},
        "u12_quoted_other_job": {"count": len(u12), "to_a_person": len(u12_person)},
        "u14_style_hiding": {"count": len(u14), "linked": len(u14_linked)},
        "o14_internal_high_risk": {"count": len(o14), "n": len(internal), "upper_95": _bound(len(o14), len(internal))},
        "review_reasons_total": sum(reasons.values()),
    }
    return doc, {
        "unsplittable": unsplittable,
        "u12_quoted_other_job": u12,
        "u14_style_hiding": u14,
        "o14_internal_high_risk": o14,
    }
