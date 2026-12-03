"""Port behind the worker, with an in-memory test double for CargoWise."""

from dataclasses import dataclass, replace
from threading import Lock
from typing import Literal, Protocol

from .records import ArtifactKind, QuoteKey


class ArchiveOutcomeUnknown(RuntimeError):
    """A write might have succeeded, or read-back cannot confirm the state."""


@dataclass(frozen=True)
class ArchivedArtifact:
    kind: ArtifactKind
    content: bytes


@dataclass(frozen=True)
class ArchivedQuote:
    key: QuoteKey
    artifacts: tuple[ArchivedArtifact, ...] = ()


@dataclass(frozen=True)
class ReadEvidence:
    # Confirmed means an exact, complete view, including any prior uncertain writes.
    confirmed: bool
    matches: tuple[ArchivedQuote, ...] = ()


class QuoteArchive(Protocol):
    def read(self, reference: str) -> ReadEvidence: ...
    def create(self, key: QuoteKey) -> None: ...
    def put_artifact(self, reference: str, artifact: ArchivedArtifact) -> None: ...


@dataclass(frozen=True)
class WriteFault:
    mode: Literal["before_write", "lost_ack", "worker_crash"]
    unconfirmed_reads: int


class SimulatedArchive:
    """In-memory archive. Every attempted write is recorded and may create a duplicate."""

    def __init__(self):
        self._quotes: dict[str, list[ArchivedQuote]] = {}
        self._write_calls: list[tuple[str, str, ArtifactKind | None]] = []
        self._unconfirmed_reads: dict[str, int] = {}
        self._next_fault: WriteFault | None = None
        self._lock = Lock()

    @property
    def write_calls(self) -> tuple[tuple[str, str, ArtifactKind | None], ...]:
        with self._lock:
            return tuple(self._write_calls)

    def fail_next_write(
        self, mode: Literal["before_write", "lost_ack", "worker_crash"], unconfirmed_reads: int = 0,
    ) -> None:
        with self._lock:
            self._next_fault = WriteFault(mode, unconfirmed_reads)

    def read(self, reference: str) -> ReadEvidence:
        with self._lock:
            remaining = self._unconfirmed_reads.get(reference, 0)
            if remaining:
                self._unconfirmed_reads[reference] = remaining - 1
                return ReadEvidence(confirmed=False)
            return ReadEvidence(confirmed=True, matches=tuple(self._quotes.get(reference, ())))

    def create(self, key: QuoteKey) -> None:
        with self._lock:
            fault = self._begin_write("create", key.reference)
            self._quotes.setdefault(key.reference, []).append(ArchivedQuote(key))
            self._end_write(key.reference, fault)

    def put_artifact(self, reference: str, artifact: ArchivedArtifact) -> None:
        with self._lock:
            fault = self._begin_write("put_artifact", reference, artifact.kind)
            records = self._quotes.get(reference, [])
            if len(records) != 1:
                raise ArchiveOutcomeUnknown("Record match in the test archive is ambiguous")
            records[0] = replace(records[0], artifacts=(*records[0].artifacts, artifact))
            self._end_write(reference, fault)

    def _begin_write(
        self, operation: str, reference: str, kind: ArtifactKind | None = None,
    ) -> WriteFault | None:
        self._write_calls.append((operation, reference, kind))
        fault, self._next_fault = self._next_fault, None
        if fault and fault.mode == "before_write":
            self._unconfirmed_reads[reference] = fault.unconfirmed_reads
            raise ArchiveOutcomeUnknown("Test interruption before the write")
        return fault

    def _end_write(self, reference: str, fault: WriteFault | None) -> None:
        if fault:
            self._unconfirmed_reads[reference] = fault.unconfirmed_reads
            if fault.mode == "worker_crash":
                raise RuntimeError("Simulated restart after the external write")
            raise ArchiveOutcomeUnknown("Test interruption after the write")
