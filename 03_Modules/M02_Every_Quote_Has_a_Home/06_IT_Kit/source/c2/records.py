"""Identifiers and results exchanged by the offline quote workflow."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from model.pricing import QuoteRequest


class ArtifactKind(StrEnum):
    CUSTOMER_PDF = "customer_pdf"
    PRICING_SNAPSHOT = "pricing_snapshot"


class ArchiveState(StrEnum):
    CALCULATED_LOCAL = "CALCULATED_LOCAL"
    ARCHIVE_UNKNOWN = "ARCHIVE_UNKNOWN"
    ARCHIVE_PARTIAL = "ARCHIVE_PARTIAL"
    HASH_MISMATCH_HALT = "HASH_MISMATCH_HALT"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    ARCHIVED_UNPUBLISHED = "ARCHIVED_UNPUBLISHED"
    PUBLISHED = "PUBLISHED"
    EXPIRED_REQUOTE = "EXPIRED_REQUOTE"
    UNAVAILABLE = "UNAVAILABLE"


class CustomerState(StrEnum):
    PROCESSING = "PROCESSING"
    PUBLISHED = "PUBLISHED"
    EXPIRED_REQUOTE = "EXPIRED_REQUOTE"
    UNAVAILABLE = "UNAVAILABLE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


@dataclass(frozen=True)
class Scope:
    organization: str
    business_area: str

    def parameters(self) -> tuple[str, str]:
        return self.organization, self.business_area


@dataclass(frozen=True)
class VerifiedActor:
    """Trusted caller context. Authentication is outside the local simulation."""

    scope: Scope
    role: Literal["customer", "pricing"]


@dataclass(frozen=True)
class Intention:
    id: str
    family_id: str
    origin: Literal["initial_quote", "reoffer"]


@dataclass(frozen=True)
class QuoteKey:
    reference: str
    scope: Scope
    family_id: str
    version: int
    price_kind: Literal["firm", "budget", "unavailable"]


@dataclass(frozen=True)
class CustomerCoverage:
    summary: str
    alternative_product: str | None = None
    alternative_scope: str | None = None


@dataclass(frozen=True)
class CustomerView:
    reference: str
    state: CustomerState
    pdf: bytes | None = None
    coverage: CustomerCoverage | None = None
    # Customer fields only, read from the frozen and hash-checked edition.
    terms: dict | None = None
    request: dict | None = None
    version: int | None = None


@dataclass(frozen=True)
class CustomerTiming:
    elapsed_ms: float
    met_target: bool | None
    technical_outage: bool


class QuoteConflict(ValueError):
    pass


class QuoteNotFound(LookupError):
    pass


def normalized_input(request: QuoteRequest) -> dict:
    return {
        "product": request.product,
        "pickup": request.pickup.isoformat(),
        "service_end": request.last_day.isoformat(),
        "units": request.units,
    }
