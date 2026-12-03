"""EM23 (Reviewer B's review of C6 v2): the fresh subject, the French prefix, the account and release phrases. MODEL data."""

from mails import raw
from receiving import BOX, NOW, receiver

from emh.domain.enums import HighRiskReason, JobResolution
from emh.inbound import risk
from emh.inbound.pipeline import Outcome


def run(data: bytes, n: int = 1) -> Outcome:
    out: Outcome = receiver().receive(data, BOX, f"AAMkAGI2-em23-{n}", NOW)
    return out


def _subject_linked(out: Outcome) -> bool:
    return out.workitem.job_resolution is JobResolution.RESOLVED and out.workitem.job == "S900000010"


def test_g_f93_a_reply_body_without_headers_keeps_its_subject_at_e3() -> None:
    reply = "Please send the POD.\n\nOn Mon, Nov 23, 2026 at 8:00 AM John Doe (MODEL) wrote:\n> last week's note"
    out = run(raw(text=reply, subject="S900000010 status"))
    assert not _subject_linked(out) and out.draft is None
    assert _subject_linked(run(raw(text="Please send the POD.", subject="S900000010 status"), 2))  # a plain body links


def test_g_f94_ref_is_no_reply_prefix_but_re_is() -> None:
    assert _subject_linked(run(raw(text="Please confirm the ETA.", subject="Ref: S900000010 status")))
    assert not _subject_linked(run(raw(text="Please confirm the ETA.", subject="Re: S900000010 status"), 2))


def test_g_f103_a_references_header_without_an_id_keeps_the_subject_at_e3() -> None:
    out = run(raw(text="Please confirm the ETA.", subject="S900000010 status", headers={"References": "ghost@example.com"}))
    assert not _subject_linked(out)


def test_g_f95_an_account_alone_is_no_trigger_and_a_changed_one_is() -> None:
    def reasons(text: str) -> set[HighRiskReason]:
        return risk.content_reasons([text], None)

    for quiet in (
        "Remittance account: 000 MODEL",
        "Please leave the vendor master as it is.",
        "Adjuntamos los datos de pago de la factura.",
        "The container can be handed over at the terminal on Monday.",
    ):
        assert reasons(quiet) == set(), quiet
    for loud in (
        "Our usual remittance account is being retired at month end.",
        "The bank destination on the previous statement has changed.",
        "Our remittance account on that invoice is out of date.",
        "Los datos de pago han cambiado; usen la nueva cuenta.",
    ):
        assert HighRiskReason.BANK_CHANGE in reasons(loud), loud
    assert reasons("Remittance account: 000 MODEL. The ETA is new.") == set()  # not in one sentence
    out = run(raw(text="The container can be handed over at the terminal on Monday. Where is S900000010?"))
    assert not out.workitem.risk.high_risk and _subject_linked(out)


def test_g_f104_a_handover_request_and_a_german_release_line_are_triggers() -> None:
    for text in ("Please hand over the cargo today.", "Wir bitten um Freigabe der Sendung MODEL."):
        assert HighRiskReason.URGENT_RELEASE in risk.content_reasons([text], None), text
    assert risk.content_reasons(["The ETA moved to Friday."], None) == set()
