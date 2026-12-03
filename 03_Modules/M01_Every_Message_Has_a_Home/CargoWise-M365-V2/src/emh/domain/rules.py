"""Rules as data (Design 2A.8, stage 2): versioned rule files, a closed vocabulary, first match by priority.

What the vocabulary cannot express is not allowed:
- no condition on the sender (address, domain, display name): "this sender is noise" cannot be written
- noise classes only from automation signals (headers, a report content type), never from words in the text
- spam and phishing only from the security verdict at the door (IN1), never from a rule (EM09 G-C03)
- a phrase matches whole words only (EM09 G-C10)
- priorities are unique, so the order of rules is never ambiguous
No match gives `unclear`, which a person sees anyway. Review decisions become labels, never rules.
"""

import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from emh.domain.enums import NOISE_CLASSES, MessageClass

# Content types that only machines send: delivery and read reports (EM09 G-C02). Any other type is not automation.
AUTOMATION_CONTENT_TYPES = ("multipart/report", "message/delivery-status", "message/disposition-notification")
# Classes a rule may never emit: the security verdict at the door sets them, and they always reach a person.
NOT_FROM_RULES = frozenset({MessageClass.NOISE_SPAM_PHISH})

HeaderName = Literal["auto_submitted", "precedence", "list_unsubscribe", "list_id", "x_auto_response_suppress"]
AttachmentFlag = Literal["image_only", "password_protected", "tnef", "calendar", "smime_encrypted", "broken_charset"]
Language = Literal["en", "es", "fr", "de", "pt"]
Phrase = Annotated[str, StringConstraints(min_length=2, max_length=80)]
RuleId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{2,47}$")]


class When(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    header_present: list[HeaderName] = Field(default_factory=list)
    header_not: dict[HeaderName, list[str]] = Field(default_factory=dict)
    content_type_prefix: str | None = None
    language: list[Language] = Field(default_factory=list)
    new_part_any: list[Phrase] = Field(default_factory=list)
    has_attachments: bool | None = None
    attachment_flag_any: list[AttachmentFlag] = Field(default_factory=list)

    def automation_content_type(self) -> bool:
        prefix = (self.content_type_prefix or "").strip().lower()
        return any(prefix.startswith(t) for t in AUTOMATION_CONTENT_TYPES)

    def automation_only(self) -> bool:
        uses_automation = bool(self.header_present or self.header_not) or self.automation_content_type()
        return uses_automation and not self.new_part_any

    def empty(self) -> bool:
        return not (
            self.header_present
            or self.header_not
            or self.content_type_prefix
            or self.language
            or self.new_part_any
            or self.has_attachments is not None
            or self.attachment_flag_any
        )


class Then(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    class_: MessageClass = Field(alias="class")


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    id: RuleId
    priority: Annotated[int, Field(ge=1, le=10_000)]
    when: When
    then: Then

    @model_validator(mode="after")
    def _guards(self) -> Self:
        if self.when.empty():
            raise ValueError(f"rule {self.id} matches everything")
        if self.then.class_ in NOT_FROM_RULES:
            raise ValueError(f"rule {self.id}: spam and phishing come only from the security verdict, never from a rule")
        if self.then.class_ in NOISE_CLASSES and not self.when.automation_only():
            raise ValueError(f"rule {self.id}: noise only from automation signals, never from words")
        return self


class RuleSet(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    schema_version: Literal["rules.v1"]
    ruleset: RuleId
    version: Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\.[0-9]{1,3}$")]
    rules: Annotated[list[Rule], Field(min_length=1)]

    @model_validator(mode="after")
    def _unique(self) -> Self:
        ids = [r.id for r in self.rules]
        prios = [r.priority for r in self.rules]
        if len(set(ids)) != len(ids):
            raise ValueError("rule IDs must be unique")
        if len(set(prios)) != len(prios):
            raise ValueError("priorities must be unique")
        return self

    @classmethod
    def load(cls, path: Path) -> "RuleSet":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return cls.model_validate_json(json.dumps(data))  # strict JSON mode: no coercion


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _phrase_in(phrase: str, text: str) -> bool:
    """A folded phrase as whole words: `where is` does not match `where isn't`, `estado de` not `estado del`."""
    return re.search(rf"(?<!\w){re.escape(_fold(phrase))}(?!\w)", text) is not None


@dataclass(frozen=True, slots=True)
class MessageFeatures:
    language: str
    headers: Mapping[str, str] = field(default_factory=dict)  # only the closed header names
    content_type: str = "text/plain"
    new_part: str = ""
    attachment_flags: Sequence[str] = ()
    has_attachments: bool = False


@dataclass(frozen=True, slots=True)
class Verdict:
    message_class: MessageClass
    rule_id: str | None
    ruleset_version: str


def _matches(when: When, f: MessageFeatures) -> bool:
    if any(h not in f.headers for h in when.header_present):
        return False
    for h, banned in when.header_not.items():
        if h not in f.headers or f.headers[h].strip().lower() in {b.lower() for b in banned}:
            return False
    if when.content_type_prefix is not None and not f.content_type.lower().startswith(when.content_type_prefix.lower()):
        return False
    if when.language and f.language not in when.language:
        return False
    if when.new_part_any:
        text = _fold(f.new_part)
        if not any(_phrase_in(p, text) for p in when.new_part_any):
            return False
    if when.has_attachments is not None and f.has_attachments != when.has_attachments:
        return False
    return not (when.attachment_flag_any and not set(when.attachment_flag_any) & set(f.attachment_flags))


def classify(ruleset: RuleSet, features: MessageFeatures) -> Verdict:
    for rule in sorted(ruleset.rules, key=lambda r: r.priority):
        if _matches(rule.when, features):
            return Verdict(rule.then.class_, rule.id, ruleset.version)
    return Verdict(MessageClass.UNCLEAR, None, ruleset.version)
