"""Repeatable price decisions for the approved profiles in the C1 model."""

from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal, Self, get_args
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from .catalog import BudgetGap, Catalog, Code, Currency, ModelRecord, Product, Rate


MODEL_NOW = datetime(2026, 11, 29, 12, tzinfo=UTC)
RULE_REVISION = "MODEL-RULES-3"
OFFER_LIFETIME = timedelta(hours=48)
COVERAGE_GAPS = frozenset(get_args(BudgetGap))
CUSTOMER_FIELDS = (
    "kind", "currency", "amount", "low", "high", "accept_by", "assumptions", "data_as_of",
    "included_scope", "exclusions", "alternative_product",
)


class QuoteRequest(ModelRecord):
    product: Code
    pickup: date
    service_end: date | None = None
    units: int = Field(strict=True, gt=0, le=100)

    @model_validator(mode="after")
    def check_window(self) -> Self:
        if self.service_end is not None and self.service_end < self.pickup:
            raise ValueError("Service window ends before pickup")
        return self

    @property
    def last_day(self) -> date:
        return self.service_end or self.pickup


@dataclass(frozen=True)
class RateIssue:
    charge: str
    reason: str


@dataclass(frozen=True)
class Converted:
    original: int
    currency: Currency
    output: int
    fx_revision: str | None = None
    fx_source: str | None = None
    fx_valid_from: str | None = None
    fx_factor: str | None = None


@dataclass(frozen=True)
class PriceLine:
    rate_id: str
    charge: str
    cost: Converted
    sell: Converted


@dataclass(frozen=True)
class Price:
    kind: Literal["firm", "budget", "unavailable"]
    reason: str
    currency: Currency
    amount: int | None = None
    low: int | None = None
    high: int | None = None
    accept_by: str | None = None
    assumptions: str | None = None
    data_as_of: str | None = None
    included_scope: str | None = None
    exclusions: str | None = None
    source_ids: tuple[str, ...] = ()
    rate_issues: tuple[RateIssue, ...] = ()
    alternative_product: str | None = None
    lines: tuple[PriceLine, ...] = ()
    margin_rule_id: str | None = None
    margin_amount: int | None = None

    def snapshot(self) -> dict:
        return asdict(self)

    def customer_terms(self) -> dict:
        return {field: getattr(self, field) for field in CUSTOMER_FIELDS}


def calculate(catalog: Catalog, customer: str | None, request: QuoteRequest, now: datetime) -> Price:
    """Price for an organization, or for the standard tariff when customer is None."""
    if customer is not None and customer not in catalog.organizations:
        raise ValueError("Unknown model organization")
    if request.product not in catalog.products:
        raise ValueError("Unknown model product")
    if now.utcoffset() is None:
        raise ValueError("Calculation time needs a time zone")

    product = catalog.products[request.product]
    now = now.astimezone(UTC)
    result = price_product(catalog, product, customer, request, now)
    if result.kind == "firm" or product.alternative is None:
        return result
    alternative = catalog.products[product.alternative]
    if price_product(catalog, alternative, customer, request, now).kind in {"firm", "budget"}:
        return replace(result, alternative_product=product.alternative)
    return result


def price_product(
    catalog: Catalog, product: Product, customer: str | None, request: QuoteRequest, now: datetime
) -> Price:
    zone = ZoneInfo(product.pickup_zone)
    local_today = now.astimezone(zone).date()
    if request.pickup <= local_today or request.units > product.max_units:
        return Price("unavailable", "OUTSIDE_PRODUCT_PROFILE", catalog.currency)

    rates = []
    lines = []
    issues = []
    for charge in product.required_charges:
        selected = select_rate(product.rates, charge, customer, request, now)
        if isinstance(selected, RateIssue):
            issues.append(selected)
            continue
        rates.append(selected)
        cost = convert(selected.cost, selected.cost_currency, catalog, now)
        sell = convert(selected.sell, selected.sell_currency, catalog, now)
        if isinstance(cost, str) or isinstance(sell, str):
            reason = cost if isinstance(cost, str) else sell
            issues.append(RateIssue(charge, reason))
        else:
            lines.append(PriceLine(selected.id, charge, cost, sell))

    rate_ids = tuple(rate.id for rate in rates)
    if not issues:
        net_sell = sum(line.sell.output for line in lines) * request.units
        net_cost = sum(line.cost.output for line in lines) * request.units
        margin = net_sell - net_cost
        floor = catalog.margin_rule
        if margin < floor.min_amount or margin * 10_000 < floor.min_bps * net_sell:
            reason = "MARGIN_BELOW_MIN"
        elif net_sell == 0 and floor.min_bps > 0:
            reason = "MARGIN_RATE_UNDEFINED"
        else:
            pickup_start = datetime.combine(request.pickup, time.min, zone).astimezone(UTC)
            accept_by = min(
                now + OFFER_LIFETIME, pickup_start,
                *(rate.quote_until.astimezone(UTC) for rate in rates),
            )
            return Price(
                "firm", "APPROVED_RATES", catalog.currency, amount=net_sell,
                accept_by=accept_by.isoformat(), included_scope=product.scope,
                assumptions="Capacity is confirmed at booking.",
                source_ids=rate_ids, lines=tuple(lines), margin_rule_id=floor.id,
                margin_amount=margin,
            )
        return Price(
            "unavailable", reason, catalog.currency,
            source_ids=rate_ids, lines=tuple(lines), margin_rule_id=floor.id,
            margin_amount=margin,
        )

    blocking_issue = next((issue.reason for issue in issues if issue.reason not in COVERAGE_GAPS), None)
    reason = blocking_issue or issues[0].reason
    budget = product.budget
    if blocking_issue is None and budget and (
        budget.approved
        and budget.currency == catalog.currency
        and budget.service_from <= request.pickup <= request.last_day <= budget.service_to
    ):
        denied_gap = next((issue.reason for issue in issues if issue.reason not in budget.allowed_gaps), None)
        if denied_gap is not None:
            reason = denied_gap
        elif not budget.data_as_of <= local_today <= budget.review_by:
            reason = "BUDGET_METHOD_NOT_CURRENT"
        else:
            return Price(
                "budget", reason, catalog.currency,
                low=budget.low * request.units, high=budget.high * request.units,
                assumptions=budget.assumptions, data_as_of=budget.data_as_of.isoformat(),
                included_scope=budget.included_scope, exclusions=budget.exclusions,
                source_ids=(budget.id, *rate_ids), rate_issues=tuple(issues), lines=tuple(lines),
            )
    return Price(
        "unavailable", reason, catalog.currency,
        source_ids=rate_ids, rate_issues=tuple(issues), lines=tuple(lines),
    )


def select_rate(
    rates: tuple[Rate, ...], charge: str, customer: str | None, request: QuoteRequest, now: datetime
) -> Rate | RateIssue:
    customer_rows = [
        rate for rate in rates
        if customer is not None and rate.charge == charge and rate.customer == customer
    ]
    rows = customer_rows or [rate for rate in rates if rate.charge == charge and rate.customer is None]
    if not rows:
        reason = "COVERAGE_GAP_ONCARRIAGE" if charge == "DELIVERY" else "COVERAGE_GAP"
        return RateIssue(charge, reason)

    active = [
        rate for rate in rows if rate.approved and now < rate.quote_until
        and rate.service_from <= request.last_day and request.pickup <= rate.service_to
    ]
    intervals = sorted(
        (max(rate.service_from, request.pickup), min(rate.service_to, request.last_day))
        for rate in active
    )
    if any(previous[1] >= current[0] for previous, current in zip(intervals, intervals[1:])):
        return RateIssue(charge, "OVERLAP_UNRESOLVED")
    for rate in active:
        if rate.service_from <= request.pickup and rate.service_to >= request.last_day:
            return rate

    full_rows = [rate for rate in rows if rate.service_from <= request.pickup <= request.last_day <= rate.service_to]
    if customer_rows and any(
        rate.approved and rate.service_from <= request.pickup
        and (rate.quote_until <= now or rate.service_to < request.last_day)
        for rate in customer_rows
    ):
        return RateIssue(charge, "CUSTOMER_TARIFF_EXPIRED")
    if any(rate.approved for rate in full_rows):
        return RateIssue(charge, "RATE_EXPIRED")
    if full_rows:
        return RateIssue(charge, "RATE_NOT_APPROVED")
    return RateIssue(charge, "CUSTOMER_TARIFF_UNCOVERED" if customer_rows else "SERVICE_WINDOW_GAP")


def convert(amount: int, currency: Currency, catalog: Catalog, now: datetime) -> Converted | str:
    if currency == catalog.currency:
        return Converted(amount, currency, amount)
    rates = [
        rate for rate in catalog.fx_rates if rate.source == catalog.fx_source
        and rate.from_currency == currency and rate.to_currency == catalog.currency
        and rate.valid_from <= now < rate.valid_until
    ]
    if not rates:
        return "FX_MISSING"
    if len(rates) > 1:
        return "FX_AMBIGUOUS"

    fx = rates[0]
    with localcontext() as context:
        context.prec = 32
        normalized = int((Decimal(amount) * fx.factor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return Converted(
        amount, currency, normalized, fx.id, fx.source, fx.valid_from.isoformat(), format(fx.factor, "f")
    )
