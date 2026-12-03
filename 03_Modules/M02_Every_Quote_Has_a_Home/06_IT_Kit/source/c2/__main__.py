"""Run the two synthetic B-A0 cases and export their files and evidence.

With --as-of the model clock, both requests and every date in the synthetic
catalog move by the same number of days. Prices and decisions stay the same;
only the dates change, so the cases are valid on the day of a tenant test.
"""

import argparse
from datetime import date, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from model.catalog import Catalog, load_catalog, shifted_catalog
from model.pricing import MODEL_NOW, QuoteRequest

from .archive import SimulatedArchive
from .documents import digest
from .journal import QuoteJournal
from .records import ArchiveState, ArtifactKind, CustomerState, Scope, VerifiedActor
from .workflow import QuoteWorkflow


def make_example(
    output: Path, label: str, request: QuoteRequest, delay: int, lose_ack: bool,
    start: datetime = MODEL_NOW, catalog: Catalog | None = None,
) -> dict:
    now = start
    catalog = catalog or load_catalog()
    scope = Scope("MODEL-ALPHA", "MODEL-KINWARD-TEST")
    customer = VerifiedActor(scope, "customer")
    pricing = VerifiedActor(scope, "pricing")
    archive = SimulatedArchive()
    with TemporaryDirectory() as scratch:
        journal = QuoteJournal(Path(scratch) / "journal.sqlite")
        service = QuoteWorkflow(journal, archive, catalog, lambda: now)
        intention = service.start_quote(customer)
        reference = service.submit(customer, intention.id, f"BA0-{label}-01", request)
        observed = [service.archive_step(reference).value, service.archive_step(reference).value]
        if lose_ack:
            archive.fail_next_write("lost_ack", unconfirmed_reads=1)
        observed.append(service.archive_step(reference).value)
        waiting = service.customer_view(customer, reference)
        if waiting.state != CustomerState.PROCESSING:
            raise RuntimeError("An unexpected customer state appeared before the archive was confirmed")

        if lose_ack:
            service = QuoteWorkflow(QuoteJournal(journal.path), archive, catalog, lambda: now)
            if service.pending_references() != (reference,):
                raise RuntimeError("After the restart, no single pending archive action was found")
            observed.append(service.archive_step(reference).value)
        now += timedelta(seconds=delay)
        state = service.archive_step(reference)
        observed.append(state.value)
        if state != ArchiveState.ARCHIVED_UNPUBLISHED:
            raise RuntimeError("The model archive could not be fully confirmed")
        view = service.customer_view(customer, reference)
        if view.state != CustomerState.PUBLISHED or view.pdf is None:
            raise RuntimeError("The model example produced no edition that can be shown")
        contents = {
            ArtifactKind.CUSTOMER_PDF: view.pdf,
            ArtifactKind.PRICING_SNAPSHOT: service.pricing_document(pricing, reference),
        }
        readback = archive.read(reference)
        if not readback.confirmed or len(readback.matches) != 1:
            raise RuntimeError("Read-back did not return exactly one archived edition")
        read_hashes = {item.kind: digest(item.content) for item in readback.matches[0].artifacts}
        hashes = {kind: digest(content) for kind, content in contents.items()}
        if read_hashes != hashes:
            raise RuntimeError("Read-back returned different file hashes")
        timing = service.timing(pricing, reference)

    target = output / label
    target.mkdir()
    (target / "01_Customer_Quote.pdf").write_bytes(contents[ArtifactKind.CUSTOMER_PDF])
    (target / "02_Internal_Calculation.json").write_bytes(contents[ArtifactKind.PRICING_SNAPSHOT])
    return {
        "scenario": label,
        "external_reference": reference,
        "price_kind": readback.matches[0].key.price_kind,
        "archive_states": observed,
        "first_customer_status": view.state,
        "archive_objects": len(readback.matches),
        "archive_writes": len(archive.write_calls),
        "sha256": hashes,
        "elapsed_ms_at_customer_view": timing.elapsed_ms,
        "met_10_second_target": timing.met_target,
        "technical_outage": timing.technical_outage,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Two synthetic C2 cases with customer PDF, internal snapshot and evidence")
    parser.add_argument("--output", required=True, type=Path, help="New folder for the model examples")
    parser.add_argument(
        "--as-of", type=date.fromisoformat, default=MODEL_NOW.date(),
        help="Date of the tenant test, YYYY-MM-DD; default 2026-11-29, the recorded model day",
    )
    args = parser.parse_args()
    days = (args.as_of - MODEL_NOW.date()).days
    start = MODEL_NOW + timedelta(days=days)
    catalog = shifted_catalog(days)
    args.output.mkdir()
    firm = QuoteRequest(product="HAM-HOU-FCL-PORT", pickup=date(2026, 12, 15) + timedelta(days=days), units=2)
    budget = QuoteRequest(product="RUHR-HOU-PROJECT", pickup=date(2027, 4, 15) + timedelta(days=days), units=2)
    examples = [
        make_example(args.output, "BA0-FIRM", firm, delay=11, lose_ack=True, start=start, catalog=catalog),
        make_example(args.output, "BA0-BUDGET", budget, delay=2, lose_ack=False, start=start, catalog=catalog),
    ]
    evidence = {"environment": "synthetic", "model_day": start.date().isoformat(),
                "catalog_revision": catalog.revision, "examples": examples}
    (args.output / "Model_Evidence.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    artifact_paths = sorted(path for path in args.output.glob("BA0-*/*") if path.is_file())
    (args.output / "SHA256SUMS.txt").write_text(
        "".join(f"{digest(path.read_bytes())}  {path.relative_to(args.output).as_posix()}\n" for path in artifact_paths),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
