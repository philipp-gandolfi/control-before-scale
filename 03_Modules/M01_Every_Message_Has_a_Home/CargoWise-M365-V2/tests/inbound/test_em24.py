"""EM24 (Reviewer B, C6 v3): the account rule hears a change of account only where the change modifies the account
(G-F106, G-F107), and the release lines name a request, not a description of a handover (G-F108)."""

import pytest

from emh.domain.enums import HighRiskReason
from emh.inbound import risk


def reasons(text: str) -> set[HighRiskReason]:
    return risk.content_reasons([text], None)


@pytest.mark.parametrize(
    "text",
    [
        "Please pay the new charges from our bank account.",
        "Bank account, New York: 000 MODEL",
        "Status update: pay the invoice from the bank account on file.",
        "Please pay invoice MODEL to our bank account, the desk is closed Friday.",
        "Adjuntamos los datos de pago de la nueva factura.",
        "Die neue Sendung läuft über die bekannte Bankverbindung.",
        "Our bank account follows. It is new as of Monday.",  # two sentences: the limit decision 254 states
        "The account details follow. We have changed them this week.",
        "The ETA moved to Friday.",
    ],
)
def test_g_f106_ordinary_freight_lines_beside_an_account_are_no_bank_change(text: str) -> None:
    assert HighRiskReason.BANK_CHANGE not in reasons(text)


@pytest.mark.parametrize(
    "text",
    [
        "Die Bankverbindung ist neu.",
        "La cuenta bancaria es nueva.",
        "Le compte bancaire est nouveau.",
        "IBAN has changed.",
        "The bank account is new.",
        "The account details have been updated.",
        "Our usual remittance account is being retired at month end.",
        "Please use our new bank account from today.",
    ],
)
def test_g_f107_a_change_of_account_in_one_sentence_is_heard_in_either_order(text: str) -> None:
    assert HighRiskReason.BANK_CHANGE in reasons(text)


def test_g_f108_a_described_handover_is_no_release_request_and_a_request_is() -> None:
    for quiet in (
        "The terminal will hand over the cargo on Monday.",
        "Please hand over the documents to the broker.",
        "Wir haben die Freigabe der Sendung erhalten.",
    ):
        assert HighRiskReason.URGENT_RELEASE not in reasons(quiet), quiet
    for loud in ("Please hand over the cargo today.", "Wir bitten um Freigabe der Sendung MODEL."):
        assert HighRiskReason.URGENT_RELEASE in reasons(loud), loud
