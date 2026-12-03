"""IN6 and IN7 units: the follow-up facts a message brings, the draft refusals and the payment-field deny-list,
the receiving settings, and the pipeline's less common paths."""

import datetime as dt
from pathlib import Path
from typing import Any

import pytest
from mails import raw
from pydantic import ValidationError
from receiving import BOX, NOW, receiver

from emh.domain.enums import MessageClass, ReviewReason, State
from emh.domain.facts import FactKind
from emh.inbound import draft, followup, mime, separate
from emh.inbound.mime import Caps
from emh.inbound.separate import MarkerSet
from emh.inbound.settings import ReceivingSettings

ROOT = Path(__file__).resolve().parents[2]
MARKERS = MarkerSet.load(ROOT / "config/examples/quote-markers.yaml")
CAPS = Caps(157_286_400, 100)
SETTINGS = ReceivingSettings.load(ROOT / "config/examples/receiving-hou01.yaml")


def kinds(
    data: bytes, *, requested: str | None = "commercial_invoice", other_job: bool = False, automation: bool = False
) -> list[Any]:
    p = mime.parse(data, CAPS)
    parts = separate.split(p.text, MARKERS)
    return [
        (f.kind, f.document_type)
        for f in followup.message_facts(p, parts, requested_type=requested, other_job=other_job, automation=automation)
    ]


def test_never_close_facts() -> None:
    assert (FactKind.OUT_OF_OFFICE, None) in kinds(raw(subject="Respuesta automática: S900000010"))
    assert (FactKind.OUT_OF_OFFICE, None) in kinds(raw(headers={"X-Auto-Response-Suppress": "All"}))
    assert (FactKind.OTHER_JOB_MAIL, None) in kinds(raw(), other_job=True)
    assert kinds(raw(text="> only our request"))[0] == (FactKind.QUOTE_ONLY_REPLY, None)
    assert kinds(raw(text="ok"), automation=True) == [(FactKind.AUTOMATION_SIGNAL, None)]
    assert kinds(raw(text="ok", subject="Automatic reply: x"), automation=True) == [(FactKind.OUT_OF_OFFICE, None)]
    report = (
        b'From: postmaster@relay.example.com\r\nContent-Type: multipart/report; report-type={t}; boundary="B"\r\n\r\n'
        b"--B\r\nContent-Type: text/plain\r\n\r\nReport.\r\n--B--\r\n"
    )
    assert (FactKind.DELIVERY_REPORT, None) in kinds(report.replace(b"{t}", b"delivery-status"))
    assert (FactKind.READ_RECEIPT, None) in kinds(report.replace(b"{t}", b"disposition-notification"))
    assert kinds(raw(text="Thanks, noted.")) == []


@pytest.mark.parametrize(
    ("name", "doc"),
    [
        ("commercial_invoice_S900000010.pdf", "commercial_invoice"),
        ("Factura comercial 4711.pdf", "commercial_invoice"),
        ("CI_4711.pdf", "commercial_invoice"),
        ("packing-list.xlsx", "packing_list"),
        ("Connaissement.pdf", "bill_of_lading"),
        ("POD signed.jpg", "proof_of_delivery"),
        ("certificat d'origine.pdf", "certificate_of_origin"),
        ("photo.jpg", None),
    ],
)
def test_attachment_names_decide_the_document_type(name: str, doc: str | None) -> None:
    assert followup.document_type_of(name) == doc


def test_attachments_and_not_yet() -> None:
    facts = kinds(
        raw(text="Pas encore, demain.", attachments=[("photo.jpg", "image/jpeg", b"x"), ("CI_1.pdf", "application/pdf", b"y")])
    )
    assert facts == [
        (FactKind.NOT_YET, None),
        (FactKind.REQUESTED_ATTACHMENT, "other"),
        (FactKind.REQUESTED_ATTACHMENT, "commercial_invoice"),
    ]


def test_every_draft_refusal_has_its_reason() -> None:
    r = receiver()
    out = r.receive(raw(), BOX, "AAMkAGI2-001", NOW)
    item, p = out.workitem, mime.parse(raw(), CAPS)
    s = SETTINGS.draft
    assert draft.refusal(item, p, forward=False, settings=s, party=True) is None
    assert draft.refusal(item, p, forward=False, settings=s) == "not_a_party"  # a status goes only to the job's parties
    assert draft.refusal(item.evolve({"risk": {"high_risk": True, "reasons": ["bank_change"], "trust": "passed"},
                                      "state": "review", "tier": None, "due_at": None, "job": None, "job_resolution": "none",
                                      "review": {"reason": "high_risk_bank_change", "due_at": NOW.isoformat()},
                                      "history": [*[h.to_obj() for h in item.history or []][:1],
                                                  {"at": NOW.isoformat(), "from": "assigned", "to": "review", "fact": "sent_to_review"}]}),
                         p, forward=False, settings=s, party=True) == "no_strict_link"  # fmt: skip
    risky = item.model_construct(
        **{**dict(item), "risk": item.risk.model_construct(high_risk=True, reasons=[], trust=item.risk.trust)}
    )
    assert draft.refusal(risky, p, forward=False, settings=s, party=True) == "high_risk"
    untrusted = item.model_construct(
        **{**dict(item), "risk": item.risk.model_construct(high_risk=False, reasons=[], trust="failed")}
    )
    assert draft.refusal(untrusted, p, forward=False, settings=s, party=True) == "trust"
    other = item.model_construct(**{**dict(item), "class_": MessageClass.CHANGE_REQUEST})
    assert draft.refusal(other, p, forward=False, settings=s, party=True) == "not_a_status_inquiry"
    assert draft.refusal(item, p, forward=True, settings=s, party=True) == "forward"
    for headers in (
        {"Auto-Submitted": "auto-generated"},
        {"Precedence": "list"},
        {"List-Id": "<x.example.org>"},
        {"List-Unsubscribe": "<mailto:x@x.example.org>"},
    ):
        assert draft.refusal(item, mime.parse(raw(headers=headers), CAPS), forward=False, settings=s, party=True) == "automation"


def test_the_deny_list_stops_a_draft_with_a_payment_field() -> None:
    r = receiver()
    out = r.receive(raw(), BOX, "AAMkAGI2-001", NOW)
    job = {"milestones": [{"event": "bank_hold", "at": "2026-11-30"}], "eta": None}
    result = draft.propose(
        out.workitem, mime.parse(raw(), CAPS), forward=False, language="en", job=job, team="OCEAN-IMPORT", mailbox_code=BOX,
        settings=SETTINGS.draft, sent_today={}, sender_domain="kelmora.example.net", at=NOW, rule_version="v", party=True,
    )  # fmt: skip
    assert isinstance(result, draft.Refusal) and result.reason == "payment_field"
    plain = draft.propose(
        out.workitem, mime.parse(raw(), CAPS), forward=False, language="de", job={}, team="OCEAN-IMPORT", mailbox_code=BOX,
        settings=SETTINGS.draft, sent_today={}, sender_domain="kelmora.example.net", at=NOW, rule_version="v", party=True,
    )  # fmt: skip
    assert isinstance(plain, draft.DraftProposal) and plain.text.startswith("Hello")  # DE is off: English
    assert "booking received" in plain.text and draft.PAYMENT_FIELDS.search(plain.text) is None


def test_settings_are_strict_data() -> None:
    assert SETTINGS.forward_min_quote_chars == 200 and SETTINGS.max_page_crashes == 2
    assert MessageClass.STATUS_INQUIRY in SETTINGS.they_wait_classes
    data = SETTINGS.model_dump(mode="json")
    for change in ({"provenance_min_chars": 10}, {"own_authserv_id": "MX.Example.org"}, {"extra": 1}, {"max_page_crashes": 3}):
        with pytest.raises(ValidationError):
            ReceivingSettings.model_validate({**data, **change})


def test_unusual_pipeline_paths() -> None:
    r = receiver()
    no_id = r.receive(raw(message_id=None, text="Hello", subject="Hello"), BOX, "AAMkAGI2-010", NOW)
    assert no_id.workitem.identity.kind.value == "fingerprint" and no_id.workitem.state is State.ASSIGNED
    broken = b"From: x@kelmora.example.net\r\nMessage-ID: <b@kelmora.example.net>\r\nContent-Type: multipart/mixed\r\n\r\nno boundary\r\n"
    defect = r.receive(broken, BOX, "AAMkAGI2-011", NOW)
    assert ReviewReason.PARSER_DEFECT in defect.review_reasons
    request = raw(
        text="Please send the commercial invoice for S900000010.",
        sender="jd@kinward-model.example.org",
        message_id=None,
        auth=None,
    )
    wid, _ = r.sent(request, BOX, "AAMkAGI2-012", request_type="commercial_invoice")
    assert wid is not None and r.items[wid].state is State.WAITING_ON_THEM
    request2 = raw(
        text="Please send the packing list for S900000010.",
        subject="PL",
        sender="jd@kinward-model.example.org",
        message_id="<req-9@kinward-model.example.org>",
        auth=None,
    )
    wid2, _ = r.sent(request2, BOX, "AAMkAGI2-013", request_type="packing_list")
    quiet = r.receive(
        raw(
            text="Thanks, noted.",
            subject="Re: PL",
            message_id="<q@kelmora.example.net>",
            in_reply_to="<req-9@kinward-model.example.org>",
        ),
        BOX,
        "AAMkAGI2-014",
        NOW,
    )
    assert quiet.followed_up == (wid2, ())


def test_subject_prefix_removal_stops_after_fifty_rounds() -> None:
    subject = "Re: " * 60 + "Status"
    cleaned, forward = separate.clean_subject(subject, MARKERS)
    assert cleaned.startswith("Re:") and cleaned.endswith("Status") and not forward


def test_thread_references_count_each_id_once() -> None:
    from emh.inbound.threads import ThreadEntry, ThreadMemory

    mem = ThreadMemory()
    mem.add("<a@x.example.org>", ThreadEntry("t", "S900000010", "w", None, True))
    v = mem.view("<a@x.example.org>", ["<a@x.example.org>", "<a@x.example.org>", "bad"])
    assert v.texts == ("t",) and v.unknown_ids == ()


def test_replacement_at_eight_characters_is_a_lookalike() -> None:
    from emh.inbound import risk

    assert risk.lookalike("kinward-onlime.example.org", ["kinward-online.example.org"], ["example.org"], None)
    assert not risk._distance_one("abcdefgh", "abdcefhg")
    assert dt.date(2026, 11, 30).weekday() == 0
