"""The receiving pipeline end to end, IN1 to IN7, on MODEL mail and a synthetic read model. Every work item it
produces passes both layers of `workitem.v1`, and every proposal both layers of `action.v1`."""

import datetime as dt

from mails import OWN_AUTH, raw
from receiving import BOX, NOW, Clock, readmodel, receiver

from emh import contracts
from emh.domain.enums import ClosureMethod, JobResolution, MessageClass, ReviewReason, State, Tier
from emh.domain.model import WorkItem
from emh.inbound.edge import EdgeVerdict
from emh.inbound.pipeline import Outcome

PHISH = "SFV:SPM;CAT:PHSH;SCL:9"


def valid(item: WorkItem) -> WorkItem:
    assert contracts.check("workitem.v1", item.to_obj()) == [], item.to_obj()
    return item


def receive(r, data: bytes, box: str = BOX, n: int = 1) -> Outcome:
    out = r.receive(data, box, f"AAMkAGI2-{n:03d}", NOW)
    valid(out.workitem)
    for row in out.proposals:
        assert contracts.check("action.v1", row) == []
    return out


def test_a_clean_status_inquiry_links_waits_and_gets_a_draft_proposal() -> None:
    r = receiver()
    out = receive(r, raw())
    item = out.workitem
    assert (item.job_resolution, item.job, item.class_) == (JobResolution.RESOLVED, "S900000010", MessageClass.STATUS_INQUIRY)
    assert item.state is State.WAITING_ON_US and item.tier is Tier.TW
    assert item.due_at == dt.datetime(2026, 11, 30, 17, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))  # an A client: same day
    assert item.owner is not None and item.owner.owner_ref == "staff:0a1b2c3d4e5f6071"  # the client assignment (W21)
    assert out.draft is not None and out.draft_refusal is None and out.review_reasons == ()
    assert out.draft.token == out.draft.row["key_label"] and "S900000010" in out.draft.text
    assert "Nella" not in out.draft.text and "where is" not in out.draft.text.lower()  # built from the read model only
    assert out.verdict is EdgeVerdict.CLEAN and out.link is not None and out.link.profile == "strict"


def test_spanish_and_french_inquiries_get_a_draft_in_their_language() -> None:
    r = receiver()
    es = receive(r, raw(text="Hola, ¿dónde está S900000010? Gracias", message_id="<es@kelmora.example.net>"), n=1)
    fr = receive(r, raw(text="Bonjour, où en est S900000010 ? Merci", message_id="<fr@kelmora.example.net>"), n=2)
    assert es.draft is not None and es.draft.language == "es" and es.draft.text.startswith("Hola")
    assert fr.draft is not None and fr.draft.language == "fr" and fr.draft.text.startswith("Bonjour")


def test_a_bank_change_is_high_risk_with_a_suggested_job_and_no_draft() -> None:
    out = receive(receiver(), raw(text="Where is S900000010? Also note our new bank account for the invoice."))
    item = out.workitem
    assert item.state is State.REVIEW and item.risk.high_risk and item.job is None and item.job_suggested == "S900000010"
    assert item.review is not None and item.review.reason is ReviewReason.HIGH_RISK_BANK_CHANGE
    assert out.draft is None and out.draft_refusal == "review"


def test_high_risk_without_a_verified_number_names_that_instead() -> None:
    out = receive(receiver(), raw(text="Urgent release of S900000011 please", sender="x@aldervane.example.com"))
    assert out.workitem.review is not None and out.workitem.review.reason is ReviewReason.NO_VERIFIED_PHONE
    assert ReviewReason.NO_VERIFIED_PHONE in out.review_reasons and out.risk_reasons


def test_o10_phishing_stays_in_the_inbox_on_the_review_list() -> None:
    out = receive(receiver(), raw(antispam=PHISH))
    item = out.workitem
    assert item.class_ is MessageClass.NOISE_SPAM_PHISH and item.state is State.REVIEW
    assert item.review is not None and item.review.reason is ReviewReason.SECURITY_VERDICT
    assert item.job_resolution is JobResolution.NONE and item.job is None and out.draft is None
    assert all(d.folder_code is None for d in item.deliveries)  # no filing proposal: it stays in the inbox


def test_o10_spam_with_passed_dmarc_still_never_links() -> None:
    out = receive(receiver(), raw(antispam="CAT:SPM;SFV:SPM"))
    assert out.workitem.job_resolution is JobResolution.NONE and out.workitem.review is not None
    assert out.workitem.review.reason is ReviewReason.SECURITY_VERDICT and out.workitem.risk.trust.value == "passed"


def test_o10_phishing_that_is_also_high_risk_is_reviewed_for_the_risk() -> None:
    out = receive(receiver(), raw(antispam=PHISH, text="Our new bank account for S900000010"))
    assert out.workitem.class_ is MessageClass.NOISE_SPAM_PHISH and out.workitem.risk.high_risk
    assert out.workitem.review is not None and out.workitem.review.reason is ReviewReason.HIGH_RISK_BANK_CHANGE
    assert ReviewReason.SECURITY_VERDICT in out.review_reasons


def test_a_newsletter_goes_to_noise_after_the_risk_scan() -> None:
    out = receive(
        receiver(),
        raw(
            text="Monthly yard bulletin",
            subject="Bulletin",
            headers={"List-Unsubscribe": "<mailto:x@tidemallow.example.org>"},
            sender="news@tidemallow.example.org",
        ),
    )
    assert out.workitem.state is State.NOISE and out.workitem.class_ is MessageClass.NOISE_NEWSLETTER
    risky = receive(
        receiver(), raw(text="Note our new bank account", headers={"List-Unsubscribe": "<mailto:x@tidemallow.example.org>"})
    )
    assert risky.workitem.state is State.REVIEW  # high risk first, whatever the class


def test_a_failed_delivery_report_goes_to_review() -> None:
    dsn = (
        b"From: postmaster@relay.example.com\r\nMessage-ID: <dsn-1@relay.example.com>\r\n"
        b"Authentication-Results: " + OWN_AUTH.encode() + b"; dmarc=pass\r\n"
        b'Content-Type: multipart/report; report-type=delivery-status; boundary="B"\r\n\r\n'
        b"--B\r\nContent-Type: text/plain\r\n\r\nDelivery failed.\r\n"
        b"--B\r\nContent-Type: message/delivery-status\r\n\r\nReporting-MTA: dns; relay.example.com\r\n\r\n"
        b"Final-Recipient: rfc822; x@kelmora.example.net\r\nAction: failed\r\nStatus: 5.1.1\r\n\r\n--B--\r\n"
    )
    out = receive(receiver(), dsn)
    assert out.workitem.class_ is MessageClass.NOISE_NDR and out.workitem.review is not None
    assert out.workitem.review.reason is ReviewReason.DELIVERY_FAILURE_REPORT


def test_failed_trust_never_links_or_drafts() -> None:
    out = receive(receiver(), raw(auth=f"{OWN_AUTH}; spf=fail; dkim=fail; dmarc=fail"))
    assert out.workitem.job_resolution is JobResolution.NONE and out.workitem.job_suggested == "S900000010"
    assert out.workitem.review is not None and out.workitem.review.reason is ReviewReason.TRUST_FAILED and out.draft is None


def test_hard_formats_caps_and_stale_read_models_go_to_review() -> None:
    tnef = receive(receiver(), raw(attachments=[("winmail.dat", "application/ms-tnef", b"x")]))
    assert tnef.workitem.review is not None and tnef.workitem.review.reason is ReviewReason.HARD_FORMAT
    big = receiver(config_caps=None) if False else receiver()
    big.config["caps"]["mime_bytes"] = 100
    capped = receive(big, raw())
    assert capped.workitem.review is not None and capped.workitem.review.reason is ReviewReason.CAP_EXCEEDED
    old = receiver(model=readmodel(NOW - dt.timedelta(hours=3)))
    stale = receive(old, raw())
    assert stale.workitem.review is not None and stale.workitem.review.reason is ReviewReason.STALE_READMODEL


def test_a_reference_only_in_the_quote_is_reviewed_with_a_suggestion() -> None:
    text = "Any news?\n\nOn Mon, Nov 30, 2026 at 8:00 AM John Doe (MODEL) <jd@kinward-model.example.org> wrote:\n> Your job S900000010"
    out = receive(receiver(), raw(text=text, subject="Re: shipment"))
    assert out.workitem.job_resolution is JobResolution.NONE and out.workitem.job_suggested == "S900000010"
    assert out.workitem.review is not None and out.workitem.review.reason is ReviewReason.QUOTE_ONLY_REFERENCE


def test_another_delivery_adds_a_delivery_and_decides_nothing_again() -> None:
    r = receiver(mailboxes=2)
    first = receive(r, raw(), BOX, 1)
    again = r.receive(raw(), "OCEAN-IMPORT-HOU02", "AAMkAGI2-900", NOW)
    assert not again.new_item and again.workitem.workitem_id == first.workitem.workitem_id
    assert len(again.workitem.deliveries) == 2 and again.draft is None and valid(again.workitem)
    same = r.receive(raw(), "OCEAN-IMPORT-HOU02", "AAMkAGI2-900", NOW)
    assert len(same.workitem.deliveries) == 2


def test_a_collision_sends_both_rows_to_review() -> None:
    r = receiver()
    first = receive(r, raw(text="Hello, how are you?", subject="Hello"), n=1)
    assert first.workitem.state is State.ASSIGNED
    second = receive(r, raw(text="A different body", subject="Hello"), n=2)
    assert second.workitem.review is not None and second.workitem.review.reason is ReviewReason.IDENTITY_COLLISION
    other = valid(r.items[first.workitem.workitem_id])
    assert other.state is State.REVIEW and other.review is not None and other.review.reason is ReviewReason.IDENTITY_COLLISION
    assert other.identity.collision_id == second.workitem.identity.collision_id is not None


def test_a_forward_links_to_its_original_only_with_a_long_enough_quote() -> None:
    r = receiver()
    body = "Please find attached the commercial invoice for our shipment. " * 4
    receive(r, raw(text=body, subject="Invoice", attachments=[("ci.pdf", "application/pdf", b"%PDF-1")]), n=1)
    fwd_text = f"FYI\n---------- Forwarded message ---------\nFrom: Nella\nDate: Mon\nSubject: Invoice\nTo: Desk\n\n{body}"
    linked = receive(
        r,
        raw(
            text=fwd_text,
            subject="Fwd: Invoice",
            message_id="<fwd-1@kelmora.example.net>",
            attachments=[("ci.pdf", "application/pdf", b"%PDF-1")],
        ),
        n=2,
    )
    assert ReviewReason.UNSPLITTABLE not in linked.review_reasons
    unknown = receive(
        r,
        raw(text=fwd_text.replace("commercial", "other"), subject="Fwd: Invoice", message_id="<fwd-2@kelmora.example.net>"),
        n=3,
    )
    assert unknown.workitem.review is not None and unknown.workitem.review.reason is ReviewReason.UNSPLITTABLE
    assert unknown.draft is None


def test_our_request_opens_a_wait_and_the_answer_follows_from_facts() -> None:
    clock = Clock()
    r = receiver(clock)
    request = raw(
        text="Please send the commercial invoice for S900000010.",
        subject="S900000010 invoice",
        sender="jd@kinward-model.example.org",
        message_id="<req-1@kinward-model.example.org>",
        auth=None,
    )
    wid, (opened,) = r.sent(request, BOX, "AAMkAGI2-500", request_type="commercial_invoice")
    item = valid(r.items[wid])
    assert opened.applied and item.state is State.WAITING_ON_THEM and item.tier is Tier.W1  # an A client: one tier faster
    assert item.due_at == dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))
    assert r.sent(request, BOX, "AAMkAGI2-500", request_type="commercial_invoice") == (wid, ())
    ooo = receive(
        r,
        raw(
            text="I am out of the office.",
            subject="Automatic reply: S900000010 invoice",
            message_id="<ooo@kelmora.example.net>",
            in_reply_to="<req-1@kinward-model.example.org>",
            headers={"Auto-Submitted": "auto-replied"},
        ),
        n=2,
    )
    assert (
        ooo.followed_up is not None
        and not any(o.applied for o in ooo.followed_up[1])
        and r.items[wid].state is State.WAITING_ON_THEM
    )
    later = receive(
        r,
        raw(
            text="Not yet, tomorrow.",
            subject="Re: S900000010 invoice",
            message_id="<ny@kelmora.example.net>",
            in_reply_to="<req-1@kinward-model.example.org>",
        ),
        n=3,
    )
    assert later.followed_up is not None and r.items[wid].not_yet_resets == 1
    answer = receive(
        r,
        raw(
            text="Here it is.",
            subject="Re: S900000010 invoice",
            message_id="<ans@kelmora.example.net>",
            in_reply_to="<req-1@kinward-model.example.org>",
            attachments=[("commercial_invoice_S900000010.pdf", "application/pdf", b"%PDF")],
        ),
        n=4,
    )
    assert answer.followed_up is not None and valid(r.items[wid]).state is State.ANSWER_TO_REVIEW
    assert (
        answer.workitem.owner is not None and answer.workitem.owner.owner_ref == item.owner.owner_ref
    )  # same thread, same owner


def test_a_reply_about_another_job_closes_nothing() -> None:
    r = receiver()
    request = raw(
        text="Please send the commercial invoice for S900000010.",
        subject="S900000010 invoice",
        sender="jd@kinward-model.example.org",
        message_id="<req-2@kinward-model.example.org>",
        auth=None,
    )
    wid, _ = r.sent(request, BOX, "AAMkAGI2-501", request_type="commercial_invoice")
    other = receive(
        r,
        raw(
            text="About S900000012 instead.",
            subject="Re: invoice",
            message_id="<oj@kelmora.example.net>",
            in_reply_to="<req-2@kinward-model.example.org>",
            attachments=[("commercial_invoice.pdf", "application/pdf", b"x")],
        ),
        n=2,
    )
    assert other.followed_up is not None and r.items[wid].state is State.WAITING_ON_THEM


def test_our_sent_reply_answers_a_client_wait() -> None:
    r = receiver()
    inbound = receive(r, raw(), n=1)
    reply = raw(
        text="It left on Wednesday.",
        subject="Re: Status S900000010",
        sender="jd@kinward-model.example.org",
        message_id="<rep-1@kinward-model.example.org>",
        in_reply_to="<m-0001@kelmora.example.net>",
        auth=None,
    )
    wid, (answered,) = r.sent(reply, BOX, "AAMkAGI2-600")
    assert wid == inbound.workitem.workitem_id and answered.applied and valid(r.items[wid]).state is State.ANSWERED
    assert r.sent(reply, BOX, "AAMkAGI2-600") == (None, ())  # answered already: no second effect
    no_message_id = raw(text="x", sender="jd@kinward-model.example.org", message_id=None, auth=None)
    assert r.sent(no_message_id, BOX, "AAMkAGI2-601") == (None, ())


def test_a_reply_to_a_message_only_in_the_archive_never_links() -> None:
    text = "And now?\n\nOn Mon, Nov 2, 2026 at 8:00 AM John Doe (MODEL) <jd@kinward-model.example.org> wrote:\n> old"
    out = receive(
        receiver(), raw(text=f"S900000010 {text}", subject="Re: S900000010", in_reply_to="<old@kinward-model.example.org>")
    )
    assert ReviewReason.ARCHIVED_THREAD_REFERENCE in out.review_reasons and out.workitem.job_resolution is JobResolution.NONE


def test_drafts_are_rate_limited_per_sender_domain_and_day_and_have_a_global_stop() -> None:
    r = receiver()
    outs = [
        receive(r, raw(message_id=f"<rl-{i}@kelmora.example.net>", text=f"Where is S900000010? ({i})"), n=i) for i in range(4)
    ]
    assert [o.draft is not None for o in outs] == [True, True, True, False] and outs[3].draft_refusal == "rate_limited"
    stopped = receiver(
        draft={"per_sender_per_day": 3, "global_stop": True, "portal_hint_url": "https://portal.kinward-model.example.org/track"}
    )
    assert receive(stopped, raw()).draft_refusal == "global_stop"


def test_unclear_mail_stays_assigned_and_the_rotation_owns_it() -> None:
    out = receive(receiver(), raw(text="Hello there", subject="Hello", sender="someone@stillrook.example.org"))
    assert out.workitem.state is State.ASSIGNED and out.workitem.class_ is MessageClass.UNCLEAR
    assert out.workitem.owner is not None and out.workitem.owner.owner_ref is not None
    assert out.draft_refusal == "no_strict_link"


def test_a_phone_answer_still_closes_a_client_wait_made_here() -> None:
    from emh.domain import facts
    from emh.domain.facts import Fact, FactKind

    out = receive(receiver(), raw())
    done, _ = facts.apply(out.workitem, Fact(FactKind.ANSWERED_BY_PHONE), NOW)
    assert valid(done).closure is not None and done.closure.method is ClosureMethod.PERSON_ANSWERED_BY_PHONE


def test_a_collision_with_a_waiting_item_marks_it_and_leaves_its_wait() -> None:
    r = receiver()
    first = receive(r, raw(), n=1)
    assert first.workitem.state is State.WAITING_ON_US
    second = receive(r, raw(text="Where is S900000010? A different body."), n=2)
    other = valid(r.items[first.workitem.workitem_id])
    assert other.identity.collision_id == second.workitem.identity.collision_id is not None
    assert other.state is State.WAITING_ON_US  # a wait has no edge to review; the review list shows the collision
