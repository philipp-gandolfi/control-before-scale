from dataclasses import dataclass
from threading import Lock
from typing import Literal, Protocol

from c2.archive import ArchiveOutcomeUnknown, WriteFault

from .records import BookingConfirmation, BookingKey


@dataclass(frozen=True)
class BookingRead:
    # A confirmed read settles preceding uncertain writes for this reference.
    confirmed: bool
    matches: tuple[BookingConfirmation, ...] = ()


class BookingArchive(Protocol):
    def read(self, reference: str) -> BookingRead: ...
    def create(self, key: BookingKey) -> None: ...


class SimulatedBookingArchive:
    """An external store that deliberately allows two writes to create two bookings."""

    def __init__(self):
        self._records: dict[str, list[BookingConfirmation]] = {}
        self._reads: list[str] = []
        self._writes: list[str] = []
        self._unconfirmed_reads: dict[str, int] = {}
        self._fault: WriteFault | None = None
        self._lock = Lock()

    @property
    def reads(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._reads)

    @property
    def writes(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._writes)

    def fail_next_write(
        self, mode: Literal["before_write", "lost_ack", "worker_crash"], unconfirmed_reads: int = 0,
    ) -> None:
        with self._lock:
            self._fault = WriteFault(mode, unconfirmed_reads)

    def delay_readback(self, reference: str, reads: int) -> None:
        with self._lock:
            self._unconfirmed_reads[reference] = reads

    def read(self, reference: str) -> BookingRead:
        with self._lock:
            self._reads.append(reference)
            unseen = self._unconfirmed_reads.get(reference, 0)
            if unseen:
                self._unconfirmed_reads[reference] = unseen - 1
                return BookingRead(confirmed=False)
            return BookingRead(confirmed=True, matches=tuple(self._records.get(reference, ())))

    def create(self, key: BookingKey) -> None:
        with self._lock:
            self._writes.append(key.reference)
            fault, self._fault = self._fault, None
            if fault:
                self._unconfirmed_reads[key.reference] = fault.unconfirmed_reads
                if fault.mode == "before_write":
                    raise ArchiveOutcomeUnknown("Model interruption before booking")
            booked = BookingConfirmation(key, f"MODEL-CW-BKG-{len(self._writes):06d}")
            self._records.setdefault(key.reference, []).append(booked)
            if fault:
                if fault.mode == "worker_crash":
                    raise RuntimeError("Model restart after the external booking")
                raise ArchiveOutcomeUnknown("Model interruption after booking")
