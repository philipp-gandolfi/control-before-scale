"""IN1 and parsing: the security verdict at the door, MIME, HTML, hard formats and caps (Design 2A.5, 2A.6)."""

import email.message
from email.message import EmailMessage

import pytest
from mails import mail, raw

from emh.inbound import edge, mime
from emh.inbound.edge import EdgeVerdict
from emh.inbound.mime import Caps, HardFormat

CAPS = Caps(mime_bytes=157_286_400, parts=100)


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("SFV:SPM;CAT:SPM;SCL:5", EdgeVerdict.SPAM),
        ("SFV:SPM;CAT:HSPM;SCL:9", EdgeVerdict.SPAM),
        ("CAT:PHSH;SFV:SPM", EdgeVerdict.PHISH),
        ("cat:hphsh;", EdgeVerdict.PHISH),
        ("CAT:SPOOF", EdgeVerdict.PHISH),
        ("CAT:BULK;SCL:6", EdgeVerdict.BULK),
        ("CAT:NONE;SCL:1", EdgeVerdict.CLEAN),
        ("SCL:1", EdgeVerdict.CLEAN),
        ("CAT:SPAMMY", EdgeVerdict.CLEAN),
    ],
)
def test_the_verdict_comes_from_the_category(header: str, expected: EdgeVerdict) -> None:
    assert edge.verdict([header]) is expected


def test_only_the_topmost_antispam_header_counts() -> None:
    assert edge.verdict([]) is EdgeVerdict.CLEAN
    assert edge.verdict(["CAT:NONE", "CAT:PHSH"]) is EdgeVerdict.CLEAN  # a copy below the tenant's is not trusted
    assert edge.verdict(["CAT:PHSH", "CAT:NONE"]) is EdgeVerdict.PHISH
    assert edge.is_spam_or_phish(EdgeVerdict.SPAM) and edge.is_spam_or_phish(EdgeVerdict.PHISH)
    assert not edge.is_spam_or_phish(EdgeVerdict.BULK) and not edge.is_spam_or_phish(EdgeVerdict.CLEAN)


def test_a_plain_message_parses_into_metadata_and_text() -> None:
    p = mime.parse(
        raw(
            reply_to="billing@kelmora.example.net",
            in_reply_to="<r@x.example.org>",
            references="<a@x.example.org> <r@x.example.org>",
        ),
        CAPS,
    )
    assert p.message_id == "<m-0001@kelmora.example.net>" and p.sender == "nella@kelmora.example.net"
    assert p.reply_to == "billing@kelmora.example.net" and p.recipients == ("ocean-import-hou01@kinward-model.example.org",)
    assert p.in_reply_to == "<r@x.example.org>" and p.references == ("<a@x.example.org>", "<r@x.example.org>")
    assert "S900000010" in p.text and p.subject == "Status S900000010" and p.content_type == "text/plain"
    assert p.auth_results and p.antispam and not p.hard_formats and not p.cap_exceeded and not p.parser_defect
    assert p.body_bytes and p.report_type is None and not p.dsn_failed and p.attachments == ()


def test_html_becomes_text_without_fetching_and_blockquotes_become_quote_lines() -> None:
    html = (
        "<html><head><title>T</title><style>p{color:red}</style><script>alert(1)</script></head><body>"
        '<p>Where is <b>S900000010</b>?</p><img src="https://tracker.example.com/pixel.gif">'
        "<blockquote><p>On Monday John wrote:</p><blockquote>older</blockquote></blockquote><p>Thanks</p></body></html>"
    )
    text = mime.html_to_text(html)
    assert text.splitlines() == ["Where is S900000010?", "> On Monday John wrote:", "> > older", "Thanks"]
    assert "alert" not in text and "color" not in text and "pixel" not in text
    m = EmailMessage()
    m["From"] = "x@kelmora.example.net"
    m["Message-ID"] = "<h@kelmora.example.net>"
    m.set_content(html, subtype="html")
    assert mime.parse(m.as_bytes(), CAPS).text.startswith("Where is S900000010")


def test_unbalanced_html_does_not_go_negative() -> None:
    assert mime.html_to_text("</blockquote></script>text") == "text"


@pytest.mark.parametrize(
    ("name", "ctype", "expected"),
    [
        ("winmail.dat", "application/ms-tnef", HardFormat.TNEF),
        ("invite.ics", "text/calendar", HardFormat.CALENDAR),
        ("smime.p7m", "application/pkcs7-mime", HardFormat.SMIME),
        ("secret.pgp", "application/pgp-encrypted", HardFormat.ENCRYPTED),
        ("scan.dat", "application/x-pkcs7-signature", HardFormat.SMIME),
    ],
)
def test_hard_formats_are_named(name: str, ctype: str, expected: HardFormat) -> None:
    p = mime.parse(raw(attachments=[(name, ctype, b"MODEL")]), CAPS)
    assert expected in p.hard_formats
    assert p.attachments[0].name == name and p.attachments[0].sha256 is None  # no bytes read without a need


def test_signed_smime_and_image_only_scans() -> None:
    signed = EmailMessage()
    signed["From"] = "x@kelmora.example.net"
    signed.set_content("x")
    signed.make_mixed()
    signed.set_type("multipart/signed")
    signed.set_param("protocol", "application/pkcs7-signature")
    assert HardFormat.SMIME in mime.parse(signed.as_bytes(), CAPS).hard_formats
    scan = EmailMessage()
    scan["From"] = "x@kelmora.example.net"
    scan.set_content("")
    scan.add_attachment(b"\x89PNG", maintype="image", subtype="png", filename="scan.png")
    assert HardFormat.IMAGE_ONLY in mime.parse(scan.as_bytes(), CAPS).hard_formats
    with_text = mail(attachments=[("photo.png", "image/png", b"\x89PNG")])
    assert HardFormat.IMAGE_ONLY not in mime.parse(with_text.as_bytes(), CAPS).hard_formats


def test_broken_character_sets_are_named() -> None:
    unknown = b"From: x@kelmora.example.net\r\nContent-Type: text/plain; charset=x-model-unknown\r\n\r\nabc\r\n"
    bad_bytes = (
        b"From: x@kelmora.example.net\r\nContent-Type: text/plain; charset=utf-8\r\n"
        b"Content-Transfer-Encoding: 8bit\r\n\r\nab\xff\xfe\r\n"
    )
    for data in (unknown, bad_bytes):
        assert HardFormat.BROKEN_CHARSET in mime.parse(data, CAPS).hard_formats


def test_caps_count_bytes_and_parts() -> None:
    data = raw(attachments=[(f"a{i}.txt", "text/plain", b"x") for i in range(5)])
    assert not mime.parse(data, CAPS).cap_exceeded
    assert mime.parse(data, Caps(mime_bytes=len(data) - 1, parts=100)).cap_exceeded
    assert mime.parse(data, Caps(mime_bytes=len(data), parts=4)).cap_exceeded


def test_attachment_hashes_only_when_asked_and_never_past_a_cap() -> None:
    data = raw(attachments=[("invoice.pdf", "application/pdf", b"%PDF-MODEL")])
    a = mime.parse(data, CAPS, hash_attachments=True).attachments[0]
    assert a.sha256 is not None and len(a.sha256) == 64 and a.size == 10 and a.declared_type == "application/pdf"
    over = mime.parse(data, Caps(mime_bytes=10, parts=100), hash_attachments=True)
    assert over.cap_exceeded and over.attachments == () and over.text == ""  # past the byte cap only headers are read
    assert over.message_id == "<m-0001@kelmora.example.net>" and over.subject == "Status S900000010"
    many = mime.parse(
        raw(attachments=[(f"a{i}.txt", "text/plain", b"x") for i in range(5)]), Caps(10**6, 3), hash_attachments=True
    )
    assert many.cap_exceeded and all(a.sha256 is None for a in many.attachments)  # over the part cap: no bytes hashed


def test_delivery_and_read_reports() -> None:
    dsn = (
        b"From: postmaster@relay.example.com\r\nMessage-ID: <d@relay.example.com>\r\n"
        b'Content-Type: multipart/report; report-type=delivery-status; boundary="B"\r\n\r\n'
        b"--B\r\nContent-Type: text/plain\r\n\r\nDelivery failed.\r\n"
        b"--B\r\nContent-Type: message/delivery-status\r\n\r\nReporting-MTA: dns; relay.example.com\r\n\r\n"
        b"Final-Recipient: rfc822; x@kelmora.example.net\r\nAction: failed\r\nStatus: 5.1.1\r\n\r\n--B--\r\n"
    )
    p = mime.parse(dsn, CAPS)
    assert p.report_type == "delivery-status" and p.dsn_failed and p.content_type == "multipart/report"
    delayed = dsn.replace(b"Action: failed", b"Action: delayed")
    assert not mime.parse(delayed, CAPS).dsn_failed
    mdn = dsn.replace(b"delivery-status", b"disposition-notification")
    assert mime.parse(mdn, CAPS).report_type == "disposition-notification" and not mime.parse(mdn, CAPS).dsn_failed


def test_a_defective_message_is_a_review_signal_not_an_exception() -> None:
    broken = b"From: x@kelmora.example.net\r\nContent-Type: multipart/mixed\r\n\r\nno boundary at all\r\n"
    p = mime.parse(broken, CAPS)
    assert p.parser_defect and p.message_id is None and p.subject == "" and p.date == ""
    assert mime.parse(b"", CAPS).text == ""


def test_headers_are_the_closed_names_only() -> None:
    p = mime.parse(raw(headers={"Auto-Submitted": "auto-replied", "Precedence": "bulk", "X-Model-Other": "1"}), CAPS)
    assert p.headers == {"auto-submitted": "auto-replied", "precedence": "bulk"}
    assert isinstance(email.message_from_bytes(raw()), email.message.Message)
