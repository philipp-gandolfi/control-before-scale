"""Validated synthetic tariff snapshot used by the C1 model."""

from datetime import date, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
import re
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{1,59}$")]
Currency = Literal["USD", "EUR", "CAD", "CHF", "GBP"]
MinorUnits = Annotated[int, Field(strict=True, ge=0, lt=100_000_000)]
BudgetGap = Literal["COVERAGE_GAP", "COVERAGE_GAP_ONCARRIAGE", "SERVICE_WINDOW_GAP"]
DATA_DIR = Path(__file__).with_name("data")
GUEST_PREFIX = "GUEST-"
GUEST_CODE = re.compile(r"^GUEST-[0-9A-F]{12}$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})$")


def is_guest(organization: str) -> bool:
    """Guest scopes carry the standard tariff and never a contract rate."""
    return bool(GUEST_CODE.match(organization))


class ModelRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Rate(ModelRecord):
    id: Code
    charge: Code
    customer: Code | None = None
    cost: MinorUnits
    cost_currency: Currency
    sell: MinorUnits
    sell_currency: Currency
    service_from: date
    service_to: date
    quote_until: AwareDatetime
    approved: bool = Field(strict=True)

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if self.service_to < self.service_from:
            raise ValueError("Service window ends before it starts")
        return self


class ExchangeRate(ModelRecord):
    id: Code
    source: Code
    from_currency: Currency
    to_currency: Currency
    factor: Decimal = Field(gt=0, le=10_000, max_digits=13, decimal_places=8)
    valid_from: AwareDatetime
    valid_until: AwareDatetime

    @field_validator("factor", mode="before")
    @classmethod
    def require_exact_factor(cls, value):
        if not isinstance(value, (str, Decimal)) and type(value) is not int:
            raise ValueError("Give the exchange rate as decimal text or an integer")
        return value

    @model_validator(mode="after")
    def check_pair_and_period(self) -> Self:
        if self.from_currency == self.to_currency or self.valid_until <= self.valid_from:
            raise ValueError("Invalid currency pair or rate window")
        return self


class MarginRule(ModelRecord):
    id: Code
    min_amount: MinorUnits
    min_bps: int = Field(strict=True, ge=0, le=10_000)


class Budget(ModelRecord):
    id: Code
    service_from: date
    service_to: date
    data_as_of: date
    review_by: date
    currency: Currency
    low: MinorUnits
    high: MinorUnits
    approved: bool = Field(strict=True)
    allowed_gaps: frozenset[BudgetGap] = Field(min_length=1)
    assumptions: str = Field(min_length=1)
    included_scope: str = Field(min_length=1)
    exclusions: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if (
            self.service_to < self.service_from
            or self.review_by < self.data_as_of
            or not 0 < self.low <= self.high
        ):
            raise ValueError("Invalid period or budget range")
        return self


class Product(ModelRecord):
    name: str
    scope: str
    unit: str
    pickup_zone: str
    max_units: int = Field(strict=True, gt=0, le=100)
    required_charges: tuple[Code, ...] = Field(min_length=1)
    rates: tuple[Rate, ...]
    budget: Budget | None = None
    alternative: Code | None = None

    @field_validator("pickup_zone")
    @classmethod
    def check_zone(cls, zone: str) -> str:
        try:
            ZoneInfo(zone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown time zone for pickup") from exc
        return zone

    @model_validator(mode="after")
    def check_charges(self) -> Self:
        required = set(self.required_charges)
        if len(required) != len(self.required_charges):
            raise ValueError("A required charge is listed more than once")
        if any(rate.charge not in required for rate in self.rates):
            raise ValueError("Rate does not match a required charge")
        return self


class Catalog(ModelRecord):
    revision: Code
    currency: Currency
    margin_rule: MarginRule
    fx_source: Code
    fx_rates: tuple[ExchangeRate, ...]
    organizations: frozenset[Code] = Field(min_length=1)
    products: dict[Code, Product] = Field(min_length=1)

    @model_validator(mode="after")
    def check_references(self) -> Self:
        if any(organization.startswith(GUEST_PREFIX) for organization in self.organizations):
            raise ValueError("The GUEST- prefix is reserved for guest inquiries")
        if len({fx.id for fx in self.fx_rates}) != len(self.fx_rates):
            raise ValueError("Duplicate exchange rate ID")
        rate_ids: set[str] = set()
        for code, product in self.products.items():
            if product.alternative is not None and (
                product.alternative not in self.products or product.alternative == code
            ):
                raise ValueError(f"Invalid alternative product for {code}")
            for rate in product.rates:
                if rate.id in rate_ids:
                    raise ValueError(f"Duplicate rate ID {rate.id}")
                rate_ids.add(rate.id)
                if rate.customer is not None and rate.customer not in self.organizations:
                    raise ValueError(f"Unknown organization in rate {rate.id}")
        return self


def load_catalog(path: Path = DATA_DIR / "catalog.json") -> Catalog:
    return Catalog.model_validate_json(path.read_text(encoding="utf-8"))


def shift_dates(value, days: int):
    """Move every ISO date and timestamp in catalog data by the same number of days."""
    if isinstance(value, dict):
        return {key: shift_dates(item, days) for key, item in value.items()}
    if isinstance(value, list):
        return [shift_dates(item, days) for item in value]
    if isinstance(value, str) and ISO_DATE.match(value):
        return (date.fromisoformat(value) + timedelta(days=days)).isoformat()
    if isinstance(value, str) and ISO_TIME.match(value):
        moved = datetime.fromisoformat(value.replace("Z", "+00:00")) + timedelta(days=days)
        return moved.isoformat().replace("+00:00", "Z")
    return value


def shifted_catalog(days: int, path: Path = DATA_DIR / "catalog.json") -> Catalog:
    """The synthetic catalog with every date moved by the same number of days."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if days:
        data = shift_dates(data, days)
        data["revision"] = f"{data['revision']}-{'PLUS' if days > 0 else 'MINUS'}{abs(days)}D"
    return Catalog.model_validate(data)
