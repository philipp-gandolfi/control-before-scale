"""Re-check EM13 (Reviewer B, C2 v2): every confirmed finding as a test that failed on C2 v2 and passes on C2 v3, with the
control Reviewer B named beside it.

G-F07 a reply header wrapped over a line break · G-F08 prose that looks like a mid-line header, and a clean plain reply
beside an HTML part that glues the quote on · G-F09 a closing with the name on the same line · G-F10 German sign-offs ·
G-F11 a high-risk phrase behind a quote marker of the sender's own · G-F12 zero height and CSS escapes · G-F13 text in
`alt` and `title`. G-F15 is in tests/unit/test_c04.py, G-F16 in tests/static, G-F17 in tests/release.
"""

from mails import raw
from receiving import BOX, NOW, receiver

from emh.domain.enums import JobResolution, Location, RefKind, ReviewReason
from emh.inbound import mime, separate
from emh.inbound.pipeline import Outcome

QUOTED = "On Mon, Nov 30, 2026 at 8:00 AM John Doe (MODEL) wrote:"
WRAPPED = ("On Mon, Nov 30, 2026 at 8:00 AM John Doe (MODEL)", "wrote:")
BANK = "Please note our new bank account."

S = "Status"  # a subject that names no job


def run(data: bytes, n: int = 1) -> Outcome:
    out: Outcome = receiver().receive(data, BOX, f"AAMkAGI2-em13-{n}", NOW)
    return out


def _linked(out: Outcome) -> bool:
    return out.workitem.job_resolution is JobResolution.RESOLVED and out.workitem.job == "S900000010"


def _not_linked(out: Outcome) -> None:
    assert out.workitem.job_resolution is not JobResolution.RESOLVED and out.workitem.job is None and out.draft is None


def _new_jobs(out: Outcome) -> set[str]:
    return {r.value_norm for r in out.workitem.references if r.location is Location.NEW and r.kind is RefKind.JOB}


# ------------------------------------------------------------------ G-F07: a reply header over a line break


def test_g_f07_a_reply_header_wrapped_over_a_break_is_a_reply_header() -> None:
    for n, data in enumerate(
        (
            # a subject without the job: one that starts a thread would name it at E2 (C6 v2, decision 238)
            raw(
                subject=S,
                text=None,
                html=f"<p>Any update on the file?<br>{WRAPPED[0]}<br>{WRAPPED[1]}<br>Where is S900000010?</p>",
            ),
            raw(subject=S, text=f"Any update on the file?\n{WRAPPED[0]}\n{WRAPPED[1]}\nWhere is S900000010?"),  # as clients wrap
            raw(
                subject=S,
                text="Any update on the file?\nOn Mon, Nov 30, 2026\nat 8:00 AM John Doe (MODEL)\nwrote:\nWhere is S900000010?",
            ),
        )
    ):
        out = run(data, n)
        _not_linked(out)
        assert "S900000010" not in _new_jobs(out) and ReviewReason.UNSPLITTABLE not in out.review_reasons


def test_g_f07_the_control_an_intact_header_with_a_break_after_it_stays_quoted() -> None:
    out = run(raw(subject=S, text=None, html=f"<p>Any update on the file?<br>{QUOTED}<br>Where is S900000010?</p>"))
    _not_linked(out)
    assert ReviewReason.UNSPLITTABLE not in out.review_reasons and "S900000010" not in _new_jobs(out)


def test_g_f07_a_mid_line_header_wrapped_over_a_break_is_unsplittable() -> None:
    html = f"<p>Any update? {WRAPPED[0]}<br>{WRAPPED[1]} Where is S900000010?</p>"
    out = run(raw(text=None, html=html))
    _not_linked(out)
    assert ReviewReason.UNSPLITTABLE in out.review_reasons


def test_g_f07_a_header_on_its_own_line_is_not_glued_to_the_line_before() -> None:
    parts = separate.split(f"On time please, S900000010.\n{QUOTED}\nolder note", receiver().markers)
    assert parts.new == "On time please, S900000010." and parts.quoted.startswith(QUOTED) and not parts.unsplittable


def test_g_f07_a_wrapped_prepared_header_is_unsplittable() -> None:
    parts = separate.split("Status?\nAm 30.11.2026 um 08:00 schrieb\nJohn Doe (MODEL):\nalt", receiver().markers)
    assert parts.unsplittable and parts.marker_language == "de" and parts.new == "Status?"


# ------------------------------------------------------------------ G-F08: prose is not a header


def test_g_f08_prose_with_wrote_is_not_a_header() -> None:
    for n, html in enumerate(
        (
            "<p>Update on S900000010, the shipper wrote: the BL is in hand.</p>",
            "<p>Status of S900000010: on Monday the agent wrote: cargo is ready.</p>",
        )
    ):
        out = run(raw(text=None, html=html, subject="Update"), n)
        assert _linked(out) and ReviewReason.UNSPLITTABLE not in out.review_reasons, html


def test_g_f08_a_dated_mid_line_header_stays_unsplittable() -> None:
    for n, html in enumerate(
        (
            f"<p>Any update on the file? {QUOTED} Where is S900000010?</p>",
            "<p>Status? On 30.11.2026 09:15, John Doe (MODEL) wrote: Where is S900000010?</p>",
            "<p>Status? On Nov 30, 2026, John Doe (MODEL) wrote: Where is S900000010?</p>",
        )
    ):
        out = run(raw(text=None, html=html, subject="Update"), n)
        _not_linked(out)
        assert ReviewReason.UNSPLITTABLE in out.review_reasons, html


def test_g_f08_a_clean_plain_reply_links_beside_an_html_part_that_glues_the_quote_on() -> None:
    out = run(raw(text=f"Where is S900000010?\n\n{QUOTED}\nolder note", html=f"<p>Where is S900000010? {QUOTED} older note</p>"))
    assert _linked(out) and out.draft is not None and not out.review_reasons


def test_g_f08_the_html_part_before_its_marker_must_still_agree_with_the_plain_part() -> None:
    for n, html in enumerate(
        (
            f"<p>Thanks, no action needed. {QUOTED} Where is S900000010?</p>",  # EM12 G-F02 in the glued form
            f"<p>Where is S900000011? {QUOTED} Where is S900000010?</p>",
        )
    ):
        out = run(raw(text="Where is S900000010?", html=html, subject="Update"), n)
        _not_linked(out)
        assert ReviewReason.UNSPLITTABLE in out.review_reasons, html


def test_g_f08_an_alternative_unsplittable_for_another_reason_is_a_mismatch() -> None:
    out = run(raw(text="Where is S900000010?", html="<p>Where is S900000010?</p><p>Mit freundlichen Grü\u00dfen</p>"))
    _not_linked(out)
    assert ReviewReason.UNSPLITTABLE in out.review_reasons


# ------------------------------------------------------------------ G-F09: the name on the closing line


def test_g_f09_a_closing_with_the_name_on_the_same_line_starts_the_signature() -> None:
    markers = receiver().markers
    for closing in (
        "Best regards, Nella Vesper (MODEL)",
        "Thanks, John Doe",
        "Kind regards Nella",
        "Saludos, María de la Cruz",
        "Cordialement, Jean-Luc Model.",
        "Thank you, Jan van der Berg",
    ):
        parts = separate.split(f"Please confirm.\n\n{closing}\nS900000010", markers)
        assert parts.new == "Please confirm." and "S900000010" in parts.signature, closing
    out = run(raw(text="Please confirm.\n\nBest regards, Nella Vesper (MODEL)\nS900000010", subject="Status"))
    _not_linked(out)
    assert "S900000010" not in _new_jobs(out)


def test_g_f09_a_sentence_after_thanks_stays_in_the_new_part() -> None:
    markers = receiver().markers
    for line in (
        "Thanks for the update on S900000010, please book it",
        "Thanks, I will send the BL for S900000010 tomorrow.",
        "Thanks, please book S900000010",
        "Regards, S900000010",
        "Thanks, " + " ".join(["Abcdefghij"] * 8),  # longer than a name
        "Thanks, A B C D E F G",  # more tokens than a name
    ):
        parts = separate.split(line, markers)
        assert parts.new == line and parts.signature == "", line


# ------------------------------------------------------------------ G-F10: German sign-offs


def test_g_f10_ordinary_german_sign_offs_make_the_message_unsplittable() -> None:
    for n, closing in enumerate(
        (
            "Viele Grü\u00dfe",
            "Mit freundlichem Gru\u00df",
            "Viele Grü\u00dfe, Max Model",
            "Liebe Grüsse",
            "Freundliche Grüsse",
            "Gruss",
            "MfG",
        )
    ):
        out = run(raw(text=f"Bitte den Status.\n\n{closing}\nS900000010", subject="Status"), n)
        _not_linked(out)
        assert ReviewReason.UNSPLITTABLE in out.review_reasons, closing


def test_g_f10_the_control_mit_freundlichen_gruessen_stays_unsplittable() -> None:
    out = run(raw(text="Bitte den Status.\n\nMit freundlichen Grü\u00dfen\nS900000010", subject="Status"))
    _not_linked(out)
    assert ReviewReason.UNSPLITTABLE in out.review_reasons


# ------------------------------------------------------------------ G-F11: a quote marker of the sender's own


def test_g_f11_a_risk_phrase_behind_a_quote_marker_the_thread_does_not_hold_is_scanned() -> None:
    for n, data in enumerate(
        (
            raw(text=f"Where is S900000010?\n> {BANK}"),
            raw(text=f"Where is S900000010?\n{QUOTED}\n{BANK}"),
            raw(text=None, html=f"<p>Where is S900000010?</p><blockquote>{BANK}</blockquote>"),
            raw(text="Where is S900000010?", html=f"<p>Where is S900000010?</p><blockquote>{BANK}</blockquote>"),
            raw(text="Where is S900000010?\n> Please note our new\n> bank account."),  # over a line break
            raw(text=f"FYI\n---------- Forwarded message ---------\nFrom: Nella\nDate: Mon\nSubject: Bank\nTo: Desk\n\n{BANK}"),
        )
    ):
        out = run(data, n)
        assert out.workitem.risk.high_risk and out.draft is None and out.workitem.job is None, n


def test_g_f11_the_unseen_lines_drop_the_quote_prefix_and_what_the_thread_holds() -> None:
    quoted = f"{QUOTED}\n> > {BANK}\n>\n> Older line we sent."
    assert separate.unseen(quoted, ()) == f"{QUOTED}\n{BANK}\nOlder line we sent."
    assert separate.unseen(quoted, (f"Hello.\n{BANK}", "older line we sent.")) == QUOTED


# ------------------------------------------------------------------ G-F12: zero height and CSS escapes


def test_g_f12_a_zero_height_with_hidden_overflow_hides() -> None:
    for n, style in enumerate(("height:0;overflow:hidden", "width:0px; overflow: hidden", "HEIGHT:0 !important;overflow:clip")):
        html = f'<p>Where is the shipment?</p><div style="{style}">S900000010</div>'
        assert "S900000010" not in mime.html_to_text(html), style
        _not_linked(run(raw(subject=S, text=None, html=html), n))


def test_g_f12_a_zero_height_that_still_shows_and_a_real_height_stay_visible() -> None:
    for style in ("height:12px", "height:0", "height:0;overflow:visible"):
        assert "S900000010" in mime.html_to_text(f'<div style="{style}">S900000010</div>'), style
    assert _linked(run(raw(text=None, html='<p>Where is <span style="height:12px">S900000010</span>?</p>')))


def test_g_f12_css_escapes_and_comments_are_read_as_a_browser_reads_them() -> None:
    for n, sheet in enumerate(
        (".x { d\\isplay: none }", ".x { \\64 isplay: none }", ".x { display:/**/none }", ".x{height:0;overflow:hidden}")
    ):
        html = f'<style>{sheet}</style><p>Where is the shipment?</p><div class="x">S900000010</div>'
        assert mime.html_parts(html).style_hiding, sheet
        _not_linked(run(raw(subject=S, text=None, html=html), n))
    assert "S900000010" not in mime.html_to_text('<p>x</p><span style="d\\isplay:none">S900000010</span>')
    assert not mime.html_parts("<style>p.MsoNormal { margin:0; font-size:11.0pt }</style><p>x</p>").style_hiding
    assert mime.css_text("\\0 \\110000 \\D800 a") == "���a"  # no code point outside Unicode


# ------------------------------------------------------------------ G-F13: alt and title


def test_g_f13_a_risk_phrase_in_alt_or_title_is_scanned() -> None:
    for n, html in enumerate(
        (
            f'<p>Where is S900000010?</p><img alt="{BANK}" src="cid:logo@example.com">',
            f'<p title="{BANK}">Where is S900000010?</p>',
            f'<p>Where is S900000010?</p><a aria-label="{BANK}" href="https://example.com/">here</a>',
        )
    ):
        out = run(raw(text=None, html=html), n)
        assert out.workitem.risk.high_risk and out.draft is None, html


def test_g_f13_a_job_only_in_alt_does_not_link() -> None:
    out = run(raw(subject=S, text=None, html='<p>Where is the shipment?</p><img alt="S900000010" src="cid:a@example.com">'))
    assert out.workitem.job is None and "S900000010" not in _new_jobs(out)


def test_g_f08_a_part_unsplittable_before_its_mid_line_marker_has_no_head_to_compare() -> None:
    markers = receiver().markers
    assert separate.split(f"Where is S900000010? {QUOTED} older", markers).inline_head == "Where is S900000010?"
    parts = separate.split(f"Where is S900000010? {QUOTED} older\nMit freundlichen Grü\u00dfen", markers)
    assert parts.unsplittable and parts.inline_head is None
