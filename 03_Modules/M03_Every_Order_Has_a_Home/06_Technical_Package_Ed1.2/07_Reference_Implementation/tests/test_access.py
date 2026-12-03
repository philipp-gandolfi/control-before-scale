"""Customer and billing rights (A0-1.6, A0-1.7, R05)."""

from __future__ import annotations

import pytest
from conftest import accepted, booked, received

from eoh.scenario import FINANCE, build_home, replay, t


def test_an_order_is_invisible_until_readback_even_to_its_own_organization(home):
    ref = received(home)
    assert home.view("A-SHIP", ref) is None and home.search("A-SHIP") == []
    home.confirm_readback(ref, t("2026-12-03T14:08:00Z"))
    assert home.search("A-SHIP") == [ref]


def test_search_never_returns_another_organizations_order_even_by_exact_reference(home):
    ref = booked(home)
    assert home.search("B-SHIP", ref) == []
    assert home.search("A-SHIP", "0241") == [ref]
    assert home.view("B-SHIP", ref) is None and home.render("B-SHIP", ref) is None
    assert home.view("A-SHIP", "EO-MODEL-9999") is None


def test_a_draft_invoice_is_invisible_to_every_customer_role(home):
    ref = accepted(home)
    before = {p: home.render(p, ref) for p in ("A-SHIP", "A-BILL")}
    notices = len(home.notices)
    home.draft_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T15:00:00Z"), FINANCE)
    assert {p: home.render(p, ref) for p in ("A-SHIP", "A-BILL")} == before
    assert len(home.notices) == notices


def test_a_released_invoice_reaches_the_billing_role_only(home):
    ref = accepted(home)
    home.draft_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T15:00:00Z"), FINANCE)
    home.release_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T16:00:00Z"), FINANCE)
    billing = [d.kind.value for d in home.view("A-BILL", ref).documents]
    shipping = [d.kind.value for d in home.view("A-SHIP", ref).documents]
    assert "invoice" in billing and "invoice" not in shipping
    assert [n.kinds for n in home.notices_for("A-BILL")] == [("invoice",)]
    assert all("invoice" not in n.kinds for n in home.notices_for("A-SHIP"))


def test_only_finance_releases_an_invoice(home):
    ref = accepted(home)
    home.draft_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T15:00:00Z"), FINANCE)
    with pytest.raises(PermissionError):
        home.release_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T16:00:00Z"), "HOU-OCN-01 (MODEL)")


def test_a_new_invoice_version_is_a_new_draft_until_released(home):
    ref = accepted(home)
    home.draft_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T15:00:00Z"), FINANCE)
    home.release_invoice(ref, "INV-MODEL-0241-1", t("2026-12-20T16:00:00Z"), FINANCE)
    home.draft_invoice(ref, "INV-MODEL-0241-1", t("2026-12-21T15:00:00Z"), FINANCE)
    assert home.store.get(ref).documents["INV-MODEL-0241-1"].version == 2
    assert all(d.kind.value != "invoice" for d in home.view("A-BILL", ref).documents)


def test_organization_b_receives_no_notice_across_the_whole_model_order():
    home = build_home()
    replay(home)
    assert {n.principal_id for n in home.notices} == {"A-SHIP", "A-BILL"}
