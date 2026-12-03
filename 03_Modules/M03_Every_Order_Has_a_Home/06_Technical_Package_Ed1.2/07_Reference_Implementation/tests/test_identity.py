"""Accept each order once (A0-1.1, A0-1.3, R01, R02, R04)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest
from conftest import received, visible

from eoh.model import Channel, Receipt, WorkKind
from eoh.scenario import build_home, edi_receipt, email_receipt, po_facts, t
from eoh.service import HomeConfig, OrderHome


def test_edi_then_email_copy_is_one_order_with_two_receipts_and_one_receipt_notice(home):
    ref = visible(home)
    outcome = home.receive(email_receipt("2026-12-03T14:11:00Z"))
    assert outcome.disposition == "duplicate" and outcome.order_ref == ref
    assert len(home.store.all()) == 1
    assert [r.disposition for r in home.store.get(ref).receipts] == ["new_order", "duplicate"]
    assert len([n for n in home.notices if "received" in n.kinds]) == 1


def test_email_first_then_edi_is_still_one_order(home):
    first = home.receive(email_receipt("2026-12-03T14:01:00Z"))
    second = home.receive(edi_receipt("2026-12-03T14:03:00Z"))
    assert first.disposition == "new_order"
    assert second.disposition == "duplicate" and second.order_ref == first.order_ref


def test_a_transport_retry_is_recognized_by_its_message_key(home):
    ref = received(home)
    again = home.receive(edi_receipt("2026-12-03T14:05:00Z"))
    assert again.disposition == "retry" and again.order_ref == ref
    assert len(home.store.get(ref).receipts) == 1


def test_a_reused_message_key_with_another_order_id_is_another_order(home):
    first = home.receive(edi_receipt("2026-12-03T14:03:00Z"))
    reused = replace(edi_receipt("2026-12-03T14:05:00Z"), customer_order_id="PO-MODEL-9999")
    second = home.receive(reused)
    assert second.disposition == "new_order" and second.order_ref != first.order_ref
    assert len(home.store.all()) == 2
    assert home.receive(reused).disposition == "retry"  # the real resend of that second message


def test_a_reused_message_key_with_changed_facts_is_a_change_not_a_resend(home):
    ref = received(home)
    changed = home.receive(edi_receipt("2026-12-03T15:00:00Z", facts=po_facts(date(2026, 12, 10))))
    assert changed.disposition == "amendment_proposed" and changed.order_ref == ref


def test_an_unresolved_input_is_read_again_when_replayed_after_the_fix():
    base = build_home()
    home = OrderHome(replace(base.config, approved_locations=frozenset({"DEHAM"})), base.directory, base.quotes, base.routing)
    first = home.receive(edi_receipt("2026-12-03T14:03:00Z"))
    assert first.disposition == "unresolved"
    assert home.receive(edi_receipt("2026-12-03T14:30:00Z")).work_item == first.work_item  # same item, not a second one
    home.config = replace(home.config, approved_locations=frozenset({"DEHAM", "USHOU"}))
    replayed = home.receive(edi_receipt("2026-12-03T16:00:00Z"))
    assert replayed.disposition == "new_order"
    assert home.open_items() == []
    closures = sorted(i.closure for i in home.items)
    assert closures == [f"input replayed: new_order on {replayed.order_ref}"] * 2


def test_customer_order_ids_are_normalized_before_matching(home):
    received(home)
    copy = Receipt(Channel.EMAIL, "<x@alder-reach.example>", t("2026-12-03T14:20:00Z"), "Orders@Alder-Reach.example", " po-model-4711 ", po_facts())
    assert home.receive(copy).disposition == "duplicate"


def test_the_same_order_id_from_another_organization_is_another_order(home):
    received(home)
    other = Receipt(Channel.EDI, "ISA-B-1", t("2026-12-03T14:30:00Z"), "ZZ:BIRCHLANE", "PO-MODEL-4711", replace(po_facts(), quote_id="Q-MODEL-2001", quote_edition=1))
    outcome = home.receive(other)
    assert outcome.disposition == "new_order"
    assert len(home.store.all()) == 2


@pytest.mark.parametrize(
    "receipt, reason",
    [
        (Receipt(Channel.EDI, "ISA-X", t("2026-12-03T14:03:00Z"), "ZZ:UNKNOWN", "PO-1", po_facts()), "verified organization"),
        (Receipt(Channel.EMAIL, "<y@x.example>", t("2026-12-03T14:03:00Z"), "someone@unverified.example", "PO-1", po_facts()), "verified organization"),
        (Receipt(Channel.EDI, "ISA-Y", t("2026-12-03T14:03:00Z"), "ZZ:ALDERREACH", None, po_facts()), "order ID"),
        (Receipt(Channel.EDI, "ISA-Z", t("2026-12-03T14:03:00Z"), "ZZ:ALDERREACH", "PO 1 ä", po_facts()), "unsupported characters"),
    ],
)
def test_unresolved_input_stays_in_the_intake_queue_and_is_never_shown(home, receipt, reason):
    outcome = home.receive(receipt)
    assert outcome.disposition == "unresolved" and outcome.order_ref is None
    item = home.item(outcome.work_item)
    assert item.kind is WorkKind.INTAKE and item.owner == "HOU-INT-01 (MODEL)" and reason in item.reason
    assert home.store.all() == [] and home.search("A-SHIP") == []


def test_an_unknown_location_goes_to_intake_and_to_the_data_steward(home):
    bad = replace(po_facts(), origin="DEXXX")
    outcome = home.receive(edi_receipt("2026-12-03T14:03:00Z", facts=bad))
    assert outcome.disposition == "unresolved"
    kinds = sorted(i.kind.value for i in home.open_items())
    assert kinds == ["intake", "master_data"]
    steward = home.open_items(WorkKind.MASTER_DATA)[0]
    assert steward.owner == "MDM-01 (MODEL)" and "DEXXX" in steward.refs


def test_location_alias_from_config_is_applied():
    base = build_home()
    home = OrderHome(
        HomeConfig(location_aliases={"HAMBURG": "DEHAM"}), base.directory, base.quotes, base.routing
    )
    facts = replace(po_facts(), origin="Hamburg")
    outcome = home.receive(edi_receipt("2026-12-03T14:03:00Z", facts=facts))
    assert outcome.disposition == "new_order"
    assert home.store.get(outcome.order_ref).effective.origin == "DEHAM"


def test_a_materially_different_email_copy_is_a_change_to_verify_not_a_second_order(home):
    ref = visible(home)
    outcome = home.receive(email_receipt("2026-12-03T14:11:00Z", facts=po_facts(date(2026, 12, 10))))
    assert outcome.disposition == "amendment_proposed" and outcome.order_ref == ref
    amendment = home.store.get(ref).amendments[0]
    assert amendment.needs_verification is True
    assert home.item(outcome.work_item).next_action.startswith("Verify the change with the customer")
    assert home.store.get(ref).effective == po_facts()


def test_an_uncertain_write_is_resolved_by_readback_before_any_second_write(home):
    home.store.fail_after_commit = 1
    first = home.receive(edi_receipt("2026-12-03T14:03:00Z"))
    assert first.disposition == "new_order"
    assert home.write_recoveries == 1 and home.store.writes == 1
    assert len(home.store.all()) == 1
    again = home.receive(edi_receipt("2026-12-03T14:04:00Z"))
    assert again.disposition == "retry"
    home.confirm_readback(first.order_ref, t("2026-12-03T14:08:00Z"))
    assert len([n for n in home.notices if "received" in n.kinds]) == 1


def test_naive_times_are_rejected(home):
    from datetime import datetime

    receipt = replace(edi_receipt("2026-12-03T14:03:00Z"), received_at=datetime(2026, 12, 3, 14, 3))
    with pytest.raises(ValueError):
        home.receive(receipt)
