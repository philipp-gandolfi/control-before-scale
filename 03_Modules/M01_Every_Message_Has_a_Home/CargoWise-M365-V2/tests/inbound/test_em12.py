"""Review EM12 (Reviewer B, C2 v1): every finding as a test that failed on C2 v1 and passes on C2 v2.

G-F01 an HTML quote marker inside one paragraph · G-F02 a plain part and an HTML part that say different things ·
G-F03 near-signatures and prepared closings · G-F04 a high-risk phrase under the closing · G-F05 hidden HTML ·
and the two uncertain parsers of section 4: `CAT:` with a space, and a `dmarc=` inside a comment.
G-F06 is a test of its own: the release gates in tests/release are tightened.
"""

from typing import Any

from mails import OWN_AUTH, raw
from receiving import BOX, NOW, receiver

from emh.domain.enums import JobResolution, Location, RefKind, ReviewReason, State, Trust
from emh.inbound import edge, mime, separate, trust
from emh.inbound.pipeline import Outcome

QUOTED = "On Mon, Nov 30, 2026 at 8:00 AM John Doe (MODEL) wrote:"


def run(data: bytes, n: int = 1) -> Outcome:
    out: Outcome = receiver().receive(data, BOX, f"AAMkAGI2-em12-{n}", NOW)
    return out


def _not_linked(out: Outcome) -> None:
    assert out.workitem.job_resolution is not JobResolution.RESOLVED and out.workitem.job is None
    assert out.draft is None


def _new_jobs(out: Outcome) -> set[str]:
    return {r.value_norm for r in out.workitem.references if r.location is Location.NEW and r.kind is RefKind.JOB}


# ------------------------------------------------------------------ G-F01: an HTML quote inside one paragraph


def test_g_f01_a_line_break_inside_html_text_stays_a_line() -> None:
    assert mime.html_to_text(f"<p>Any update on the file?\n{QUOTED}\nWhere is S900000010?</p>").splitlines() == [
        "Any update on the file?",
        QUOTED,
        "Where is S900000010?",
    ]


def test_g_f01_html_only_quote_inside_a_paragraph_is_quoted_and_never_links() -> None:
    out = run(raw(text=None, html=f"<p>Any update on the file?\n{QUOTED}\nWhere is S900000010?</p>", subject="Update"))
    _not_linked(out)
    assert out.workitem.state is State.REVIEW and "S900000010" not in _new_jobs(out)


def test_g_f01_a_marker_in_the_middle_of_an_html_line_makes_the_message_unsplittable() -> None:
    for html in (
        f"<p>Any update on the file? {QUOTED} Where is S900000010?</p>",
        "<p>Status? ---------- Forwarded message --------- Where is S900000010?</p>",
        "<p>Status? From: Nella Sent: Monday To: Desk Subject: S900000010</p>",
    ):
        out = run(raw(text=None, html=html, subject="Update"))
        _not_linked(out)
        assert ReviewReason.UNSPLITTABLE in out.review_reasons and out.workitem.state is State.REVIEW, html


def test_g_f01_the_same_text_as_plain_with_the_marker_on_its_own_line_stays_the_control() -> None:
    out = run(raw(text=f"Any update on the file?\n{QUOTED}\nWhere is S900000010?", subject="Update"))
    _not_linked(out)
    assert ReviewReason.UNSPLITTABLE not in out.review_reasons  # quoted and not linked, not unsplittable


# ------------------------------------------------------------------ G-F02: plain and HTML disagree


def test_g_f02_a_plain_part_and_an_html_part_that_name_different_facts_go_to_a_person() -> None:
    out = run(raw(text="Where is S900000010?", html="<p>Thanks, no action needed.</p>", subject="Update"))
    _not_linked(out)
    assert ReviewReason.UNSPLITTABLE in out.review_reasons and out.workitem.state is State.REVIEW
    other = run(raw(text="Where is S900000010?", html="<p>Where is S900000011?</p>", subject="Update"), n=2)
    _not_linked(other)


def test_g_f02_a_risk_phrase_only_in_the_html_part_is_scanned() -> None:
    out = run(raw(text="Where is S900000010?", html="<p>Where is S900000010? Please note our new bank account.</p>"))
    assert out.workitem.risk.high_risk and out.draft is None and out.workitem.state is State.REVIEW


def test_g_f02_identical_alternatives_still_follow_the_strict_rule() -> None:
    out = run(raw(text="Where is S900000010?", html="<p>Where is <b>S900000010</b>?</p>", subject="Update"))
    assert out.workitem.job == "S900000010" and out.workitem.job_resolution is JobResolution.RESOLVED
    assert out.draft is not None and not out.review_reasons


# ------------------------------------------------------------------ G-F03: near-signatures


def test_g_f03_a_closing_with_other_punctuation_starts_the_signature() -> None:
    markers = receiver().markers
    for closing in ("Best regards.", "Thanks!", "Thank you!!", "Kind regards ...", "Saludos.", "Cordialement !"):
        parts = separate.split(f"Please confirm.\n\n{closing}\nS900000010", markers)
        assert parts.new == "Please confirm." and parts.signature.startswith(closing), closing
        out = run(raw(text=f"Please confirm.\n\n{closing}\nS900000010", subject="Update"))
        assert out.workitem.job_resolution is not JobResolution.RESOLVED and "S900000010" not in _new_jobs(out), closing


def test_g_f03_a_prepared_language_closing_or_disclaimer_makes_the_message_unsplittable() -> None:
    markers = receiver().markers
    for text in (
        "Bitte den Status.\n\nMit freundlichen Gr\u00fc\u00dfen\nS900000010",
        "Bitte den Status.\n\nMit freundlichen Gruessen!\nS900000010",
        "Por favor o status.\n\nAtenciosamente,\nS900000010",
        "Where is S900000010?\nDiese E-Mail ist vertraulich und nur fuer den Empfaenger bestimmt.",
    ):
        assert separate.split(text, markers).unsplittable, text
        out = run(raw(text=text, subject="Update"))
        _not_linked(out)
        assert ReviewReason.UNSPLITTABLE in out.review_reasons, text


def test_g_f03_a_closing_inside_a_sentence_is_not_a_signature() -> None:
    parts = separate.split("Thanks for the update on S900000010, please confirm the ETA.", receiver().markers)
    assert parts.signature == "" and "S900000010" in parts.new


# ------------------------------------------------------------------ G-F04: the scan reads the signature too


def test_g_f04_a_risk_phrase_under_the_closing_is_high_risk() -> None:
    out = run(raw(text="Where is S900000010?\n\nBest regards,\nPlease note our new bank account."))
    assert out.workitem.risk.high_risk and out.workitem.state is State.REVIEW and out.draft is None
    assert out.workitem.job_resolution is not JobResolution.RESOLVED


def test_g_f04_a_risk_phrase_in_the_disclaimer_is_high_risk() -> None:
    text = "Where is S900000010?\nThis email is confidential. Please note our new bank account."
    out = run(raw(text=text))
    assert out.workitem.risk.high_risk and out.draft is None


def test_g_f04_the_same_phrase_only_in_the_quoted_history_is_not_high_risk() -> None:
    # EM13 G-F11: only what the thread already holds is history; the earlier message was scanned when it came in.
    r = receiver()
    first = r.receive(raw(text="Please note our new bank account."), BOX, "AAMkAGI2-em12-h1", NOW)
    assert first.workitem.risk.high_risk
    text = f"Thanks, all clear.\n\n{QUOTED}\n> Please note our new bank account."
    reply = raw(
        text=text, subject="Re: Status", message_id="<m-0002@kelmora.example.net>", in_reply_to="<m-0001@kelmora.example.net>"
    )
    out = r.receive(reply, BOX, "AAMkAGI2-em12-h2", NOW)
    assert not out.workitem.risk.high_risk


# ------------------------------------------------------------------ G-F05: hidden HTML


def test_g_f05_hidden_html_is_not_read_as_what_a_person_sees() -> None:
    hiders = (
        'style="display:none"',
        'style="DISPLAY : none !important"',
        'style="visibility:hidden"',
        "hidden",
        'aria-hidden="true"',
        'style="mso-hide:all"',
        'style="font-size:0"',
        'style="font-size:0px;line-height:0"',
        'style="opacity:0"',
        'style="max-height:0;overflow:hidden"',
    )
    for attrs in hiders:
        html = f"<p>Where is the shipment?</p><div {attrs}>S900000010</div>"
        assert "S900000010" not in mime.html_to_text(html), attrs
        out = run(raw(text=None, html=html, subject="Update"))
        _not_linked(out)
        assert "S900000010" not in _new_jobs(out), attrs


def test_g_f05_the_same_number_visible_still_links() -> None:
    out = run(raw(text=None, html="<p>Where is the shipment?</p><div>S900000010</div>", subject="Update"))
    assert out.workitem.job == "S900000010" and out.draft is not None


def test_g_f05_text_after_a_hidden_element_is_visible_again() -> None:
    text = mime.html_to_text('<div><span style="display:none">S900000011 <b>x</b></span>Where is S900000010?</div><br>Thanks')
    assert text.splitlines() == ["Where is S900000010?", "Thanks"]
    implied = mime.html_to_text('<p style="display:none">hidden<p>Where is S900000010?')  # the second p closes the first
    assert implied == "Where is S900000010?"


def test_g_f05_hidden_text_is_still_scanned_for_high_risk() -> None:
    html = '<p>Where is S900000010?</p><div style="display:none">Please note our new bank account.</div>'
    out = run(raw(text=None, html=html))
    assert out.workitem.risk.high_risk and out.draft is None


def test_g_f05_a_stylesheet_that_can_hide_content_never_links_automatically() -> None:
    html = "<style>.x { display: none }</style><p>Where is the shipment?</p><div class='x'>S900000010</div>"
    out = run(raw(text=None, html=html, subject="Update"))
    _not_linked(out)
    assert ReviewReason.UNSPLITTABLE in out.review_reasons
    plain_style = "<style>p { color: #333 }</style><p>Where is S900000010?</p>"
    assert run(raw(text=None, html=plain_style, subject="Update"), n=2).workitem.job == "S900000010"


# ------------------------------------------------------------------ section 4: two parsers that failed open


def test_cat_with_a_space_or_in_lower_case_is_still_read() -> None:
    assert edge.verdict(["CIP:192.0.2.1;SFV:SPM;CAT: SPM;"]) is edge.EdgeVerdict.SPAM
    assert edge.verdict(["CIP:192.0.2.1;cat:phsh;"]) is edge.EdgeVerdict.PHISH
    assert edge.verdict(["CIP:192.0.2.1; CAT : HPHSH ;SFV:SKS"]) is edge.EdgeVerdict.PHISH
    assert edge.verdict(["CIP:192.0.2.1;CAT:NONE;"]) is edge.EdgeVerdict.CLEAN


def test_dmarc_inside_a_comment_does_not_count_and_the_worst_result_wins() -> None:
    def ev(value: str) -> Trust:
        return trust.evaluate([f"{OWN_AUTH}; {value}"], OWN_AUTH, edge.EdgeVerdict.CLEAN)

    assert ev("dmarc=fail (dmarc=pass) header.from=kelmora.example.net") is Trust.FAILED
    assert ev("dmarc=pass (p=reject dis=none (nested)) header.from=kelmora.example.net") is Trust.PASSED
    assert ev("spf=pass (dmarc=pass) smtp.mailfrom=kelmora.example.net") is Trust.NONE
    assert ev("dmarc=pass header.from=a.example.net; dmarc=fail header.from=b.example.net") is Trust.FAILED
    assert ev("dmarc=pass header.from=a.example.net; dmarc=none header.from=b.example.net") is Trust.NONE


def _parsed(**kwargs: Any) -> mime.Parsed:
    return mime.parse(raw(**kwargs), mime.Caps(10_000_000, 50))


def test_parse_keeps_the_html_alternative_and_its_hidden_text_apart() -> None:
    p = _parsed(text="Where is S900000010?", html="<p>Where is S900000010?</p><p hidden>MODEL hidden</p>")
    assert p.text.strip() == "Where is S900000010?" and p.alternative_text == "Where is S900000010?"
    assert p.hidden_text == "MODEL hidden" and not p.html_body and not p.style_hiding
    only = _parsed(text=None, html="<style>i{visibility:hidden}</style><p>Hi</p>")
    assert only.html_body and only.alternative_text is None and only.style_hiding and only.text == "Hi"
    assert not _parsed(text="plain only").html_body


def test_visible_styles_and_other_attributes_stay_visible_and_list_items_close_each_other() -> None:
    html = '<div class="note" style="color: red; font-size: 12px">S900000010</div><ul><li>one<li>two</ul>'
    assert mime.html_to_text(html).splitlines() == ["S900000010", "one", "two"]


def test_an_html_alternative_in_an_unknown_charset_is_a_hard_format() -> None:
    data = (
        b"From: Nella Vesper (MODEL) <nella@kelmora.example.net>\r\nMessage-ID: <alt@kelmora.example.net>\r\n"
        b'MIME-Version: 1.0\r\nContent-Type: multipart/alternative; boundary="b"\r\n\r\n'
        b"--b\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nWhere is S900000010?\r\n"
        b"--b\r\nContent-Type: text/html; charset=x-model\r\n\r\n<p>Where is S900000011?</p>\r\n--b--\r\n"
    )
    p = mime.parse(data, mime.Caps(10_000_000, 50))
    assert p.alternative_text is None and mime.HardFormat.BROKEN_CHARSET in p.hard_formats
    out = run(data)
    _not_linked(out)
    assert out.workitem.review is not None and out.workitem.review.reason is ReviewReason.HARD_FORMAT
