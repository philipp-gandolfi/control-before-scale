from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from eoh.model import Facts
from eoh.scenario import CARRIER, DEPUTY, ORDER, OWNER, build_home, edi_receipt, po_facts, t
from eoh.service import OrderHome

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
PACKAGE = HERE.parent.parent  # the package folder when the code sits in 07_Reference_Implementation


@pytest.fixture
def home() -> OrderHome:
    return build_home()


def received(home: OrderHome, at: str = "2026-12-03T14:03:00Z", facts: Facts | None = None) -> str:
    outcome = home.receive(edi_receipt(at, facts=facts))
    assert outcome.order_ref is not None
    return outcome.order_ref


def visible(home: OrderHome) -> str:
    ref = received(home)
    home.confirm_readback(ref, t("2026-12-03T14:08:00Z"))
    return ref


def accepted(home: OrderHome) -> str:
    ref = visible(home)
    home.accept(ref, t("2026-12-03T15:10:00Z"), OWNER, OWNER, DEPUTY)
    return ref


def booked(home: OrderHome) -> str:
    """Accepted, both bookings requested and confirmed (as M05 to M07)."""
    from eoh.scenario import evidence

    ref = accepted(home)
    home.request_booking(ref, "S1", CARRIER, "CBR-MODEL-01", t("2026-12-10T20:00:00Z"), t("2026-12-03T15:40:00Z"), OWNER)
    home.request_booking(ref, "S2", CARRIER, "CBR-MODEL-02", t("2026-12-12T18:00:00Z"), t("2026-12-03T15:40:00Z"), OWNER)
    home.apply_evidence(evidence("conf_s1", "2026-12-03T21:40:00Z"))
    home.apply_evidence(evidence("conf_s2", "2026-12-04T16:15:00Z"))
    return ref


def changed_facts(ready: date = date(2026, 12, 13)) -> Facts:
    return po_facts(ready)


__all__ = ["ORDER", "accepted", "booked", "changed_facts", "received", "visible"]
