"""Hold and restore publication (R07)."""

from __future__ import annotations

import pytest
from conftest import booked

from eoh.model import WorkKind
from eoh.scenario import FEED, evidence, t


def test_a_hold_freezes_the_customer_view_and_notices_and_resumes_only_with_evidence(home):
    ref = booked(home)
    frozen = home.render("A-SHIP", ref)
    notices = len(home.notices)
    item_id = home.pause_publication(ref, t("2026-12-10T12:00:00Z"), "PILOT-01 (MODEL)", "false binding status suspected")
    assert home.item(item_id).kind is WorkKind.PUBLICATION_HOLD and home.item(item_id).owner == "PILOT-01 (MODEL)"
    home.poll(FEED, t("2026-12-10T13:00:00Z"), True, [evidence(n, "2026-12-10T13:00:00Z") for n in ("load_s1_a", "load_s1_b", "eta_s1_jan2")])
    assert home.render("A-SHIP", ref) == frozen and len(home.notices) == notices
    with pytest.raises(ValueError):
        home.resume_publication(ref, t("2026-12-10T15:00:00Z"), "PILOT-01 (MODEL)", "  ")
    home.resume_publication(ref, t("2026-12-10T15:00:00Z"), "PILOT-01 (MODEL)", "records reconciled; approved by pilot owner")
    assert "S1: loaded" in home.render("A-SHIP", ref)
    assert home.notices_for("A-SHIP")[-1].kinds == ("loaded",)
    assert home.item(item_id).status == "closed"
    assert not home.is_paused(ref)
