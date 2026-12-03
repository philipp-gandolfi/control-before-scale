"""Rules as data: the closed vocabulary, its guards, and first match by priority."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from emh.domain.enums import MessageClass
from emh.domain.rules import MessageFeatures, RuleSet, classify

RULES = Path(__file__).resolve().parents[2] / "config" / "rules" / "intent-model.v1.yaml"


@pytest.fixture(scope="module")
def ruleset() -> RuleSet:
    return RuleSet.load(RULES)


@pytest.mark.parametrize(
    ("features", "expected"),
    [
        (MessageFeatures("en", new_part="Hi, where is my container?"), MessageClass.STATUS_INQUIRY),
        (MessageFeatures("es", new_part="Buenos días, ¿dónde está el contenedor?"), MessageClass.STATUS_INQUIRY),
        (MessageFeatures("fr", new_part="Bonjour, où en est la livraison ?"), MessageClass.STATUS_INQUIRY),
        (MessageFeatures("en", new_part="Please send a rate request for 2x40HC"), MessageClass.QUOTE_OR_RATE_REQUEST),
        (
            MessageFeatures("fr", new_part="Veuillez trouver ci-joint la facture", has_attachments=True),
            MessageClass.DOCUMENT_RECEIVED,
        ),
        (MessageFeatures("en", new_part="Please find attached", has_attachments=False), MessageClass.UNCLEAR),
        (MessageFeatures("en", headers={"auto_submitted": "auto-replied"}, new_part="where is"), MessageClass.NOISE_AUTO_REPLY),
        (MessageFeatures("en", headers={"auto_submitted": "no"}, new_part="where is"), MessageClass.STATUS_INQUIRY),
        (MessageFeatures("en", content_type="multipart/report; report-type=delivery-status"), MessageClass.NOISE_NDR),
        (MessageFeatures("en", headers={"list_unsubscribe": "<mailto:x@news.example>"}), MessageClass.NOISE_NEWSLETTER),
        (MessageFeatures("de", new_part="Wo ist mein Container?"), MessageClass.UNCLEAR),  # DE is prepared, not active
        (MessageFeatures("en", new_part="Hello"), MessageClass.UNCLEAR),
    ],
)
def test_classify(ruleset: RuleSet, features: MessageFeatures, expected: MessageClass) -> None:
    verdict = classify(ruleset, features)
    assert verdict.message_class is expected
    assert verdict.ruleset_version == "2026-11-28.1"
    assert (verdict.rule_id is None) == (expected is MessageClass.UNCLEAR)


def load(rules: list[dict[str, Any]]) -> RuleSet:
    return RuleSet.model_validate_json(
        json.dumps({"schema_version": "rules.v1", "ruleset": "test-rules", "version": "2026-11-28.1", "rules": rules})
    )


@pytest.mark.parametrize(
    ("rules", "message"),
    [
        (
            [
                {
                    "id": "sender-noise",
                    "priority": 1,
                    "when": {"sender_domain": "partner-model.example"},
                    "then": {"class": "noise_newsletter"},
                }
            ],
            "Extra inputs are not permitted",
        ),
        (
            [
                {
                    "id": "word-noise",
                    "priority": 1,
                    "when": {"new_part_any": ["unsubscribe"]},
                    "then": {"class": "noise_newsletter"},
                }
            ],
            "noise only from automation signals",
        ),
        ([{"id": "everything", "priority": 1, "when": {}, "then": {"class": "status_inquiry"}}], "matches everything"),
        (
            [
                {"id": "rule-one", "priority": 5, "when": {"language": ["en"]}, "then": {"class": "unclear"}},
                {"id": "rule-two", "priority": 5, "when": {"language": ["fr"]}, "then": {"class": "unclear"}},
            ],
            "priorities",
        ),
        (
            [
                {"id": "rule-one", "priority": 5, "when": {"language": ["en"]}, "then": {"class": "unclear"}},
                {"id": "rule-one", "priority": 6, "when": {"language": ["fr"]}, "then": {"class": "unclear"}},
            ],
            "rule IDs",
        ),
        (
            [{"id": "bad-header", "priority": 1, "when": {"header_present": ["x_mailer"]}, "then": {"class": "unclear"}}],
            "x_mailer",
        ),
        (
            [{"id": "string-priority", "priority": "1", "when": {"language": ["en"]}, "then": {"class": "unclear"}}],
            "valid integer",
        ),
    ],
)
def test_guards(rules: list[dict[str, Any]], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load(rules)
