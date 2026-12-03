"""A folder that stands in for the CargoWise archive until the B-A0 adapter exists.

It keeps the contract of the C2 and C3 ports: every create is recorded, a
second create for the same reference shows up as a second match, and a read
returns exactly what is on disk. Writes use a temporary file and a rename, so
a crash never leaves half a file behind.
"""

from dataclasses import asdict
import json
import os
from pathlib import Path
from threading import Lock
from uuid import uuid4

from c2.archive import ArchivedArtifact, ArchivedQuote, ArchiveOutcomeUnknown, ReadEvidence
from c2.records import ArtifactKind, QuoteKey, Scope
from c3.archive import BookingRead
from c3.records import BookingConfirmation, BookingKey


def write_atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    with temporary.open("wb") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def safe_name(reference: str) -> str:
    if not reference or any(not (char.isalnum() or char == "-") for char in reference):
        raise ValueError("Archive references contain letters, digits and hyphens only")
    return reference


class FolderQuoteArchive:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def read(self, reference: str) -> ReadEvidence:
        with self._lock:
            folder = self.root / safe_name(reference)
            matches = []
            for record in sorted(folder.glob("record-*.json")):
                data = json.loads(record.read_text(encoding="utf-8"))
                key = QuoteKey(
                    data["reference"], Scope(**data["scope"]), data["family_id"], data["version"], data["price_kind"],
                )
                artifacts = tuple(
                    ArchivedArtifact(ArtifactKind(path.suffix[1:]), path.read_bytes())
                    for path in sorted(folder.glob(f"{record.stem}.*")) if path.suffix != ".json"
                )
                matches.append(ArchivedQuote(key, artifacts))
            return ReadEvidence(confirmed=True, matches=tuple(matches))

    def create(self, key: QuoteKey) -> None:
        with self._lock:
            folder = self.root / safe_name(key.reference)
            record = folder / f"record-{uuid4().hex}.json"
            write_atomic(record, json.dumps(asdict(key), sort_keys=True).encode("utf-8"))

    def put_artifact(self, reference: str, artifact: ArchivedArtifact) -> None:
        with self._lock:
            records = sorted((self.root / safe_name(reference)).glob("record-*.json"))
            if len(records) != 1:
                raise ArchiveOutcomeUnknown("Record match in the folder archive is ambiguous")
            write_atomic(records[0].with_suffix(f".{artifact.kind.value}"), artifact.content)


class FolderBookingArchive:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def read(self, reference: str) -> BookingRead:
        with self._lock:
            matches = []
            for record in sorted((self.root / safe_name(reference)).glob("booking-*.json")):
                data = json.loads(record.read_text(encoding="utf-8"))
                key = data["key"]
                matches.append(BookingConfirmation(
                    BookingKey(key["reference"], Scope(**key["scope"]), key["quote_reference"],
                               key["quote_version"], key["shipment_sha256"], key["purchase_order"]),
                    data["booking_number"],
                ))
            return BookingRead(confirmed=True, matches=tuple(matches))

    def create(self, key: BookingKey) -> None:
        with self._lock:
            number = 1 + sum(1 for _ in self.root.glob("*/booking-*.json"))
            record = self.root / safe_name(key.reference) / f"booking-{uuid4().hex}.json"
            content = {"key": asdict(key), "booking_number": f"MODEL-CW-BKG-{number:06d}"}
            write_atomic(record, json.dumps(content, sort_keys=True).encode("utf-8"))
