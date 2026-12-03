"""Trust, the high-risk scan and intent (Design 2A.8, 2A.9): DMARC from the tenant's own header only, high risk
first and always, lookalike domains by the case-folded TR39 skeleton (U6), spam and phishing only from the verdict."""

from pathlib import Path

import pytest
from mails import OWN_AUTH, PASS, raw

from emh.domain.enums import HighRiskReason, MessageClass, Trust
from emh.domain.normalize import ConfusableTable
from emh.domain.rules import MessageFeatures, RuleSet
from emh.inbound import intent, mime, risk, trust
from emh.inbound.edge import EdgeVerdict
from emh.inbound.mime import Caps
from emh.inbound.risk import RiskInput

ROOT = Path(__file__).resolve().parents[2]
TR39 = ConfusableTable.pinned(ROOT / "data/unicode/18.0.0/confusables.txt")
RULES = RuleSet.load(ROOT / "config/rules/intent-model.v1.yaml")
SUFFIXES = ["example.com", "example.net", "example.org"]
KNOWN = frozenset(
    {
        "kelmora.example.net",
        "brindle-settlements.example.com",
        "kinward-online.example.org",
        "hou-ops.example.org",
        "nexo.example.com",
    }
)
CAPS = Caps(157_286_400, 100)


@pytest.mark.parametrize(
    ("headers", "verdict", "expected"),
    [
        ([PASS], EdgeVerdict.CLEAN, Trust.PASSED),
        ([f"{OWN_AUTH}; spf=pass; dkim=pass; dmarc=fail"], EdgeVerdict.CLEAN, Trust.FAILED),
        ([f"{OWN_AUTH}; spf=softfail; dmarc=temperror"], EdgeVerdict.CLEAN, Trust.FAILED),
        ([f"{OWN_AUTH}; spf=pass; dkim=pass"], EdgeVerdict.CLEAN, Trust.NONE),
        ([f"{OWN_AUTH}; dmarc=bestguesspass"], EdgeVerdict.CLEAN, Trust.NONE),
        (["attacker.example.com; dmarc=pass", PASS], EdgeVerdict.CLEAN, Trust.NONE),  # the topmost is not the tenant's
        ([f"{OWN_AUTH}; dmarc=fail", "MX.KINWARD-MODEL.EXAMPLE.ORG; dmarc=pass"], EdgeVerdict.CLEAN, Trust.FAILED),
        ([f"{OWN_AUTH.upper()} 1; dmarc=pass"], EdgeVerdict.CLEAN, Trust.PASSED),
        ([], EdgeVerdict.CLEAN, Trust.NONE),
        ([PASS], EdgeVerdict.PHISH, Trust.FAILED),
        ([PASS], EdgeVerdict.SPAM, Trust.PASSED),
    ],
)
def test_trust_reads_only_the_tenants_topmost_header(headers: list[str], verdict: EdgeVerdict, expected: Trust) -> None:
    assert trust.evaluate(headers, OWN_AUTH, verdict) is expected


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Please note our new bank account for all invoices.", HighRiskReason.BANK_CHANGE),
        ("Hemos cambiado: nueva cuenta bancaria desde hoy.", HighRiskReason.BANK_CHANGE),
        ("Veuillez noter nos nouvelles coordonnées bancaires.", HighRiskReason.BANK_CHANGE),
        ("Our nеw bаnk account is below.", HighRiskReason.BANK_CHANGE),  # Cyrillic e and a
        ("Kindly send payment to the account below.", HighRiskReason.PAYMENT_ROUTE_CHANGE),
        ("Urgent release of the container please, today.", HighRiskReason.URGENT_RELEASE),
        ("Necesitamos una liberación urgente.", HighRiskReason.URGENT_RELEASE),
        ("Merci de débloquer immédiatement la marchandise.", HighRiskReason.URGENT_RELEASE),
        ("Please use the new delivery address from now on.", HighRiskReason.DELIVERY_ADDRESS_CHANGE),
        ("We need to change the consignee on S900000010.", HighRiskReason.CONSIGNEE_CHANGE),
    ],
)
def test_content_triggers_in_each_active_language(text: str, reason: HighRiskReason) -> None:
    r = RiskInput(text, "Status S900000010", "nella@kelmora.example.net", None, None, KNOWN)
    assert reason in risk.scan(r, SUFFIXES, TR39)


def test_phrases_are_whole_words_and_the_subject_counts() -> None:
    r = RiskInput("our renew bank accounts team", "", "nella@kelmora.example.net", None, None, KNOWN)
    assert risk.scan(r, SUFFIXES, TR39) == []
    r = RiskInput("Where is S900000010?", "URGENT RELEASE S900000010", "nella@kelmora.example.net", None, None, KNOWN)
    assert risk.scan(r, SUFFIXES, TR39) == [HighRiskReason.URGENT_RELEASE]
    assert risk.content_reasons(["new iban"], None) == {HighRiskReason.BANK_CHANGE}


@pytest.mark.parametrize(
    ("domain", "is_lookalike"),
    [
        ("kelmora.example.net", False),  # the partner itself
        ("mail.kelmora.example.net", False),  # a subdomain of the same registrable domain
        ("keImora.example.net", True),  # capital I for l: the case-folded skeleton (U6)
        ("ke1mora.example.net", True),  # digit one for l
        ("kelmоra.example.net", True),  # Cyrillic o
        ("kelmora.example.com", False),  # top-level swap needs eight characters and more
        ("kelmra.example.net", False),  # edit distance needs eight characters and more
        ("kinward-0nline.example.org", True),  # zero for o
        ("kinward-onIine.example.org", True),
        ("kinward-onlin.example.org", True),  # omission
        ("kinward-onlinne.example.org", True),  # repetition
        ("kinward-olnine.example.org", True),  # transposition
        ("kinwardonline.example.org", True),  # hyphenation
        ("kinward-online.example.com", True),  # top-level swap
        ("kinward-online-billing.example.org", True),  # embedding
        ("brindle-settlements.example.com", False),
        ("brindle-settlement.example.com", True),
        ("hou-0ps.example.org", True),
        ("nex0.example.com", False),  # under five characters: ignored
        ("totally-different.example.com", False),
        ("abc.example.com", False),
    ],
)
def test_lookalike_domains(domain: str, is_lookalike: bool) -> None:
    assert risk.lookalike(domain, KNOWN, SUFFIXES, TR39) is is_lookalike


def test_registrable_domains_without_a_known_suffix() -> None:
    assert risk.registrable("a.b.partner.test", SUFFIXES) == risk.Registrable("partner", "test")
    assert risk.registrable("Kelmora.Example.NET.", SUFFIXES).domain == "kelmora.example.net"
    assert risk.registrable("Kelmora.Example.NET.", SUFFIXES).label == "Kelmora"
    assert risk.domain_of("x@KeImora.example.net") == "KeImora.example.net" and risk.domain_of(None) is None
    assert risk.domain_of("no-at-sign") is None and risk.domain_of("x@") is None
    assert risk.lookalike("keImora.example.net", KNOWN, SUFFIXES, None) is False  # without the table only case folds
    assert risk.lookalike("KELMORA.example.net", KNOWN, SUFFIXES, None) is False


def test_sender_and_reply_to_must_be_an_organization_of_the_job() -> None:
    job = frozenset({"kelmora.example.net"})
    r = RiskInput("Where is it?", "", "nella@mail.kelmora.example.net", "pay@elsewhere.example.com", job, KNOWN)
    assert risk.scan(r, SUFFIXES, TR39) == [HighRiskReason.REPLY_TO_MISMATCH]
    r = RiskInput("Where is it?", "", "x@stillrook.example.org", None, job, KNOWN)
    assert risk.scan(r, SUFFIXES, TR39) == [HighRiskReason.SENDER_DOMAIN_MISMATCH]
    r = RiskInput("Where is it?", "", "nella@keImora.example.net", "nella@keImora.example.net", job, KNOWN)
    assert risk.scan(r, SUFFIXES, TR39) == [
        HighRiskReason.LOOKALIKE_DOMAIN,
        HighRiskReason.REPLY_TO_MISMATCH,
        HighRiskReason.SENDER_DOMAIN_MISMATCH,
    ]
    assert risk.scan(RiskInput("Where?", "", "x@stillrook.example.org", "y@other.example.com", None, KNOWN), SUFFIXES, TR39) == []


def test_spam_and_phishing_come_only_from_the_verdict() -> None:
    p = mime.parse(raw(text="Where is S900000010? Free prize, click here"), CAPS)
    f = intent.features(p, "Where is S900000010? Free prize, click here", "en")
    none = intent.ClassifierNone()
    assert intent.decide(f, RULES, EdgeVerdict.PHISH, none).message_class is MessageClass.NOISE_SPAM_PHISH
    assert intent.decide(f, RULES, EdgeVerdict.SPAM, none).source == "security_verdict"
    clean = intent.decide(f, RULES, EdgeVerdict.CLEAN, none)
    assert (clean.message_class, clean.source, clean.rule_id) == (MessageClass.STATUS_INQUIRY, "rule", "status-inquiry")
    unclear = intent.decide(intent.features(p, "Hello", "en"), RULES, EdgeVerdict.CLEAN, none)
    assert (unclear.message_class, unclear.source) == (MessageClass.UNCLEAR, "none")


def test_a_classifier_may_answer_for_unclear_but_never_with_spam() -> None:
    class Fixed:
        def __init__(self, c: MessageClass) -> None:
            self.c = c

        def classify(self, _features: MessageFeatures) -> MessageClass | None:
            return self.c

    f = MessageFeatures(language="en", new_part="Hello")
    assert intent.decide(f, RULES, EdgeVerdict.CLEAN, Fixed(MessageClass.CARRIER_NOTICE)).source == "model"
    assert intent.decide(f, RULES, EdgeVerdict.CLEAN, Fixed(MessageClass.NOISE_SPAM_PHISH)).message_class is MessageClass.UNCLEAR


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({}, False),
        ({"Auto-Submitted": "no"}, False),
        ({"Auto-Submitted": "auto-replied"}, True),
        ({"List-Id": "<news.tidemallow.example.org>"}, True),
        ({"List-Unsubscribe": "<mailto:x@tidemallow.example.org>"}, True),
        ({"Precedence": "bulk"}, True),
        ({"Precedence": "junk"}, True),
    ],
)
def test_automation_signals(headers: dict[str, str], expected: bool) -> None:
    p = mime.parse(raw(headers=headers), CAPS)
    assert intent.automation_signal(p, EdgeVerdict.CLEAN) is expected
    assert intent.automation_signal(p, EdgeVerdict.BULK)
    f = intent.features(p, "x", "en")
    assert set(f.headers) <= {"auto_submitted", "precedence", "list_id", "list_unsubscribe", "x_auto_response_suppress"}
