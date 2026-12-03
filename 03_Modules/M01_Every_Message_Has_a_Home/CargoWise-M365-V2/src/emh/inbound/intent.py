"""IN5 Intent (Design 2A.8, ADR-006): one of the 20 classes, from the security verdict or from rules as data.

- Spam and phishing come only from the security verdict at the door (EM09 G-C03, O10); no rule can emit them.
- Everything else comes from the versioned rule set; no match gives `unclear`, which a person sees anyway.
- No language model in the pilot: the classifier port exists, and the build has only `ClassifierNone`.
Automation signals (List headers, `Auto-Submitted`, reports, bulk) mark automation, not irrelevance; the pipeline sends
such a message to the noise route only after the high-risk scan and the exception checks.
"""

from dataclasses import dataclass
from typing import Protocol

from emh.domain.enums import MessageClass
from emh.domain.rules import MessageFeatures, RuleSet, classify
from emh.inbound.edge import EdgeVerdict, is_spam_or_phish
from emh.inbound.mime import Parsed


class Classifier(Protocol):
    def classify(self, features: MessageFeatures) -> MessageClass | None: ...


class ClassifierNone:
    """ADR-006: the pilot build's only classifier. It never answers; the rules decide alone."""

    def classify(self, features: MessageFeatures) -> MessageClass | None:  # noqa: ARG002 - the port's signature
        return None


@dataclass(frozen=True, slots=True)
class Intent:
    message_class: MessageClass
    source: str  # "security_verdict", "rule" or "none"
    rule_id: str | None
    ruleset_version: str


def features(parsed: Parsed, new_part: str, language: str) -> MessageFeatures:
    headers = {k.replace("-", "_"): v for k, v in parsed.headers.items()}
    flags = sorted(f.value for f in parsed.hard_formats)
    return MessageFeatures(
        language=language,
        headers=headers,
        content_type=parsed.content_type,
        new_part=new_part,
        attachment_flags=flags,
        has_attachments=bool(parsed.attachments),
    )


def decide(f: MessageFeatures, ruleset: RuleSet, verdict: EdgeVerdict, classifier: Classifier) -> Intent:
    if is_spam_or_phish(verdict):
        return Intent(MessageClass.NOISE_SPAM_PHISH, "security_verdict", None, ruleset.version)
    v = classify(ruleset, f)
    if v.message_class is not MessageClass.UNCLEAR:
        return Intent(v.message_class, "rule", v.rule_id, v.ruleset_version)
    guess = classifier.classify(f)
    if guess is not None and guess is not MessageClass.NOISE_SPAM_PHISH:  # a model may never emit spam (G-C03)
        return Intent(guess, "model", None, ruleset.version)
    return Intent(MessageClass.UNCLEAR, "none", None, ruleset.version)


def automation_signal(parsed: Parsed, verdict: EdgeVerdict) -> bool:
    """RFC 2369 List headers, RFC 3834 Auto-Submitted other than `no`, RFC 3464 and 8098 reports, the bulk verdict."""
    h = parsed.headers
    auto = h.get("auto-submitted", "no").strip().lower() != "no"
    listed = "list-id" in h or "list-unsubscribe" in h
    bulk = h.get("precedence", "").strip().lower() in ("bulk", "list", "junk") or verdict is EdgeVerdict.BULK
    return auto or listed or bulk or parsed.report_type is not None
