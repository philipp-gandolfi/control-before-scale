from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from c2.records import Scope
from model.pricing import QuoteRequest


class Channel(StrEnum):
    PORTAL = "portal"
    EDI = "edi"
    VERIFIED_EMAIL = "verified_email"


class BookingState(StrEnum):
    PENDING = "PENDING"
    ARCHIVE_UNKNOWN = "ARCHIVE_UNKNOWN"
    CONFIRMED = "CONFIRMED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class OrderStatus(StrEnum):
    PROCESSING = "PROCESSING"
    BOOKED = "BOOKED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    REQUOTE = "REQUOTE"


class CapacityStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"


@dataclass(frozen=True)
class VerifiedSource:
    """The channel adapter provides this binding from verified credentials."""

    scope: Scope
    channel: Channel
    principal: str
    issued_at: datetime | None = None


@dataclass(frozen=True)
class OrderRequest:
    delivery_id: str
    shipment: QuoteRequest
    quote_reference: str | None = None
    quote_version: int | None = None
    purchase_order: str | None = None
    claimed_organization: str | None = None
    claimed_business_area: str | None = None


@dataclass(frozen=True)
class BookingKey:
    reference: str
    scope: Scope
    quote_reference: str
    quote_version: int
    shipment_sha256: str
    purchase_order: str | None


@dataclass(frozen=True)
class BookingConfirmation:
    key: BookingKey
    booking_number: str


@dataclass(frozen=True)
class OrderResult:
    status: OrderStatus
    order_reference: str | None = None
    booking_number: str | None = None
    capacity: CapacityStatus | None = None
    reason: str | None = None


@dataclass(frozen=True)
class VerifiedCapacityEvent:
    """Produced by the authorized capacity adapter, outside customer intake."""

    scope: Scope
    booking_number: str
    evidence_reference: str
