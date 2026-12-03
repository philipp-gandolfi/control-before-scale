"""EO-MODEL-0241 end to end: the trace file is the oracle for every customer view and notice."""

from __future__ import annotations

import csv
import io

import pytest
from conftest import FIXTURES, PACKAGE

from eoh.model import WorkKind
from eoh.replay import HEADER, check, render_csv
from eoh.scenario import ORDER, STEPS, build_home, replay

TRACE = FIXTURES / "MODEL_Order_Trace.csv"


def test_replay_matches_the_trace_file_byte_for_byte():
    assert check(TRACE) == []


def test_package_copy_of_the_trace_is_identical():
    copy = PACKAGE / "05_Working_Files" / "MODEL_Order_Trace.csv"
    if not copy.exists():
        pytest.skip("code used outside the package folder")
    assert copy.read_bytes() == TRACE.read_bytes()


def test_trace_has_one_row_per_step_and_the_agreed_columns():
    rows = list(csv.reader(io.StringIO(render_csv().decode("utf-8-sig"))))
    assert rows[0] == HEADER
    assert [r[0] for r in rows[1:]] == [s.step_id for s in STEPS]
    assert all(r[-1] == "MODEL" for r in rows[1:])


@pytest.mark.parametrize("result", replay(), ids=lambda r: r.step.step_id)
def test_each_step_opens_and_closes_exactly_the_expected_work(result):
    assert sorted(result.opened) == sorted(result.step.opened)
    assert sorted(result.closed) == sorted(result.step.closed)


def test_org_b_never_sees_a_reference_a_title_a_count_a_document_or_a_notice():
    home = build_home()
    for result in replay(home):
        assert result.views["B-SHIP"] == "No view"
        assert home.search("B-SHIP") == []
        assert home.view("B-SHIP", ORDER) is None
    assert home.notices_for("B-SHIP") == []


def test_one_receipt_notice_and_five_minutes_to_visible_receipt():
    home = build_home()
    replay(home)
    receipts = [n for n in home.notices if "received" in n.kinds]
    assert len(receipts) == 1
    order = home.store.get(ORDER)
    assert (order.visible_from - order.received_at).total_seconds() == 300
    assert len(order.receipts) == 3  # EDI, email copy, EDI change


def test_final_state_matches_the_epilogue():
    home = build_home()
    results = replay(home)
    order = home.store.get(ORDER)
    assert all(s.delivered for s in order.shipments.values())
    assert results[-1].views["A-BILL"].startswith("Delivered.")
    assert "invoice INV-MODEL-0241-1 v1" in results[-1].views["A-BILL"]
    assert "invoice" not in results[-1].views["A-SHIP"]
    assert home.open_items() == []
    assert home.last_action(ORDER)[1:] == ("FIN-AR-01 (MODEL)", "invoice INV-MODEL-0241-1 released")


def test_the_three_feed_cases_route_to_different_owners():
    home = build_home()
    replay(home)
    kinds = {i.kind: i for i in home.items}
    assert kinds[WorkKind.FEED_INCIDENT].owner == "IT-INT-01 (MODEL)"
    assert kinds[WorkKind.MISSING_MILESTONE].owner == "HOU-OCN-01 (MODEL)"
    assert len([i for i in home.items if i.kind is WorkKind.FEED_INCIDENT]) == 1
    valid_empty = home.reports[0]
    assert valid_empty.retrieval == "ok" and valid_empty.opened == () and valid_empty.applied == 0
