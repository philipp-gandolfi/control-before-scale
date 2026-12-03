"""Durable versioning, read-back and customer release for the offline model."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
import json
import sqlite3
from uuid import uuid4

from model.catalog import Catalog, is_guest
from model.pricing import CUSTOMER_FIELDS, QuoteRequest, calculate

from .archive import ArchiveOutcomeUnknown, ArchivedArtifact, QuoteArchive
from .documents import canonical_json, customer_pdf, digest, pricing_snapshot
from .journal import QuoteJournal
from .records import (
    ArchiveState, ArtifactKind, CustomerCoverage, CustomerState, CustomerTiming, CustomerView,
    Intention, QuoteConflict, QuoteKey, QuoteNotFound, Scope, VerifiedActor,
    normalized_input,
)


NO_PRICE_SUMMARY = "No price can be issued for the requested scope."
PENDING = frozenset({
    ArchiveState.CALCULATED_LOCAL, ArchiveState.ARCHIVE_UNKNOWN, ArchiveState.ARCHIVE_PARTIAL,
})
ATTACHMENTS = {
    ArtifactKind.CUSTOMER_PDF: ("customer_pdf", "customer_pdf_sha256"),
    ArtifactKind.PRICING_SNAPSHOT: ("pricing_snapshot", "pricing_snapshot_sha256"),
}
SELECT_EDITION = """
SELECT e.*, f.organization, f.business_area
FROM edition AS e JOIN family AS f ON f.id = e.family_id
"""
SELECT_INTENTION = """
SELECT i.*, f.organization, f.business_area
FROM intention AS i JOIN family AS f ON f.id = i.family_id
"""


class QuoteWorkflow:
    def __init__(
        self, journal: QuoteJournal, archive: QuoteArchive, catalog: Catalog,
        clock: Callable[[], datetime],
    ):
        self.journal = journal
        self.archive = archive
        self.catalog = catalog
        self.clock = clock

    def start_quote(self, actor: VerifiedActor) -> Intention:
        with self.journal.transaction() as db:
            return self.start_quote_in(db, actor)

    def start_quote_in(self, db: sqlite3.Connection, actor: VerifiedActor) -> Intention:
        """Write a new family and intention inside the caller's transaction.

        A caller that keeps its own records in the same database (the quote door with its
        Idempotency-Key) can then store the key and the intention in one step (GB-EQ09-01).
        """
        self._require_role(actor, "customer")
        self._check_organization(actor.scope)
        intention = Intention(uuid4().hex, uuid4().hex, "initial_quote")
        db.execute(
            "INSERT INTO family (id, organization, business_area) VALUES (?, ?, ?)",
            (intention.family_id, *actor.scope.parameters()),
        )
        self._insert_intention(db, intention)
        return intention

    def start_reoffer(self, actor: VerifiedActor, source_reference: str) -> Intention:
        with self.journal.transaction() as db:
            return self.start_reoffer_in(db, actor, source_reference)

    def start_reoffer_in(self, db: sqlite3.Connection, actor: VerifiedActor, source_reference: str) -> Intention:
        """Write a reoffer intention inside the caller's transaction; see start_quote_in."""
        self._require_role(actor, "customer")
        self._check_organization(actor.scope)
        previous = self._edition(db, source_reference, actor.scope)
        state = previous["state"]
        if state not in {ArchiveState.PUBLISHED, ArchiveState.EXPIRED_REQUOTE, ArchiveState.UNAVAILABLE}:
            can_requote = (
                state in (PENDING | {ArchiveState.ARCHIVED_UNPUBLISHED})
                and self._expired(previous, self._now())
            )
            if not can_requote:
                raise QuoteConflict("The original edition is still being processed")
        intention = Intention(uuid4().hex, previous["family_id"], "reoffer")
        self._insert_intention(db, intention, source_reference)
        return intention

    def submit(
        self, actor: VerifiedActor, intention_id: str, attempt_id: str, request: QuoteRequest,
    ) -> str:
        self._require_role(actor, "customer")
        self._check_organization(actor.scope)
        if not attempt_id.strip() or len(attempt_id) > 128:
            raise ValueError("An attempt reference must have 1 to 128 characters")
        submitted_at = self._now()
        payload = normalized_input(request)
        input_hash = digest(canonical_json(payload))
        with self.journal.transaction() as db:
            intention_row = db.execute(
                SELECT_INTENTION + " WHERE i.id = ? AND f.organization = ? AND f.business_area = ?",
                (intention_id, *actor.scope.parameters()),
            ).fetchone()
            if intention_row is None:
                raise QuoteNotFound("Inquiry not found")
            intention = Intention(intention_id, intention_row["family_id"], intention_row["origin"])
            prior_attempt = db.execute(
                """
                SELECT e.reference, e.intention_id, e.input_sha256
                FROM attempt AS a JOIN edition AS e ON e.reference = a.reference
                WHERE a.organization = ? AND a.business_area = ? AND a.id = ?
                """,
                (*actor.scope.parameters(), attempt_id),
            ).fetchone()
            if prior_attempt is not None:
                if prior_attempt["intention_id"] != intention.id or prior_attempt["input_sha256"] != input_hash:
                    raise QuoteConflict("This attempt is already bound to another quote intention or input")
                return prior_attempt["reference"]

            prior_edition = db.execute(
                "SELECT reference, input_sha256 FROM edition WHERE intention_id = ?", (intention.id,),
            ).fetchone()
            if prior_edition is None:
                reference = self._freeze_edition(
                    db, actor.scope, intention, attempt_id, request, payload, input_hash, submitted_at,
                )
            else:
                if prior_edition["input_sha256"] != input_hash:
                    raise QuoteConflict("Changed inputs need a new quote intention")
                reference = prior_edition["reference"]
            db.execute(
                "INSERT INTO attempt (organization, business_area, id, reference) VALUES (?, ?, ?, ?)",
                (*actor.scope.parameters(), attempt_id, reference),
            )
        return reference

    def pending_references(self) -> tuple[str, ...]:
        with self.journal.transaction() as db:
            pending = db.execute(
                """
                SELECT reference FROM edition WHERE state IN (?, ?, ?)
                ORDER BY submitted_at, reference
                """,
                tuple(sorted(PENDING)),
            )
            return tuple(row["reference"] for row in pending)

    def archive_step(self, reference: str) -> ArchiveState:
        # The frozen edition and pending state were committed by submit.
        # This lock serializes workers in the local SQLite simulation.
        with self.journal.transaction() as db:
            row = self._edition(db, reference)
            state = ArchiveState(row["state"])
            if state not in PENDING:
                return state

            local = {}
            for kind, (content_field, hash_field) in ATTACHMENTS.items():
                content = row[content_field]
                if content is None or digest(content) != row[hash_field]:
                    return self._set_state(db, reference, ArchiveState.HASH_MISMATCH_HALT)
                local[kind] = content

            try:
                found = self.archive.read(reference)
                if not found.confirmed:
                    return self._set_state(db, reference, ArchiveState.ARCHIVE_UNKNOWN, outage=True)

                key = self._key(row)
                if not found.matches:
                    self.archive.create(key)
                    return self._set_state(db, reference, ArchiveState.CALCULATED_LOCAL)

                if len(found.matches) != 1 or found.matches[0].key != key:
                    return self._set_state(db, reference, ArchiveState.REVIEW_REQUIRED)
                present: set[ArtifactKind] = set()
                for artifact in found.matches[0].artifacts:
                    if artifact.kind not in local or artifact.kind in present:
                        return self._set_state(db, reference, ArchiveState.REVIEW_REQUIRED)
                    if digest(artifact.content) != digest(local[artifact.kind]):
                        return self._set_state(db, reference, ArchiveState.HASH_MISMATCH_HALT)
                    present.add(artifact.kind)

                for kind, content in local.items():
                    if kind not in present:
                        self.archive.put_artifact(reference, ArchivedArtifact(kind, content))
                        return self._set_state(db, reference, ArchiveState.ARCHIVE_PARTIAL)
            except ArchiveOutcomeUnknown:
                return self._set_state(db, reference, ArchiveState.ARCHIVE_UNKNOWN, outage=True)

            db.execute(
                "UPDATE edition SET state = ?, archived_at = ? WHERE reference = ?",
                (ArchiveState.ARCHIVED_UNPUBLISHED, self._now().isoformat(), reference),
            )
            return ArchiveState.ARCHIVED_UNPUBLISHED

    def customer_view(self, actor: VerifiedActor, reference: str) -> CustomerView:
        self._require_role(actor, "customer")
        with self.journal.transaction() as db:
            row = self._edition(db, reference, actor.scope)
            state = ArchiveState(row["state"])
            fields = self._customer_fields(row)
            if state == ArchiveState.UNAVAILABLE:
                return CustomerView(
                    reference, CustomerState.UNAVAILABLE, coverage=self._saved_coverage(row),
                    request=fields["request"], version=fields["version"],
                )
            if state == ArchiveState.EXPIRED_REQUOTE:
                return CustomerView(
                    reference, CustomerState.EXPIRED_REQUOTE, request=fields["request"], version=fields["version"],
                )
            if state in {ArchiveState.REVIEW_REQUIRED, ArchiveState.HASH_MISMATCH_HALT}:
                return CustomerView(reference, CustomerState.REVIEW_REQUIRED)

            now = self._now()
            if self._expired(row, now):
                if state == ArchiveState.ARCHIVED_UNPUBLISHED:
                    self._set_state(db, reference, ArchiveState.EXPIRED_REQUOTE)
                return CustomerView(
                    reference, CustomerState.EXPIRED_REQUOTE, request=fields["request"], version=fields["version"],
                )
            if state in PENDING:
                return CustomerView(reference, CustomerState.PROCESSING)

            pdf = row["customer_pdf"]
            if pdf is None or digest(pdf) != row["customer_pdf_sha256"] or fields["terms"] is None:
                self._set_state(db, reference, ArchiveState.HASH_MISMATCH_HALT)
                return CustomerView(reference, CustomerState.REVIEW_REQUIRED)
            if state == ArchiveState.ARCHIVED_UNPUBLISHED:
                db.execute(
                    "UPDATE edition SET state = ?, published_at = ? WHERE reference = ?",
                    (ArchiveState.PUBLISHED, now.isoformat(), reference),
                )
            return CustomerView(
                reference, CustomerState.PUBLISHED, pdf, terms=fields["terms"],
                request=fields["request"], version=fields["version"],
            )

    def pricing_document(self, actor: VerifiedActor, reference: str) -> bytes:
        self._require_role(actor, "pricing")
        with self.journal.transaction() as db:
            row = self._edition(db, reference, actor.scope)
            content = row["pricing_snapshot"]
            if row["archived_at"] is None or digest(content) != row["pricing_snapshot_sha256"]:
                raise QuoteNotFound("Calculation record not available")
            return content

    def timing(self, actor: VerifiedActor, reference: str) -> CustomerTiming:
        self._require_role(actor, "pricing")
        with self.journal.transaction() as db:
            row = self._edition(db, reference, actor.scope)
            if row["kind"] == "unavailable":
                raise QuoteConflict("This inquiry is not eligible for the price-delivery measurement")
            published_at = row["published_at"]
            observed_at = datetime.fromisoformat(published_at) if published_at else self._now()
            elapsed = observed_at - datetime.fromisoformat(row["submitted_at"])
            target = timedelta(seconds=10)
            if published_at:
                met_target = elapsed <= target
            elif (
                elapsed > target
                or self._expired(row, observed_at)
                or row["state"] in {ArchiveState.HASH_MISMATCH_HALT, ArchiveState.REVIEW_REQUIRED}
            ):
                met_target = False
            else:
                met_target = None
            return CustomerTiming(elapsed.total_seconds() * 1000, met_target, bool(row["technical_outage"]))

    def _freeze_edition(
        self, db: sqlite3.Connection, scope: Scope, intention: Intention, attempt: str,
        request: QuoteRequest, payload: dict, input_hash: str, submitted_at: datetime,
    ) -> str:
        tariff = None if is_guest(scope.organization) else scope.organization
        price = calculate(self.catalog, tariff, request, submitted_at)
        version = db.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM edition WHERE family_id = ?", (intention.family_id,),
        ).fetchone()[0]
        key = QuoteKey(f"EQ-{uuid4().hex.upper()}", scope, intention.family_id, version, price.kind)
        calculated = submitted_at.isoformat()
        coverage = None
        pdf = None
        if price.kind == "unavailable":
            coverage = self._coverage_for(request.product, price.reason, price.alternative_product)
        else:
            pdf = customer_pdf(key, payload, price.customer_terms())
        snapshot = pricing_snapshot(
            key, intention, attempt, input_hash, payload, price, calculated, self.catalog.revision, coverage=coverage,
        )
        state = ArchiveState.CALCULATED_LOCAL if pdf is not None else ArchiveState.UNAVAILABLE
        db.execute(
            """
            INSERT INTO edition (reference, intention_id, family_id, version, input_sha256,
                submitted_at, kind, accept_by, state, customer_pdf, customer_pdf_sha256,
                pricing_snapshot, pricing_snapshot_sha256)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (key.reference, intention.id, intention.family_id, version, input_hash, calculated,
             price.kind, price.accept_by, state, pdf, digest(pdf) if pdf is not None else None,
             snapshot, digest(snapshot)),
        )
        return key.reference

    @staticmethod
    def _customer_fields(row: sqlite3.Row) -> dict:
        content = row["pricing_snapshot"]
        if digest(content) != row["pricing_snapshot_sha256"]:
            return {"terms": None, "request": None, "version": row["version"]}
        snapshot = json.loads(content)
        calculation = snapshot["calculation"]
        return {
            "terms": {field: calculation[field] for field in CUSTOMER_FIELDS},
            "request": snapshot["request"], "version": row["version"],
        }

    def _saved_coverage(self, row: sqlite3.Row) -> CustomerCoverage:
        content = row["pricing_snapshot"]
        if digest(content) != row["pricing_snapshot_sha256"]:
            return CustomerCoverage(NO_PRICE_SUMMARY)
        snapshot = json.loads(content)
        stored = snapshot.get("customer_coverage")
        if stored is not None:
            return CustomerCoverage(stored["summary"], stored["alternative_product"], stored["alternative_scope"])

        # Older snapshots only recorded the decision and the catalog revision.
        if snapshot["catalog_revision"] != self.catalog.revision:
            return CustomerCoverage(NO_PRICE_SUMMARY)
        calculation = snapshot["calculation"]
        return self._coverage_for(
            snapshot["request"]["product"], calculation["reason"], calculation["alternative_product"],
        )

    def _coverage_for(self, product: str, reason: str, alternative_product: str | None) -> CustomerCoverage:
        summary = NO_PRICE_SUMMARY
        if reason == "COVERAGE_GAP_ONCARRIAGE":
            summary = "The requested scope has no approved destination delivery rate."
        original = self.catalog.products.get(product)
        if original is not None:
            summary += f" Requested scope: {original.scope}."
        if alternative_product is None:
            return CustomerCoverage(summary)
        alternate = self.catalog.products.get(alternative_product)
        if alternate is None:
            return CustomerCoverage(summary)
        summary += (
            " The alternative is priced only after an explicit new request, its own calculation "
            "and a confirmed archive record."
        )
        return CustomerCoverage(summary, alternative_product, alternate.scope)

    @staticmethod
    def _insert_intention(db: sqlite3.Connection, intention: Intention, source_reference: str | None = None) -> None:
        db.execute(
            "INSERT INTO intention (id, family_id, origin, source_reference) VALUES (?, ?, ?, ?)",
            (intention.id, intention.family_id, intention.origin, source_reference),
        )

    @staticmethod
    def _edition(db: sqlite3.Connection, reference: str, scope: Scope | None = None) -> sqlite3.Row:
        if scope is None:
            row = db.execute(SELECT_EDITION + " WHERE e.reference = ?", (reference,)).fetchone()
        else:
            row = db.execute(
                SELECT_EDITION + " WHERE e.reference = ? AND f.organization = ? AND f.business_area = ?",
                (reference, *scope.parameters()),
            ).fetchone()
        if row is None:
            raise QuoteNotFound("Quote not found")
        return row

    @staticmethod
    def _set_state(
        db: sqlite3.Connection, reference: str, state: ArchiveState, *, outage: bool = False,
    ) -> ArchiveState:
        db.execute(
            "UPDATE edition SET state = ?, technical_outage = MAX(technical_outage, ?) WHERE reference = ?",
            (state, int(outage), reference),
        )
        return state

    @staticmethod
    def _key(row: sqlite3.Row) -> QuoteKey:
        return QuoteKey(
            row["reference"], Scope(row["organization"], row["business_area"]),
            row["family_id"], row["version"], row["kind"],
        )

    @staticmethod
    def _expired(row: sqlite3.Row, now: datetime) -> bool:
        return row["accept_by"] is not None and now >= datetime.fromisoformat(row["accept_by"])

    @staticmethod
    def _require_role(actor: VerifiedActor, role: str) -> None:
        if actor.role != role:
            raise PermissionError("This function is not permitted for this role")

    def _check_organization(self, scope: Scope) -> None:
        if scope.organization not in self.catalog.organizations and not is_guest(scope.organization):
            raise PermissionError("This organization is not authorized in the model")

    def _now(self) -> datetime:
        now = self.clock()
        if now.utcoffset() is None:
            raise ValueError("Timing needs a time zone")
        return now.astimezone(UTC)
