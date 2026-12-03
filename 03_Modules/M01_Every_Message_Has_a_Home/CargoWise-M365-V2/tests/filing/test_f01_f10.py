"""The ten filing cases of EM03 (F01 to F10) as the acceptance tests of the filing matrix (Design 4.1).

Each case is run as the pilot runs it: as proposals, with the trace inspected. Jobs come from the EM03 realism read
model; mailboxes, messages and PSTs are MODEL. A case checks the data type, its row of the matrix, and what V2
proposes, keeps, journals and never does. Durations and disposition stay with Records Management.
"""

import datetime as dt
import hashlib

from filing_support import AT, BOX, BOX2, MATRIX, PLAIN, REALISM, context, copies, invoice_ref, item, sha, token

from emh.adapters.fakes.filing import FakeLibrary, MemoryFiles, ModelPstLister
from emh.adapters.sql.sqlite import SqliteFilingJournal, SqliteStore
from emh.domain.enums import MessageClass, Mode
from emh.effects.outbox import Admission
from emh.filing import controlled, invoices
from emh.filing import propose as filing
from emh.filing.matrix import DataType, Home
from emh.filing.propose import Document
from emh.filing.pst import import_plan, inventory, manifest, reconcile
from emh.filing.review_folder import ReviewDecision
from emh.inbound.followup import document_type_of
from emh.ports.docs import LibraryDocument
from emh.ports.journal import EntryKind, JournalEntry

SHADOW = Admission(Mode.SHADOW, frozenset(), frozenset())


def row(data_type: DataType) -> tuple[object, ...]:
    r = MATRIX.row(data_type)
    return (r.home, r.key, r.owner, r.retention.record_class, r.label, r.legal_hold, tuple(r.access), r.evidence)


def test_f01_one_record_for_a_carrier_note_delivered_at_three_mailboxes() -> None:
    w = item("F01", job="S900000007", cls="carrier_notice", copies=[(BOX, "f01-a"), (BOX2, "f01-b"), (PLAIN, "f01-c")])
    plan = filing.propose(w, copies(w, ["f01-a", "f01-b", "f01-c"]), [], context(), at=AT)
    assert plan.data_type is DataType.SHIPMENT_CORRESPONDENCE
    assert row(DataType.SHIPMENT_CORRESPONDENCE) == (
        Home.CARGOWISE_EDOCS,
        "job_number",
        "desk",
        "shipment_correspondence",
        "Shipment record",
        "purview_mailbox_hold",
        ("desk", "branch"),
        "filing_journal",
    )
    (record,) = plan.records  # one canonical record: the job and the message's identity hash
    assert record.row["key"]["business_id"] == f"job:S900000007|doc:{w.identity.value_hash}"
    assert record.payload["deliveries"] == sorted(sha(i) for i in ("f01-a", "f01-b", "f01-c"))  # three delivery links
    assert sorted(m.row["key"]["target_instance"] for m in plan.moves) == [BOX, BOX2]
    assert plan.kept == (filing.Kept(PLAIN, "no_template"),)
    back = [filing.reverse(m, at=AT) for m in plan.moves]  # withdrawing is its own key, back to where it was
    assert {b.payload["back_to"] for b in back} == {"inbox"}
    assert MATRIX.home_now(DataType.SHIPMENT_CORRESPONDENCE, edocs_write=False) is Home.MAILBOX_FOLDER  # until ENT2


def test_f02_a_branch_procedure_is_proposed_to_document_control() -> None:
    found = controlled.find(["Badge procedure for all docks: YARD-SOP-17 v3"])
    library = FakeLibrary({"YARD-SOP-17": LibraryDocument("YARD-SOP-17", 2, (1, 2), None)})
    p = controlled.propose(found, library, workitem_id=item("F02").workitem_id, at=AT)
    assert p is not None and (p.action, p.key, p.version, p.current) == ("new_version", "YARD-SOP-17", 3, 2)
    assert p.approvals == ("document_control",)  # after approval v3 is current and v2 stays in the history
    assert row(DataType.CONTROLLED_DOCUMENTS) == (
        Home.SHAREPOINT_LIBRARY,
        "document_control_number_version",
        "document_control",
        "branch_procedure",
        "Branch procedure",
        "per_compliance",
        ("branch_readers", "document_control"),
        "library_version_history",
    )
    w = item("F02", cls="unclear", review="no_match")  # no job: the message itself waits for a person
    assert filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT).records == ()


def test_f03_a_renamed_invoice_attachment_is_one_blob_with_two_receipts() -> None:
    blob = sha("MODEL handling invoice IVM-7811")
    first = item("F03-a", job="S900000011", cls="supplier_invoice")
    second = item("F03-b", job="S900000011", cls="supplier_invoice")  # the same file under another name
    other_job = item("F03-c", job="S900000039", cls="supplier_invoice")
    plans = [
        filing.propose(w, copies(w, ["AAMk-1"]), [Document(None, blob)], context(), at=AT) for w in (first, second, other_job)
    ]
    receipts = [[(e.code, e.job, e.ref_hash) for e in p.journal if e.kind is EntryKind.APPROVAL] for p in plans]
    assert receipts[0] == receipts[1] == [("ap_register", "S900000011", blob)]  # one blob identity, two receipt links
    assert receipts[2] == [("ap_register", "S900000039", blob)]  # another job: its own association
    assert all(p.records == () and p.approvals == ("ap",) for p in plans)  # the AP record, never eDocs
    assert row(DataType.SUPPLIER_INVOICES)[:3] == (Home.INVOICE_PORTAL, "supplier_invoice_key", "finance")


def test_f04_an_amended_invoice_under_hold_keeps_both_versions_and_ap_makes_one_current(store: SqliteStore) -> None:
    """AP reviews every version; a promotion makes the revision current, both stay; withdrawing it restores the
    original. The hold governs disposition, which V2 never does, not the promotion (EM16 G-F58)."""
    refs = [token("S900000035"), invoice_ref("IVM-7835", "S900000035")]
    original = item("F04-a", job="S900000035", cls="supplier_invoice", refs=refs)
    amended = item("F04-b", job="S900000035", cls="supplier_invoice", refs=refs)
    journal = SqliteFilingJournal(store)
    first, second = hashlib.sha256(b"original").hexdigest(), hashlib.sha256(b"amended").hexdigest()
    for w, digest in ((original, first), (amended, second)):
        plan = filing.propose(w, copies(w, ["AAMk-1"]), [Document(None, digest)], context(), at=AT)
        assert plan.approvals == ("ap",) and plan.records == ()  # AP reviews it; nothing goes to eDocs
        filing.record(plan, store, SHADOW, at=AT, journal=journal)
    key = sha("IVM-7835")  # one supplier invoice key for both versions
    assert invoices.versions(journal.current(job="S900000035"), key) == (first, second)
    assert invoices.current(journal.current(job="S900000035"), key) == first  # before AP decides
    promotion = invoices.promote(
        journal.current(job="S900000035"), key, second, job="S900000035", workitem_id=amended.workitem_id, at=AT
    )
    seq = journal.append(promotion)
    assert invoices.current(journal.current(job="S900000035"), key) == second
    assert invoices.versions(journal.current(job="S900000035"), key) == (first, second)  # the original is kept
    journal.append(invoices.withdraw(seq, promotion, at=AT))  # AP reverses the promotion
    assert invoices.current(journal.current(job="S900000035"), key) == first
    assert len(journal.entries(job="S900000035")) == 6  # two keys, two versions, a promotion, its withdrawal: nothing rewritten
    assert MATRIX.row(DataType.SUPPLIER_INVOICES).legal_hold == "per_compliance"


def test_f05_one_message_for_two_jobs_stays_one_review_item_until_a_person_decides() -> None:
    refs = [dict(token("S900000011"), evidence="none"), dict(token("S900000012"), evidence="none")]
    w = item("F05", cls="change_request", refs=refs, review="several_matches")
    held = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT)
    assert (held.reason, held.candidates, held.records, held.moves) == ("review", ("S900000011", "S900000012"), (), ())
    assert {(e.job, e.ref_hash) for e in held.journal if e.kind is EntryKind.REVIEW} == {
        ("S900000011", w.identity.value_hash),
        ("S900000012", w.identity.value_hash),
    }
    decision = ReviewDecision(("S900000011", "S900000012"), MessageClass.CHANGE_REQUEST, client="CUS-VEB")
    decided = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, filing=held.next_filing, decision=decision)
    assert len(decided.records) == 2 and decided.moves[0].row["key"]["business_id"].endswith("|filing:1")


def test_f06_an_approved_eta_notice_is_filed_after_evidence_of_its_send() -> None:
    w = item("F06", job="S900000005", cls="status_inquiry")
    assert filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, outgoing=True).reason == "not_sent"
    sent = filing.propose(w, copies(w, ["AAMk-1"]), [], context(), at=AT, outgoing=True, sent=True)
    (record,) = sent.records
    assert record.payload["record_type"] == "sent_correspondence" and record.payload["deliveries"] == [sha("AAMk-1")]


def test_f07_a_late_terminal_sheet_is_filed_in_the_completed_job_and_a_rescan_is_a_new_version() -> None:
    """The sheet is a typed record of its job, keyed by its content hash; the rescan is a record of its own beside it, so
    the original is kept. Labeling the rescan as a version is document control's, in eDocs (EM16 G-F58)."""
    assert {j["job_number"]: j["status"] for j in REALISM["jobs"]}["S900000041"] == "closed"
    assert document_type_of("Terminal sheet S900000041.pdf") == "terminal_sheet"
    sheet = item("F07-a", job="S900000041", cls="document_received")
    rescan = item("F07-b", job="S900000041", cls="document_received")
    plans = [
        filing.propose(w, copies(w, ["AAMk-1"]), [Document("terminal_sheet", sha(name))], context(), at=AT)
        for w, name in ((sheet, "scan"), (rescan, "rescan"))
    ]
    sheets = [r.payload for p in plans for r in p.records if r.payload["record_type"] == "terminal_sheet"]
    assert sheets == [
        {"hash": sha("scan"), "record_type": "terminal_sheet"},
        {"hash": sha("rescan"), "record_type": "terminal_sheet"},
    ]
    keys = {r.row["key"]["business_id"] for p in plans for r in p.records}
    assert {f"job:S900000041|doc:{sha('scan')}", f"job:S900000041|doc:{sha('rescan')}"} <= keys  # two records, none replaced
    assert all(p.moves for p in plans)  # the client folder of a closed job is still the client's
    assert MATRIX.document_type("terminal_sheet") is DataType.SHIPMENT_DOCUMENTS


def test_f08_a_technical_trace_is_metadata_only_and_corrected_by_a_linked_entry(store: SqliteStore) -> None:
    journal = SqliteFilingJournal(store)
    event = sha("MODEL retry event S900000039")
    bad = journal.append(JournalEntry(EntryKind.PROPOSAL, "retry_result", AT, job="S900000039", ref_hash=event))
    journal.append(JournalEntry(EntryKind.CORRECTION, "retry_result", AT, job="S900000039", ref_hash=event, supersedes=bad))
    assert [e.kind for _, e in journal.current(job="S900000039")] == [EntryKind.CORRECTION]  # the aggregate counts these
    assert len(journal.entries(job="S900000039")) == 2  # nothing is rewritten
    assert row(DataType.V2_DATA)[:3] == (Home.AZURE_SQL, "action_key_hash_workitem_id", "it")
    assert row(DataType.V2_DATA)[6:] == (("it", "auditors"), "append_only_journal")


def test_f09_mail_in_the_in_place_archive_stays_the_source_and_gets_a_locator() -> None:
    w = item("F09", job="S900000042", cls="carrier_notice", copies=[(BOX, "f09-archived")])
    plan = filing.propose(w, copies(w, ["f09-archived"], archived=frozenset({"f09-archived"})), [], context(), at=AT)
    assert plan.moves == () and plan.kept == (filing.Kept(BOX, "archived"),)  # never moved, never copied
    (locator,) = [e for e in plan.journal if e.kind is EntryKind.LOCATOR]
    assert (locator.job, locator.ref_hash) == ("S900000042", sha("f09-archived"))
    assert all(r.row["status"] == "shadow" for r in plan.records)


def test_f10_a_twelve_item_pst_is_inventoried_planned_and_reconciled_without_a_second_import() -> None:
    files = MemoryFiles()
    files.add("share", "HOU01/2019-desk.pst", b"MODEL PST" * 1000)
    roots = {"HOU-FS01-ARCHIVE": "share"}
    (volume,) = inventory.metadata(files, roots)
    assert files.reads == 0  # step one reads no byte
    (digest,) = inventory.hash_scan(files, roots, [volume], budget_bytes=10**6)
    assert digest.status == "hashed"
    rows = [("Inbox", f"<f10-{i:02d}@example.org>", 2_000) for i in range(11)] + [("Inbox", "<f10-03@example.org>", 2_000)]
    lister = ModelPstLister({volume.volume_id: rows})
    m = manifest.listed(lister, volume, digest.sha256 or "")
    target = import_plan.Target("OCEAN-IMPORT-HOU01", "ocean-import-hou01@kinward-model.example.org", False, "/Imported/2019")
    scope = import_plan.Scope("records_manager", dt.date(2026, 12, 7), "CHG-MODEL-F10")
    plan = import_plan.plan(
        m, file_name="2019-desk.pst", size=volume.size, target=target, scope=scope, planned_on=scope.approved_on
    )
    assert len(m.items) == 12 and plan.new_items == 11 and len(plan.duplicate_hashes) == 1  # one documented duplicate
    assert [x.name for x in plan.steps[:2]] == ["verify_source", "dry_run"] and plan.source_sha256 == digest.sha256
    assert import_plan.verify(plan, digest)  # the file is hashed again right before the dry run (EM16 G-F52)
    assert plan.control_file_id == hashlib.sha256(plan.mapping_csv.encode()).hexdigest()
    after = sorted(plan.new_hashes)  # what the probe import left in the target folder
    first = reconcile.reconcile(plan, after)
    assert (first.verified, first.missing, first.unexpected, first.duplicates, first.complete) == (11, 0, 0, 1, True)
    second = import_plan.plan(
        m, file_name="2019-desk.pst", size=volume.size, target=target, scope=scope, existing=after, planned_on=scope.approved_on
    )
    assert second.batch_id == plan.batch_id and second.new_items == 0  # a second identical batch adds nothing
    again = reconcile.reconcile(second, after, before=after)
    assert (again.verified, again.missing, again.unexpected, again.complete) == (0, 0, 0, True)
    assert row(DataType.PST_ORIGINALS)[:3] == (Home.SOURCE_ARCHIVE, "volume_id", "it")
    assert MATRIX.row(DataType.PST_ORIGINALS).legal_hold == "originals_held_in_place"
    assert plan.steps[-1].name == "retention_hold_review" and plan.steps[-1].owner == "records_manager"
