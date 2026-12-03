"""IN8 proposals (Design 2A.12): records at the job, moves into the default inbox, and what is never filed by a rule."""

import dataclasses
import datetime as dt
import hashlib

import pytest
from effects_support import AlarmLog
from filing_support import (
    AT,
    BOX,
    BOX2,
    EDOCS,
    PLAIN,
    TEMPLATE,
    TEMPLATE_V3,
    TEMPLATE_V4,
    context,
    copies,
    invoice_ref,
    item,
    sha,
    token,
)
from mails import raw
from receiving import receiver

from emh import contracts
from emh.adapters.cargowise.edocs_mock import EdocsMock
from emh.adapters.fakes.targets import FakeWorld
from emh.adapters.sql.sqlite import SqliteEpisodes, SqliteFilingJournal, SqliteStore
from emh.domain.enums import Effect, MessageClass, Mode, Stage
from emh.domain.errors import DomainError
from emh.effects.outbox import Admission
from emh.filing import propose as filing
from emh.filing.matrix import DataType
from emh.filing.propose import Copy, Document
from emh.filing.review_folder import FailOpen, ReviewDecision
from emh.filing.routing import Destination
from emh.ports.docs import SIMULATION
from emh.ports.journal import EntryKind

T = "template:ocean-import-clerk"
POD = sha("MODEL proof of delivery")
SHADOW = Admission(Mode.SHADOW, frozenset(), frozenset())
L3 = Admission(Mode.LIMITED, frozenset({Stage.L3}), frozenset({Effect.FOLDER_MOVE, Effect.EDOCS_ATTACH}))


def label(business_id: str, mailbox: str = BOX) -> str:
    return Destination(business_id, "").label(mailbox)


def valid(plan: filing.Plan) -> None:
    for p in (*plan.records, *plan.moves):
        assert contracts.check("action.v1", p.row) == [] and p.row["status"] == "shadow"


def test_a_linked_message_is_proposed_to_its_job_and_to_its_client_folder() -> None:
    w = item("p1", job="S900000007", cls="carrier_notice")
    plan = filing.propose(
        w, copies(w, ["AAMk-1"]), [Document("proof_of_delivery", POD), Document(None, sha("x"))], context(), at=AT
    )
    valid(plan)
    assert plan.data_type is DataType.SHIPMENT_CORRESPONDENCE and plan.reason is None and plan.approvals == ()
    message, pod = plan.records
    assert message.row["key"] == {
        "effect": "edocs.attach",
        "business_id": f"job:S900000007|doc:{w.identity.value_hash}",
        "target_instance": EDOCS,
        "window_id": "none",
    }
    assert message.payload == {"hash": w.identity.value_hash, "record_type": "correspondence", "deliveries": [sha("AAMk-1")]}
    assert pod.payload == {"hash": POD, "record_type": "proof_of_delivery"}  # the unknown attachment is not filed
    (move,) = plan.moves
    assert move.row["key"]["business_id"] == f"workitem:{w.workitem_id}|filing:1" and move.row["key"]["target_instance"] == BOX
    assert move.payload == {
        "message": "AAMk-1",
        "source": "inbox",
        "folder_label": label(f"{T}|client:CUS-VEB|purpose:shipments"),
    }
    assert plan.next_filing == 2
    assert [(e.kind, e.code) for e in plan.journal] == [
        (EntryKind.PROPOSAL, "edocs_attach"),
        (EntryKind.PROPOSAL, "edocs_attach"),
        (EntryKind.PROPOSAL, "folder_move"),
    ]


def test_spam_and_phishing_are_never_filed() -> None:
    w = item("p2", cls="noise_spam_phish", review="security_verdict")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT)
    assert (plan.reason, plan.records, plan.moves) == ("security_verdict", (), ())
    assert plan.kept == (filing.Kept(BOX, "security_verdict"),) and plan.next_filing == 1


def test_a_held_item_stays_in_the_inbox_with_its_candidates() -> None:
    refs = [dict(token("S900000011"), evidence="none"), dict(token("S900000012"), evidence="none")]
    w = item("p3", cls="carrier_notice", refs=refs, review="several_matches", job_suggested="S900000011")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT)
    assert plan.reason == "review" and plan.candidates == ("S900000011", "S900000012") and not plan.records
    assert [(e.kind, e.code, e.job) for e in plan.journal if e.kind is EntryKind.REVIEW] == [
        (EntryKind.REVIEW, "several_matches", "S900000011"),
        (EntryKind.REVIEW, "several_matches", "S900000012"),
    ]
    risky = item("p4", cls="bank_detail_change", high_risk=["bank_change"], review="high_risk_bank_change")
    held = filing.propose(risky, copies(risky, ["AAMk-1"]), [], context(), at=AT)
    assert held.reason == "review" and held.candidates == ()
    assert [(e.code, e.job) for e in held.journal if e.kind is EntryKind.REVIEW] == [("high_risk_bank_change", None)]


def test_a_decision_opens_the_filing_and_names_the_jobs() -> None:
    refs = [dict(token("S900000011"), evidence="none"), dict(token("S900000012"), evidence="none")]
    w = item("p5", cls="carrier_notice", refs=refs, review="several_matches")
    both = ReviewDecision(("S900000011", "S900000012"), MessageClass.CARRIER_NOTICE)
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, decision=both)
    assert [r.row["key"]["business_id"].split("|")[0] for r in plan.records] == ["job:S900000011", "job:S900000012"]
    assert plan.kept == (filing.Kept(BOX, "no_client_folder"),)  # two clients and no choice: the copy stays
    chosen = dataclasses.replace(both, client="CUS-MER")
    moved = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, decision=chosen)
    assert moved.moves[0].payload["folder_label"] == label(f"{T}|client:CUS-MER|purpose:shipments")
    assert [e.job for e in moved.journal if e.kind is EntryKind.DECISION] == ["S900000011", "S900000012"]
    none = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, decision=ReviewDecision((), MessageClass.UNCLEAR))
    assert none.reason == "person_decides" and none.data_type is None and not none.records
    assert [e.job for e in none.journal if e.kind is EntryKind.DECISION] == [None]
    with pytest.raises(DomainError, match="not in the read model"):
        filing.propose(
            w, copies(w, ["AAMk-1"]), [], context(), at=AT, decision=ReviewDecision(("S999999999",), MessageClass.CARRIER_NOTICE)
        )
    with pytest.raises(ValueError, match="once"):
        ReviewDecision(("S900000011", "S900000011"), MessageClass.CARRIER_NOTICE)


def test_an_outgoing_message_is_filed_after_the_evidence_of_its_send() -> None:
    w = item("p6", job="S900000005", cls="status_inquiry")
    before = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, outgoing=True)
    assert before.reason == "not_sent" and not before.records and before.kept == (filing.Kept(BOX, "not_sent"),)
    after = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, outgoing=True, sent=True)
    assert after.records[0].payload["record_type"] == "sent_correspondence" and not after.moves
    assert after.kept == (filing.Kept(BOX, "outgoing"),)  # a sent copy stays in Sent Items


def test_supplier_invoices_go_to_ap_never_to_edocs() -> None:
    refs = [token("S900000011"), invoice_ref("IVM-7811", "S900000011")]
    w = item("p7", job="S900000011", cls="supplier_invoice", refs=refs)
    doc = sha("MODEL handling invoice")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [Document("commercial_invoice", doc)], context(), at=AT)
    assert plan.data_type is DataType.SUPPLIER_INVOICES and plan.records == () and plan.approvals == ("ap",)
    approvals = [(e.code, e.ref_hash, e.job) for e in plan.journal if e.kind is EntryKind.APPROVAL]
    assert approvals == [("ap_invoice_key", sha("IVM-7811"), "S900000011"), ("ap_register", doc, "S900000011")]
    assert plan.moves[0].payload["folder_label"] == label(f"{T}|client:CUS-VEB|purpose:billing")
    unlinked = item("p7b", cls="supplier_invoice")
    loose = filing.propose(unlinked, copies(unlinked, ["AAMk-1"]), [Document(None, doc)], context(), at=AT)
    assert [(e.code, e.job) for e in loose.journal if e.kind is EntryKind.APPROVAL] == [("ap_register", None)]


def test_copies_in_other_places() -> None:
    w = item(
        "p8", job="S900000007", cls="carrier_notice", copies=[(BOX, "a"), (BOX, "b"), (BOX2, "c"), (PLAIN, "d"), (BOX2, "e")]
    )
    plan = filing.propose(w, copies(w, ["a", "b", "c", "d", "e"], archived=frozenset({"e"})), [], context(), at=AT)
    by_copy = {p.payload["message"]: p for p in plan.moves}
    assert by_copy["a"].row["key"]["business_id"].endswith("|filing:1")
    assert by_copy["b"].row["key"]["business_id"].endswith("|filing:2")  # a duplicate's move is its own decision
    assert by_copy["b"].payload["folder_label"] == label(f"{T}|area:90|purpose:noise")
    assert by_copy["c"].row["key"]["target_instance"] == BOX2 and plan.next_filing == 3
    assert set(plan.kept) == {filing.Kept(PLAIN, "no_template"), filing.Kept(BOX2, "archived")}
    (locator,) = [e for e in plan.journal if e.kind is EntryKind.LOCATOR]
    assert (locator.code, locator.ref_hash, locator.job) == ("archive_locator", sha("e"), "S900000007")
    old = filing.propose(w, copies(w, ["a", "b"]), [], context(desks={BOX: TEMPLATE_V3}), at=AT)
    assert old.kept == (filing.Kept(BOX, "duplicate"),)  # a template without a review folder leaves it alone


def test_a_copy_that_is_already_there_or_not_routed_stays() -> None:
    w = item("p9", job="S900000007", cls="carrier_notice")
    there = label(f"{T}|client:CUS-VEB|purpose:shipments")
    plan = filing.propose(w, copies(w, ["AAMk-1"], folder=there), [], context(), at=AT)
    assert plan.kept == (filing.Kept(BOX, "already_there"),) and plan.next_filing == 1
    late = item("p10", job="S900000007", cls="exception_delay")
    older = context(desks={BOX: TEMPLATE_V4})  # version 4 has no route for exceptions; version 5 has (EM16 G-F48)
    assert filing.propose(late, copies(late, ["AAMk-1"]), [], older, at=AT).kept == (filing.Kept(BOX, "unrouted"),)
    foreign = item("p11", job="S900000007")
    with pytest.raises(DomainError, match="not a delivery"):
        filing.propose(foreign, [Copy(BOX, "AAMk-other")], [], context(), at=AT)
    with pytest.raises(DomainError, match="not a delivery"):
        filing.propose(foreign, [Copy(BOX2, "AAMk-1")], [], context(), at=AT)  # the right ID in the wrong mailbox


def test_internal_mail_without_a_job_is_internal() -> None:
    w = item("p12", cls="status_inquiry")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, internal=True)
    assert plan.data_type is DataType.INTERNAL_MAIL and plan.records == ()
    assert plan.kept == (filing.Kept(BOX, "no_client_folder"),)  # no route for it in the template: it stays


def test_what_edocs_holds_already_is_a_receipt_not_a_second_record(world: FakeWorld) -> None:
    mock = EdocsMock(world)
    assert mock.simulation == SIMULATION  # ENT2, EM08-Q13: a test fails if the mark is missing
    w = item("p13", job="S900000007", cls="document_received")
    world.db.execute("INSERT INTO document (job, hash, token, record_type) VALUES ('S900000007', ?, NULL, 'pod')", (POD,))
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [Document("proof_of_delivery", POD)], context(edocs=mock), at=AT)
    assert [r.payload["hash"] for r in plan.records] == [w.identity.value_hash]
    assert [(e.kind, e.code, e.ref_hash) for e in plan.journal if e.kind is EntryKind.RECEIPT] == [
        (EntryKind.RECEIPT, "already_filed", POD)
    ]
    assert mock.documents("S900000007")[0].record_type == "pod" and mock.documents("S900000001") == ()


def test_an_expired_quote_moves_to_the_expiry_folder_and_back() -> None:
    quote = {"stage": "expired", "valid_until": "2026-12-04", "reason": None, "decided_by": "expiry"}
    w = item("p14", cls="quote_or_rate_request", quote=quote, copies=[(BOX, "q1"), (BOX, "q2"), (PLAIN, "q3"), (BOX2, "q4")])
    open_folder = label(f"{T}|area:20|purpose:open")
    seen = [Copy(BOX, "q1", open_folder), Copy(BOX, "q2"), Copy(PLAIN, "q3"), Copy(BOX2, "q4", archived=True)]
    plan = filing.expire(w, seen, context(), at=AT, filing=3)
    (move,) = plan.moves
    assert move.payload == {"message": "q1", "source": open_folder, "folder_label": label(f"{T}|area:20|purpose:expired")}
    assert move.row["key"]["business_id"].endswith("|filing:3") and plan.next_filing == 4
    assert set(plan.kept) == {filing.Kept(BOX, "duplicate"), filing.Kept(PLAIN, "no_template"), filing.Kept(BOX2, "archived")}
    back = filing.reverse(move, at=AT)
    assert back.row["key"]["business_id"] == f"workitem:{w.workitem_id}|filing:3|reverse"
    assert back.payload == {"message": "q1", "folder_label": move.payload["folder_label"], "back_to": open_folder}
    assert contracts.check("action.v1", back.row) == []
    nowhere = {**TEMPLATE, "quotes": {**TEMPLATE["quotes"], "on_expiry": {"move_to": "77 Nowhere", "reversible": True}}}
    stuck = filing.expire(w, [Copy(BOX, "q1")], context(desks={BOX: nowhere}), at=AT, filing=3)
    assert stuck.kept == (filing.Kept(BOX, "unrouted"),) and stuck.next_filing == 3
    with pytest.raises(DomainError, match="only an expired quote"):
        filing.expire(item("p15", cls="quote_or_rate_request"), [], context(), at=AT, filing=1)
    with pytest.raises(DomainError, match="only a move"):
        filing.reverse(filing.propose(item("p16", job="S900000007"), [], [], context(), at=AT).records[0], at=AT)


def test_recording_admits_moves_only_in_l3_and_journals_every_line(store: SqliteStore) -> None:
    journal = SqliteFilingJournal(store)
    w = item("p17", job="S900000007", cls="carrier_notice")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT)
    statuses = filing.record(plan, store, L3, at=AT, journal=journal)
    assert sorted(statuses.values()) == ["intended", "shadow"]  # the move in L3; eDocs stays shadow until `write`
    assert len(journal.entries(workitem_id=w.workitem_id)) == len(plan.journal)
    again = filing.record(plan, store, L3, at=AT)
    assert again == statuses  # the same keys: nothing new, nothing twice
    shadow = filing.propose(item("p18", job="S900000007", cls="carrier_notice"), [], [], context(), at=AT)
    assert set(filing.record(shadow, store, SHADOW, at=AT).values()) == {"shadow"}


def test_fail_open_stops_moves_of_new_mail_and_alarms_once(store: SqliteStore) -> None:
    alarms = AlarmLog()
    gate = FailOpen(alarms, SqliteEpisodes(store))
    overdue = item("p19", review="no_match")
    late = AT + dt.timedelta(hours=9)  # the review item's deadline was eight hours after AT
    w = item("p20", job="S900000007", cls="carrier_notice")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=late)
    assert set(filing.record(plan, store, L3, at=late, gate=gate, items=[overdue]).values()) == {"shadow"}
    second = filing.propose(item("p21", job="S900000007", cls="carrier_notice"), [], [], context(), at=late)
    assert alarms.codes() == ["review.fail_open"]
    w3 = item("p22", job="S900000007", cls="carrier_notice")
    third = filing.propose(w3, copies(w3, ["AAMk-1"]), [], context(), at=late)
    filing.record(third, store, L3, at=late, gate=gate, items=[overdue])
    assert alarms.codes() == ["review.fail_open"] and second.moves == ()  # one alarm per episode


def test_the_pipeline_hands_attachment_types_and_hashes_to_filing() -> None:
    r = receiver()
    pod = b"%PDF-1.7 MODEL POD"
    out = r.receive(raw(attachments=[("POD S900000010.pdf", "application/pdf", pod)]), "OCEAN-IMPORT-HOU01", "AAMkAGI2-901", AT)
    assert out.documents == (("proof_of_delivery", hashlib.sha256(pod).hexdigest()),)
    w = out.workitem
    plan = filing.propose(
        w, [Copy("OCEAN-IMPORT-HOU01", "AAMkAGI2-901")], [Document(*d) for d in out.documents], context(), at=AT
    )
    assert {r.payload["record_type"] for r in plan.records} == {"correspondence", "proof_of_delivery"}


# --- EM16 --------------------------------------------------------------------------------------------------------------


def test_g_f47_a_remittance_is_no_supplier_invoice() -> None:
    w = item("e47", job="S900000011", cls="payment_or_remittance")
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [Document(None, sha("MODEL remittance"))], context(), at=AT)
    assert plan.data_type is None and plan.approvals == () and plan.records == () and plan.reason == "person_decides"
    assert not [e for e in plan.journal if e.code.startswith("ap_")]  # AP is never asked about a remittance
    assert plan.moves[0].payload["folder_label"] == label(f"{T}|client:CUS-VEB|purpose:billing")  # the folder stays


@pytest.mark.parametrize(
    ("cls", "folder"),
    [
        ("exception_delay", f"{T}|client:CUS-VEB|purpose:shipments"),
        ("exception_damage", f"{T}|client:CUS-VEB|purpose:shipments"),
        ("exception_demurrage_detention", f"{T}|client:CUS-VEB|purpose:shipments"),
        ("exception_customs_hold", f"{T}|area:40"),
    ],
)
def test_g_f48_exceptions_are_filed_and_a_hold_is_correspondence(cls: str, folder: str) -> None:
    w = item(f"e48-{cls}", job="S900000007", cls=cls)
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT)
    assert plan.moves[0].payload["folder_label"] == label(folder)
    assert plan.data_type is DataType.SHIPMENT_CORRESPONDENCE  # no customs record without an entry number (O23)
    assert [r.payload["record_type"] for r in plan.records] == ["correspondence"]


def test_g_f49_an_expired_quote_in_review_waits_for_a_person() -> None:
    quote = {"stage": "expired", "valid_until": "2026-12-04", "reason": None, "decided_by": "expiry"}
    risky = item("e49", cls="quote_or_rate_request", quote=quote, high_risk=["urgent_release"], review="high_risk_urgent_release")
    plan = filing.expire(risky, copies(risky, ["AAMk-1"]), context(), at=AT, filing=2)
    assert (plan.moves, plan.reason, plan.next_filing) == ((), "review", 2)
    assert plan.kept == (filing.Kept(BOX, "review"),)


def test_g_f50_a_person_who_may_clear_the_verdict_can_file_a_false_positive() -> None:
    w = item("e50", cls="noise_spam_phish", review="security_verdict")
    decision = ReviewDecision(("S900000007",), MessageClass.CARRIER_NOTICE, client="CUS-VEB")
    assert filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, decision=decision).reason == "security_verdict"
    cleared = dataclasses.replace(decision, security_cleared=True)
    plan = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, decision=cleared)
    assert plan.reason is None and len(plan.records) == 1 and len(plan.moves) == 1
    assert filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT).reason == "security_verdict"


def test_g_f59_a_filing_number_that_holds_another_move_is_refused(store: SqliteStore) -> None:
    w = item("e59", job="S900000007", cls="carrier_notice", copies=[(BOX, "a"), (BOX, "b")])
    first = filing.propose(w, copies(w, ["a", "b"]), [], context(), at=AT)
    filing.record(first, store, L3, at=AT)
    assert first.next_filing == 3
    decision = ReviewDecision(("S900000007",), MessageClass.CARRIER_NOTICE)
    reused = filing.propose(w, copies(w, ["a"]), [], context(), at=AT, filing=2, decision=decision)  # 2 is the duplicate's
    with pytest.raises(DomainError, match="holds another move"):
        filing.record(reused, store, L3, at=AT)
    stored = store.get(first.moves[1].row["key_hash"])
    assert stored is not None and stored.payload["message"] == "b"  # the duplicate's move is untouched
    fine = filing.propose(w, copies(w, ["a"]), [], context(), at=AT, filing=first.next_filing, decision=decision)
    assert set(filing.record(fine, store, L3, at=AT).values()) == {"intended", "shadow"}
