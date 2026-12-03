from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date, timedelta
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pypdf import PdfReader

from model.catalog import load_catalog
from model.pricing import MODEL_NOW, QuoteRequest

from c2.archive import ArchivedArtifact, SimulatedArchive
from c2.documents import canonical_json, digest
from c2.journal import QuoteJournal
from c2.records import (
    ArchiveState, ArtifactKind, CustomerState, QuoteConflict, QuoteNotFound, Scope,
    VerifiedActor,
)
from c2.workflow import QuoteWorkflow


FIRM = QuoteRequest(product="HAM-HOU-FCL-PORT", pickup="2026-12-15", units=2)
BUDGET = QuoteRequest(product="RUHR-HOU-PROJECT", pickup="2027-04-15", units=2)
UNAVAILABLE = QuoteRequest(product="HAM-HOU-FCL-DOOR", pickup="2026-12-15", units=1)
ALPHA = Scope("MODEL-ALPHA", "MODEL-KINWARD-TEST")
GUEST = Scope("GUEST-0A1B2C3D4E5F", "MODEL-KINWARD-TEST")
OTHER_GUEST = Scope("GUEST-FFFFFFFFFFFF", "MODEL-KINWARD-TEST")


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.db_path = Path(scratch.name) / "ledger.sqlite"
        self.now = MODEL_NOW
        self.catalog = load_catalog()
        self.archive = SimulatedArchive()
        self.owner = VerifiedActor(ALPHA, "customer")
        self.pricing = VerifiedActor(ALPHA, "pricing")
        self.workflow = self.restart()

    def restart(self):
        return QuoteWorkflow(QuoteJournal(self.db_path), self.archive, self.catalog, lambda: self.now)

    def submit(self, request=FIRM, attempt_id="attempt-1"):
        intention = self.workflow.start_quote(self.owner)
        reference = self.workflow.submit(self.owner, intention.id, attempt_id, request)
        return reference, intention

    def finish_archive(self, reference, workflow=None):
        workflow = workflow or self.workflow
        for _ in range(7):
            state = workflow.archive_step(reference)
            if state == ArchiveState.ARCHIVED_UNPUBLISHED:
                return state
        self.fail(f"No archive confirmation. Last state {state}.")

    def sole_case(self, reference):
        evidence = self.archive.read(reference)
        self.assertTrue(evidence.confirmed)
        self.assertEqual(len(evidence.matches), 1)
        return evidence.matches[0]

    def proof(self, reference):
        case = self.sole_case(reference)
        return {attachment.kind: digest(attachment.content) for attachment in case.artifacts}

    def assert_no_price(self, reference, state=CustomerState.PROCESSING):
        view = self.workflow.customer_view(self.owner, reference)
        self.assertEqual(view.state, state)
        self.assertIsNone(view.pdf)

    def assert_withheld_pricing(self, reference):
        with self.assertRaises(QuoteNotFound):
            self.workflow.pricing_document(self.pricing, reference)

    def test_a01_both_price_kinds_release_only_after_two_verified_artifacts(self):
        cases = [
            (FIRM, "Firm Quote", "USD 4,370.00", True),
            (BUDGET, "Project Budget Estimate", "USD 24,000.00 to USD 32,000.00", False),
        ]
        for index, (request, title, amount, deadline) in enumerate(cases, 1):
            with self.subTest(title=title):
                reference, intention = self.submit(request, f"artifact-test-{index}")
                self.assert_no_price(reference)
                self.assertEqual(self.workflow.archive_step(reference), ArchiveState.CALCULATED_LOCAL)
                self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_PARTIAL)
                self.assertEqual(len(self.sole_case(reference).artifacts), 1)
                self.assert_no_price(reference)
                with self.assertRaises(QuoteNotFound):
                    self.workflow.pricing_document(self.pricing, reference)
                self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_PARTIAL)
                self.assert_no_price(reference)
                self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVED_UNPUBLISHED)
                view = self.workflow.customer_view(self.owner, reference)
                self.assertEqual(view.state, CustomerState.PUBLISHED)
                page_text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(view.pdf)).pages)
                self.assertIn(title, page_text)
                self.assertIn(amount, page_text)
                self.assertIn(reference, page_text)
                self.assertEqual("ACCEPT BY" in page_text, deadline)
                self.assertEqual("Non-binding estimate for your budget planning." in page_text, not deadline)
                self.assertNotIn("buy", page_text.lower())
                self.assertNotIn("margin_amount", page_text)
                self.assertNotIn("MODEL-RULES-3", page_text)
                snapshot = self.workflow.pricing_document(self.pricing, reference)
                audit = json.loads(snapshot)
                self.assertEqual(audit["identity"]["intention_id"], intention.id)
                self.assertEqual(audit["reference"], reference)
                self.assertIn("margin_amount", audit["calculation"])
                self.assertEqual(self.proof(reference), {
                    ArtifactKind.CUSTOMER_PDF: digest(view.pdf),
                    ArtifactKind.PRICING_SNAPSHOT: digest(snapshot),
                })
                self.assertEqual(self.sole_case(reference).key.price_kind, audit["calculation"]["kind"])

    def test_a02_lost_final_ack_empty_unconfirmed_read_then_restart_stays_single(self):
        reference, _ = self.submit()
        self.workflow.archive_step(reference)
        self.workflow.archive_step(reference)
        self.archive.fail_next_write("lost_ack", unconfirmed_reads=1)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_UNKNOWN)
        initial_writes = self.archive.write_calls
        self.workflow = self.restart()
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_UNKNOWN)
        self.assert_no_price(reference)
        self.assertEqual(self.archive.write_calls, initial_writes)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVED_UNPUBLISHED)
        self.assertEqual(self.workflow.customer_view(self.owner, reference).state, CustomerState.PUBLISHED)
        self.assertEqual(self.archive.write_calls, initial_writes)
        self.assertEqual(len(self.archive.write_calls), 3)
        self.assertEqual(len(self.proof(reference)), 2)
        self.assertTrue(self.workflow.timing(self.pricing, reference).technical_outage)

    def test_a02_confirmed_partial_case_adds_only_missing_artifact(self):
        reference, _ = self.submit(BUDGET)
        self.workflow.archive_step(reference)
        self.workflow.archive_step(reference)
        initial_case = self.sole_case(reference)
        self.assertEqual([doc.kind for doc in initial_case.artifacts], [ArtifactKind.CUSTOMER_PDF])
        frozen_pdf = initial_case.artifacts[0].content
        self.workflow = self.restart()
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_PARTIAL)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVED_UNPUBLISHED)
        self.assertEqual(self.workflow.customer_view(self.owner, reference).pdf, frozen_pdf)
        self.assertEqual([call[2] for call in self.archive.write_calls], [
            None, ArtifactKind.CUSTOMER_PDF, ArtifactKind.PRICING_SNAPSHOT,
        ])

    def test_a02_foreign_hash_requires_review_and_stops_writes(self):
        reference, _ = self.submit()
        self.workflow.archive_step(reference)
        self.archive.put_artifact(reference, ArchivedArtifact(ArtifactKind.CUSTOMER_PDF, b"other file"))
        attempts = self.archive.write_calls
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.HASH_MISMATCH_HALT)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.HASH_MISMATCH_HALT)
        self.assert_no_price(reference, CustomerState.REVIEW_REQUIRED)
        self.assertEqual(self.archive.write_calls, attempts)
        self.assert_withheld_pricing(reference)

    def test_a02_wrong_internal_snapshot_hash_also_stops_publication(self):
        reference, _ = self.submit()
        self.workflow.archive_step(reference)
        self.workflow.archive_step(reference)
        self.archive.put_artifact(reference, ArchivedArtifact(ArtifactKind.PRICING_SNAPSHOT, b"wrong source"))
        attempts = self.archive.write_calls
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.HASH_MISMATCH_HALT)
        self.assert_no_price(reference, CustomerState.REVIEW_REQUIRED)
        self.assertEqual(self.archive.write_calls, attempts)

    def test_a02_duplicate_reference_requires_review(self):
        reference, _ = self.submit()
        self.workflow.archive_step(reference)
        self.archive.create(self.sole_case(reference).key)
        attempts = self.archive.write_calls
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.REVIEW_REQUIRED)
        self.assert_no_price(reference, CustomerState.REVIEW_REQUIRED)
        self.assertEqual(self.archive.write_calls, attempts)

    def test_a02_duplicate_document_requires_review_even_if_hashes_match(self):
        reference, _ = self.submit()
        self.workflow.archive_step(reference)
        self.workflow.archive_step(reference)
        self.archive.put_artifact(reference, self.sole_case(reference).artifacts[0])
        attempts = self.archive.write_calls
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.REVIEW_REQUIRED)
        self.assertEqual(self.archive.write_calls, attempts)

    def test_a02_failed_first_create_retries_only_after_confirmed_absence(self):
        reference, _ = self.submit()
        self.archive.fail_next_write("before_write", unconfirmed_reads=1)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_UNKNOWN)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_UNKNOWN)
        self.assertEqual(len(self.archive.write_calls), 1)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.CALCULATED_LOCAL)
        self.finish_archive(reference)
        self.assertEqual(len(self.sole_case(reference).artifacts), 2)
        self.assertEqual([op for op, _, _ in self.archive.write_calls], [
            "create", "create", "put_artifact", "put_artifact",
        ])

    def test_a02_crash_after_write_and_before_local_transition_does_not_repeat_create(self):
        reference, _ = self.submit()
        self.archive.fail_next_write("worker_crash", unconfirmed_reads=1)
        with self.assertRaisesRegex(RuntimeError, "restart"):
            self.workflow.archive_step(reference)
        restarted = self.restart()
        self.assertEqual(restarted.pending_references(), (reference,))
        self.assertEqual(restarted.archive_step(reference), ArchiveState.ARCHIVE_UNKNOWN)
        self.assertEqual(len(self.archive.write_calls), 1)
        self.finish_archive(reference, restarted)
        self.assertEqual(restarted.pending_references(), ())
        self.assertEqual(len(self.archive.write_calls), 3)

    def test_a03_same_intention_and_normalized_input_share_edition(self):
        reference, intention = self.submit()
        explicit_end = QuoteRequest(product=FIRM.product, pickup=FIRM.pickup, service_end=FIRM.pickup, units=FIRM.units)
        self.assertEqual(self.workflow.submit(self.owner, intention.id, "attempt-1", FIRM), reference)
        self.assertEqual(self.workflow.submit(self.owner, intention.id, "attempt-2", explicit_end), reference)
        self.finish_archive(reference)
        self.assertEqual(len(self.archive.write_calls), 3)
        self.workflow = self.restart()
        self.assertEqual(self.workflow.submit(self.owner, intention.id, "attempt-2", explicit_end), reference)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVED_UNPUBLISHED)
        self.assertEqual(len(self.archive.write_calls), 3)

    def test_a03_changed_hash_and_cross_family_attempt_are_conflicts_before_write(self):
        _, intention = self.submit()
        changed = QuoteRequest(product=FIRM.product, pickup=FIRM.pickup, units=3)
        for attempt in ("attempt-1", "attempt-2"):
            with self.subTest(attempt=attempt), self.assertRaises(QuoteConflict):
                self.workflow.submit(self.owner, intention.id, attempt, changed)
        other = self.workflow.start_quote(self.owner)
        with self.assertRaises(QuoteConflict):
            self.workflow.submit(self.owner, other.id, "attempt-1", FIRM)
        self.assertEqual(self.archive.write_calls, ())

    def test_a03_reoffer_same_input_keeps_previous_bytes_and_deadline(self):
        old_reference, old_intention = self.submit()
        self.finish_archive(old_reference)
        old_view = self.workflow.customer_view(self.owner, old_reference)
        old_audit = self.workflow.pricing_document(self.pricing, old_reference)
        old_hashes = self.proof(old_reference)
        old = json.loads(old_audit)
        self.now += timedelta(minutes=7)
        reoffer = self.workflow.start_reoffer(self.owner, old_reference)
        new_reference = self.workflow.submit(self.owner, reoffer.id, "explicit-reoffer", FIRM)
        self.finish_archive(new_reference)
        self.assertEqual(self.workflow.customer_view(self.owner, new_reference).state, CustomerState.PUBLISHED)
        new = json.loads(self.workflow.pricing_document(self.pricing, new_reference))
        self.assertNotEqual(new_reference, old_reference)
        self.assertNotEqual(reoffer.id, old_intention.id)
        self.assertEqual(new["identity"]["intention_origin"], "reoffer")
        self.assertEqual(old["identity"]["input_sha256"], new["identity"]["input_sha256"])
        self.assertEqual(old["identity"]["family_id"], new["identity"]["family_id"])
        self.assertEqual((old["version"], new["version"]), (1, 2))
        self.assertNotEqual(old["calculation"]["accept_by"], new["calculation"]["accept_by"])
        self.assertEqual(self.workflow.customer_view(self.owner, old_reference).pdf, old_view.pdf)
        self.assertEqual(self.workflow.pricing_document(self.pricing, old_reference), old_audit)
        self.assertEqual(self.proof(old_reference), old_hashes)

    def test_a03_parallel_workers_share_the_journal_and_do_not_duplicate_writes(self):
        intention = self.workflow.start_quote(self.owner)
        other_worker = self.restart()
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.workflow.submit, self.owner, intention.id, "attempt-first", FIRM)
            second = pool.submit(other_worker.submit, self.owner, intention.id, "attempt-second", FIRM)
            reference = first.result()
            self.assertEqual(second.result(), reference)
            units = [pool.submit(worker.archive_step, reference)
                     for worker in (self.workflow, other_worker, self.workflow, other_worker)]
            for result in units:
                result.result()
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVED_UNPUBLISHED)
        self.assertEqual(len(self.archive.write_calls), 3)
        self.assertEqual(len(self.sole_case(reference).artifacts), 2)

    def test_a04_expiry_during_unknown_archive_hides_price_and_allows_reoffer(self):
        reference, old_intention = self.submit()
        self.archive.fail_next_write("lost_ack", unconfirmed_reads=1)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.ARCHIVE_UNKNOWN)
        self.now += timedelta(hours=48)
        self.assert_no_price(reference, CustomerState.EXPIRED_REQUOTE)
        self.assertFalse(self.workflow.timing(self.pricing, reference).met_target)
        self.finish_archive(reference)
        self.assert_no_price(reference, CustomerState.EXPIRED_REQUOTE)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.EXPIRED_REQUOTE)
        snapshot = json.loads(self.workflow.pricing_document(self.pricing, reference))
        self.assertEqual(snapshot["calculation"]["accept_by"], self.now.isoformat())
        reoffer = self.workflow.start_reoffer(self.owner, reference)
        self.assertEqual(reoffer.family_id, old_intention.family_id)
        self.assertNotEqual(reoffer.id, old_intention.id)

    def test_a05_customer_and_pricing_access_are_scoped(self):
        reference, intention = self.submit()
        self.finish_archive(reference)
        foreign = Scope("MODEL-BETA", ALPHA.business_area)
        other_department = Scope(ALPHA.organization, "MODEL-OTHER")
        for scope in (foreign, other_department):
            customer = VerifiedActor(scope, "customer")
            pricing = VerifiedActor(scope, "pricing")
            with self.subTest(scope=scope):
                with self.assertRaises(QuoteNotFound):
                    self.workflow.customer_view(customer, reference)
                with self.assertRaises(QuoteNotFound):
                    self.workflow.pricing_document(pricing, reference)
                with self.assertRaises(QuoteNotFound):
                    self.workflow.start_reoffer(customer, reference)
                with self.assertRaises(QuoteNotFound):
                    self.workflow.submit(customer, intention.id, "foreign-attempt", FIRM)
        with self.assertRaises(PermissionError):
            self.workflow.pricing_document(self.owner, reference)
        with self.assertRaises(PermissionError):
            self.workflow.customer_view(self.pricing, reference)
        self.assertEqual(self.workflow.customer_view(self.owner, reference).state, CustomerState.PUBLISHED)

    def test_k02_eleven_second_readback_misses_target_even_with_early_price(self):
        reference, intention = self.submit()
        self.workflow.archive_step(reference)
        self.workflow.archive_step(reference)
        self.archive.fail_next_write("lost_ack", unconfirmed_reads=1)
        self.workflow.archive_step(reference)
        self.now += timedelta(seconds=9)
        self.assertIsNone(self.workflow.timing(self.pricing, reference).met_target)
        self.assert_no_price(reference)
        self.now += timedelta(seconds=2)
        self.assertEqual(self.workflow.submit(self.owner, intention.id, "retry", FIRM), reference)
        self.finish_archive(reference)
        self.assertEqual(self.workflow.customer_view(self.owner, reference).state, CustomerState.PUBLISHED)
        timing = self.workflow.timing(self.pricing, reference)
        self.assertEqual(timing.elapsed_ms, 11000)
        self.assertFalse(timing.met_target)
        self.assertTrue(timing.technical_outage)
        self.now += timedelta(seconds=8)
        self.workflow.customer_view(self.owner, reference)
        self.assertEqual(self.workflow.timing(self.pricing, reference), timing)

    def test_k02_ten_second_boundary_is_inclusive_without_ms_truncation(self):
        for index, microseconds in enumerate((0, 1)):
            with self.subTest(microseconds=microseconds):
                reference, _ = self.submit(attempt_id=f"boundary-{index}")
                self.finish_archive(reference)
                self.now += timedelta(seconds=10, microseconds=microseconds)
                self.workflow.customer_view(self.owner, reference)
                self.assertEqual(self.workflow.timing(self.pricing, reference).met_target, microseconds == 0)

    def test_unavailable_price_stays_local_and_outside_eligible_timing(self):
        reference, intention = self.submit(UNAVAILABLE)
        self.assertEqual(self.workflow.archive_step(reference), ArchiveState.UNAVAILABLE)
        self.assert_no_price(reference, CustomerState.UNAVAILABLE)
        self.assertEqual(self.workflow.submit(self.owner, intention.id, "retry", UNAVAILABLE), reference)
        self.assertEqual(self.archive.write_calls, ())
        with self.assertRaises(QuoteConflict):
            self.workflow.timing(self.pricing, reference)

    def test_eq07_customer_can_request_a_separate_port_to_port_quote(self):
        door = UNAVAILABLE.model_copy(update={"units": 2})
        original, intention = self.submit(door)
        self.assertEqual(self.workflow.archive_step(original), ArchiveState.UNAVAILABLE)
        customer_view = self.workflow.customer_view(self.owner, original)
        self.assertEqual(customer_view.reference, original)
        self.assertEqual(customer_view.state, CustomerState.UNAVAILABLE)
        self.assertIsNone(customer_view.pdf)
        fields = asdict(customer_view.coverage)
        self.assertEqual(set(fields), {"summary", "alternative_product", "alternative_scope"})
        self.assertIn("destination delivery rate", fields["summary"])
        self.assertIn("door to door", fields["summary"])
        self.assertIn("explicit new request", fields["summary"])
        self.assertEqual(fields["alternative_product"], "HAM-HOU-FCL-PORT")
        self.assertEqual(fields["alternative_scope"], "FCL 40HC · port to port")
        self.assert_withheld_pricing(original)
        for scope in (Scope("MODEL-BETA", ALPHA.business_area), Scope(ALPHA.organization, "MODEL-OTHER")):
            with self.subTest(scope=scope), self.assertRaises(QuoteNotFound):
                self.workflow.customer_view(VerifiedActor(scope, "customer"), original)
        self.assertEqual(self.archive.write_calls, ())

        with self.assertRaises(QuoteConflict):
            self.workflow.submit(self.owner, intention.id, "same-intention-new-scope", FIRM)
        separate, alternate_intention = self.submit(FIRM, "explicit-port-to-port")
        self.assertNotEqual(alternate_intention.family_id, intention.family_id)
        self.assertNotEqual(separate, original)
        self.assert_no_price(separate)
        self.assertEqual(self.archive.write_calls, ())
        self.finish_archive(separate)
        chosen = self.workflow.customer_view(self.owner, separate)
        self.assertEqual(chosen.state, CustomerState.PUBLISHED)
        self.assertIsNotNone(chosen.pdf)
        self.assertIsNone(chosen.coverage)
        self.assertEqual(self.workflow.customer_view(self.owner, original), customer_view)
        self.assertEqual(self.archive.read(original).matches, ())

    def test_eq07_unavailable_door_quote_without_viable_alternative(self):
        door = UNAVAILABLE.model_copy(update={"pickup": date(2027, 2, 1), "units": 2})
        reference, _ = self.submit(door)
        view = self.workflow.customer_view(self.owner, reference)
        self.assertEqual(view.state, CustomerState.UNAVAILABLE)
        self.assertIsNone(view.pdf)
        self.assertIn("door to door", view.coverage.summary)
        self.assertNotIn("explicit new request", view.coverage.summary)
        self.assertIsNone(view.coverage.alternative_product)
        self.assertIsNone(view.coverage.alternative_scope)
        self.assertEqual(self.archive.write_calls, ())

    def test_eq07_coverage_stays_with_the_saved_decision_after_catalog_change(self):
        reference, _ = self.submit(UNAVAILABLE)
        original = self.workflow.customer_view(self.owner, reference)
        changed_catalog = self.catalog.model_copy(update={"revision": "MODEL-CATALOG-NEW", "products": {}})
        self.catalog = changed_catalog
        reopened = self.restart().customer_view(self.owner, reference)
        self.assertIsNotNone(reopened.coverage)
        self.assertEqual(reopened, original)

    def test_eq07_legacy_unavailable_snapshot_uses_only_matching_catalog(self):
        reference, _ = self.submit(UNAVAILABLE)
        with self.workflow.journal.transaction() as db:
            row = db.execute("SELECT pricing_snapshot FROM edition WHERE reference = ?", (reference,)).fetchone()
            old_snapshot = json.loads(row["pricing_snapshot"])
            old_snapshot.pop("customer_coverage", None)
            content = canonical_json(old_snapshot)
            db.execute(
                "UPDATE edition SET pricing_snapshot = ?, pricing_snapshot_sha256 = ? WHERE reference = ?",
                (content, digest(content), reference),
            )
        matched = self.restart().customer_view(self.owner, reference)
        self.assertIn("destination delivery rate", matched.coverage.summary)
        self.assertEqual(matched.coverage.alternative_product, "HAM-HOU-FCL-PORT")
        self.catalog = self.catalog.model_copy(update={"revision": "MODEL-CATALOG-NEW"})
        unmatched = self.restart().customer_view(self.owner, reference)
        self.assertEqual(unmatched.state, CustomerState.UNAVAILABLE)
        self.assertIsNone(unmatched.pdf)
        self.assertIsNone(unmatched.coverage.alternative_product)
        self.assertIsNone(unmatched.coverage.alternative_scope)
        self.assertEqual(self.archive.write_calls, ())


    def test_w02_guest_scope_prices_on_the_standard_tariff_only(self):
        guest = VerifiedActor(GUEST, "customer")
        intention = self.workflow.start_quote(guest)
        reference = self.workflow.submit(guest, intention.id, "guest-attempt-1", FIRM)
        self.finish_archive(reference)
        view = self.workflow.customer_view(guest, reference)
        self.assertEqual(view.state, CustomerState.PUBLISHED)
        snapshot = json.loads(self.workflow.pricing_document(VerifiedActor(GUEST, "pricing"), reference))
        self.assertEqual(snapshot["calculation"]["amount"], 447000)
        self.assertNotIn("SEA-A-1", json.dumps(snapshot))
        text = "".join(page.extract_text() for page in PdfReader(BytesIO(view.pdf)).pages)
        self.assertIn("Guest inquiry, standard tariff", text)
        self.assertNotIn("GUEST-0A1B2C3D4E5F", text)
        owner_reference, _ = self.submit()
        self.finish_archive(owner_reference)
        owner_snapshot = json.loads(self.workflow.pricing_document(self.pricing, owner_reference))
        self.assertEqual(owner_snapshot["calculation"]["amount"], 437000)
        for outsider, target in ((VerifiedActor(OTHER_GUEST, "customer"), reference), (guest, owner_reference)):
            with self.subTest(outsider=outsider.scope.organization), self.assertRaises(QuoteNotFound):
                self.workflow.customer_view(outsider, target)

    def test_customer_view_carries_customer_fields_only(self):
        reference, _ = self.submit()
        self.finish_archive(reference)
        view = self.workflow.customer_view(self.owner, reference)
        self.assertEqual(view.version, 1)
        self.assertEqual(view.request, {"product": "HAM-HOU-FCL-PORT", "pickup": "2026-12-15",
                                        "service_end": "2026-12-15", "units": 2})
        self.assertEqual((view.terms["kind"], view.terms["amount"], view.terms["currency"]), ("firm", 437000, "USD"))
        self.assertFalse({"lines", "margin_amount", "margin_rule_id", "source_ids", "rate_issues"} & set(view.terms))


    def test_w02_malformed_guest_scope_is_refused(self):
        for code in ("GUEST-0a1b2c3d4e5f", "GUEST-123", "MODEL-GAMMA"):
            with self.subTest(code=code), self.assertRaises(PermissionError):
                self.workflow.start_quote(VerifiedActor(Scope(code, "MODEL-KINWARD-TEST"), "customer"))

