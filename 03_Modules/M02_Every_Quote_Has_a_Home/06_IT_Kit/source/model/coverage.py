"""Rate coverage policy: the most-booked legs always carry a valid rate.

A leg is one priced stretch or service of a shipment, for example the ocean
leg from Hamburg to Houston or terminal services in Houston. Several products
can share a leg. The check ranks all legs by bookings over the last 12 months
and takes the top share, 16 percent of all legs by default. Ties at the
cut-off are included. For every tariff on each of those legs it asks two
questions. Can the pricing engine quote the leg today for a pickup at the end
of the lead period? How long does approved coverage last? The rule is at
least 14 days of coverage at all times.
"""

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_CEILING, ROUND_DOWN, Decimal
import io
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, ValidationError

from .catalog import DATA_DIR, Catalog, Code, ModelRecord, Product, Rate
from .pareto import Observation, as_of_families, percentage, twelve_month_start
from .pricing import QuoteRequest, RateIssue, select_rate


POLICY_REVISION = "MODEL-COVERAGE-1"
PRICING_LEAD = "MODEL-PRICING-LEAD"
STANDARD_TARIFF = "STANDARD"
ESCALATION = "Cause and plan within 1 business day; coverage restored within 5 business days"
LEG_COLUMNS = ("product", "charge", "leg", "owner", "description")
EXCEPTION_COLUMNS = ("leg", "reason", "owner", "approved_by", "expires_on")
REPORT_COLUMNS = (
    "checked_at", "leg", "owner", "in_scope", "bookings", "inquiries", "blocked_inquiries",
    "leg_status", "tariff", "product", "charge", "check_status", "covered_until", "days_left",
    "engine_result", "notify", "exception_expires_on",
)
Status = Literal["COVERED", "RENEW", "URGENT", "GAP"]
SEVERITY = {"COVERED": 0, "RENEW": 1, "URGENT": 2, "GAP": 3}


class LegRow(ModelRecord):
    product: Code
    charge: Code
    leg: Code
    owner: Code
    description: str = Field(min_length=1, max_length=120)


class CoverageException(ModelRecord):
    leg: Code
    reason: str = Field(min_length=1, max_length=200)
    owner: Code
    approved_by: Code
    expires_on: date


@dataclass(frozen=True)
class Leg:
    code: str
    charge: str
    owner: str
    description: str
    uses: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class LegRegister:
    legs: dict[str, Leg]
    by_charge: dict[tuple[str, str], str]

    def legs_of(self, product: str) -> set[str]:
        return {leg for (code, _), leg in self.by_charge.items() if code == product}

    def leg_for(self, product: str, charge: str) -> str:
        try:
            return self.by_charge[product, charge]
        except KeyError:
            raise ValueError(f"No leg for {product} / {charge}") from None


@dataclass(frozen=True)
class Check:
    tariff: str
    product: str
    charge: str
    status: Status
    covered_until: datetime | None
    engine_result: str
    rates: tuple[str, ...]


def read_rows(path: Path, columns: tuple[str, ...], record: type[ModelRecord]) -> list:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != columns:
            raise ValueError(f"{path.name}: header does not match the model data set")
        rows = []
        for data in reader:
            if None in data or any(value is None for value in data.values()):
                raise ValueError(f"{path.name}, line {reader.line_num}: wrong number of columns")
            try:
                rows.append(record.model_validate(data))
            except ValidationError as exc:
                raise ValueError(f"{path.name}, line {reader.line_num}: invalid entry") from exc
    return rows


def load_legs(catalog: Catalog, path: Path = DATA_DIR / "legs.csv") -> LegRegister:
    by_charge: dict[tuple[str, str], str] = {}
    details: dict[str, tuple[str, str, str]] = {}
    uses: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for row in read_rows(path, LEG_COLUMNS, LegRow):
        product = catalog.products.get(row.product)
        if product is None or row.charge not in product.required_charges:
            raise ValueError(f"{path.name}: {row.product} / {row.charge} is not a charge in the catalog")
        key = (row.product, row.charge)
        if key in by_charge:
            raise ValueError(f"{path.name}: {row.product} / {row.charge} is mapped twice")
        if any(code == row.product for code, _ in uses[row.leg]):
            raise ValueError(f"{path.name}: leg {row.leg} appears twice in {row.product}")
        if details.setdefault(row.leg, (row.charge, row.owner, row.description)) != (
            row.charge, row.owner, row.description,
        ):
            raise ValueError(f"{path.name}: leg {row.leg} has a conflicting charge, owner or description")
        by_charge[key] = row.leg
        uses[row.leg].append(key)
    missing = [
        f"{code} / {charge}" for code, product in sorted(catalog.products.items())
        for charge in product.required_charges if (code, charge) not in by_charge
    ]
    if missing:
        raise ValueError(f"{path.name}: no leg for " + ", ".join(missing))
    legs = {code: Leg(code, *details[code], tuple(uses[code])) for code in sorted(details)}
    return LegRegister(legs, by_charge)


def load_exceptions(register: LegRegister, path: Path | None) -> dict[str, list[CoverageException]]:
    exceptions: dict[str, list[CoverageException]] = defaultdict(list)
    if path is None:
        return exceptions
    for row in read_rows(path, EXCEPTION_COLUMNS, CoverageException):
        if row.leg not in register.legs:
            raise ValueError(f"{path.name}: unknown leg {row.leg}")
        exceptions[row.leg].append(row)
    return exceptions


def rate_end(rate: Rate, zone: ZoneInfo) -> datetime:
    """A rate stops covering when quoting closes or the service window ends."""
    service_end = datetime.combine(rate.service_to + timedelta(days=1), time(), zone)
    return min(rate.quote_until, service_end).astimezone(UTC)


def covered_until(rates: list[Rate], product: Product, now: datetime, lead: timedelta) -> datetime | None:
    """End of unbroken coverage, starting with the first pickup day the leg can serve.

    Pickups are always after the local day of the quote. Coverage starts on the
    earliest pickup day, within the lead period, that an approved rate serves.
    It then follows successor rates as long as each one serves the day after
    the previous coverage ends.
    """
    zone = ZoneInfo(product.pickup_zone)
    local_now = now.astimezone(zone).date()
    tomorrow, horizon_day = local_now + timedelta(days=1), (now + lead).astimezone(zone).date()
    quotable = [rate for rate in rates if now < rate_end(rate, zone) and rate.service_to >= tomorrow]
    starts = [max(rate.service_from, tomorrow) for rate in quotable if rate.service_from <= horizon_day]
    if not starts:
        return None
    first = min(starts)
    until = max(rate_end(rate, zone) for rate in quotable if rate.service_from <= first)
    while True:
        next_pickup = until.astimezone(zone).date() + timedelta(days=1)
        successors = [
            rate_end(rate, zone) for rate in rates
            if rate_end(rate, zone) > until and rate.service_from <= next_pickup
        ]
        if not successors:
            return until
        until = max(successors)


def check_tariff(
    product_code: str, product: Product, charge: str, tariff: str, now: datetime,
    lead: timedelta, escalation: timedelta,
) -> Check:
    customer = None if tariff == STANDARD_TARIFF else tariff
    rates = [rate for rate in product.rates if rate.charge == charge and rate.customer == customer and rate.approved]
    until = covered_until(rates, product, now, lead)
    zone = ZoneInfo(product.pickup_zone)
    probe = QuoteRequest(product=product_code, pickup=(now + lead).astimezone(zone).date(), units=1)
    engine = select_rate(product.rates, charge, customer, probe, now)
    if isinstance(engine, RateIssue):
        return Check(tariff, product_code, charge, "GAP", until, engine.reason, tuple(sorted(r.id for r in rates)))
    if until is None or until <= now:
        status: Status = "GAP"
    elif until - now >= lead:
        status = "COVERED"
    elif until - now >= escalation:
        status = "RENEW"
    else:
        status = "URGENT"
    return Check(tariff, product_code, charge, status, until, engine.id, tuple(sorted(r.id for r in rates)))


def leg_checks(catalog: Catalog, leg: Leg, now: datetime, lead: timedelta, escalation: timedelta) -> list[Check]:
    checks = []
    for product_code, charge in sorted(leg.uses):
        product = catalog.products[product_code]
        contract = sorted({rate.customer for rate in product.rates if rate.charge == charge and rate.customer})
        for tariff in (STANDARD_TARIFF, *contract):
            checks.append(check_tariff(product_code, product, charge, tariff, now, lead, escalation))
    return checks


def latest_rows(history: list[Observation], as_of: date) -> dict[tuple[str, str], Observation]:
    latest: dict[tuple[str, str], Observation] = {}
    for row in history:
        key = (row.organization, row.request_id)
        if row.recorded_on <= as_of and (key not in latest or row.revision > latest[key].revision):
            latest[key] = row
    return latest


def top_legs(counts: Counter, legs_total: int, share: Decimal) -> set[str]:
    limit = int((Decimal(legs_total) * share / 100).to_integral_value(rounding=ROUND_CEILING))
    ranked = sorted((leg for leg, count in counts.items() if count > 0), key=lambda leg: (-counts[leg], leg))
    selected = ranked[:limit]
    if selected:
        cutoff = counts[selected[-1]]
        selected += [leg for leg in ranked[limit:] if counts[leg] == cutoff]
    return set(selected)


def days_left(until: datetime | None, now: datetime) -> str | None:
    if until is None or until <= now:
        return None
    seconds = Decimal(int((until - now).total_seconds()))
    return format((seconds / 86400).quantize(Decimal("0.1"), rounding=ROUND_DOWN), "f")


def coverage_report(
    catalog: Catalog, register: LegRegister, history: list[Observation],
    exceptions: dict[str, list[CoverageException]], now: datetime,
    share: Decimal = Decimal("16"), lead_days: int = 14, escalation_days: int = 7,
) -> dict:
    if now.utcoffset() is None:
        raise ValueError("The check time needs a time zone")
    if not share.is_finite() or not 0 < share <= 100:
        raise ValueError("The share of legs must be above zero and at most 100")
    if not 0 < escalation_days <= lead_days <= 365:
        raise ValueError("Use 1 to 365 lead days and escalation days between 1 and the lead days")

    now = now.astimezone(UTC)
    today = now.date()
    first_day = twelve_month_start(today)
    lead, escalation = timedelta(days=lead_days), timedelta(days=escalation_days)

    inquiries: Counter[str] = Counter()
    blocked: Counter[str] = Counter()
    for family in as_of_families(history, today):
        if not first_day <= family.requested_on <= today:
            continue
        inquiries.update(register.legs_of(family.original_product))
        blocked.update({
            register.leg_for(product, charge)
            for product, row in family.assessments.items() for charge in row.rate_gaps
        })

    bookings: Counter[str] = Counter()
    booked_products = []
    for row in latest_rows(history, today).values():
        if row.status == "booked" and first_day <= row.requested_on <= today:
            booked_products.append(row.product)
            bookings.update(register.legs_of(row.product))

    scope = top_legs(bookings, len(register.legs), share)
    carried = sum(register.legs_of(product) <= scope for product in booked_products)

    def entry(code: str, in_scope: bool) -> dict:
        leg = register.legs[code]
        checks = leg_checks(catalog, leg, now, lead, escalation)
        status = max((check.status for check in checks), key=SEVERITY.__getitem__)
        active = sorted(
            (item for item in exceptions.get(code, []) if item.expires_on >= today),
            key=lambda item: item.expires_on,
        )
        exception = active[-1] if active else None
        notify: list[str] = []
        if in_scope and exception is None and status != "COVERED":
            notify = [leg.owner] if status == "RENEW" else [leg.owner, PRICING_LEAD]
        return {
            "leg": code, "description": leg.description, "owner": leg.owner,
            "bookings": bookings[code], "inquiries": inquiries[code], "blocked_inquiries": blocked[code],
            "status": "EXCEPTION" if exception else status,
            "coverage_status": status,
            "notify": notify,
            "escalation": ESCALATION if in_scope and status == "GAP" and exception is None else None,
            "exception": None if exception is None else {
                "reason": exception.reason, "owner": exception.owner,
                "approved_by": exception.approved_by, "expires_on": exception.expires_on.isoformat(),
            },
            "checks": [
                {
                    "tariff": check.tariff, "product": check.product, "charge": check.charge,
                    "status": check.status,
                    "covered_until": check.covered_until.isoformat() if check.covered_until else None,
                    "days_left": days_left(check.covered_until, now),
                    "engine_result": check.engine_result, "rates": list(check.rates),
                }
                for check in checks
            ],
        }

    order = lambda code: (-bookings[code], -inquiries[code], code)  # noqa: E731
    legs = [entry(code, True) for code in sorted(scope, key=order)]
    watch = [
        entry(code, False)
        for code in sorted(
            (code for code in register.legs if code not in scope and blocked[code]),
            key=lambda code: (-blocked[code], -inquiries[code], code),
        )
    ]
    meeting = sum(leg["status"] in {"COVERED", "EXCEPTION"} for leg in legs)
    return {
        "model": True,
        "policy_revision": POLICY_REVISION,
        "catalog_revision": catalog.revision,
        "checked_at": now.isoformat(),
        "window": {"from": first_day.isoformat(), "through": today.isoformat()},
        "rule": {
            "top_legs_pct": format(share, "f"), "lead_days": lead_days,
            "escalation_days": escalation_days, "ties_at_cutoff": "included",
        },
        "legs_total": len(register.legs),
        "legs_in_scope": len(legs),
        "bookings": len(booked_products),
        "bookings_on_policy_legs": carried,
        "bookings_on_policy_legs_pct": percentage(carried, len(booked_products)) if booked_products else None,
        "legs_meeting_rule": meeting,
        "policy_met": meeting == len(legs),
        "legs": legs,
        "watch_list": watch,
    }


def report_csv(report: dict) -> str:
    """One row per tariff check, for the weekly report to Pricing."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(REPORT_COLUMNS)
    for in_scope, legs in (("yes", report["legs"]), ("watch", report["watch_list"])):
        for leg in legs:
            for check in leg["checks"]:
                writer.writerow((
                    report["checked_at"], leg["leg"], leg["owner"], in_scope, leg["bookings"],
                    leg["inquiries"], leg["blocked_inquiries"], leg["status"], check["tariff"],
                    check["product"], check["charge"], check["status"], check["covered_until"] or "",
                    check["days_left"] or "", check["engine_result"], "|".join(leg["notify"]),
                    leg["exception"]["expires_on"] if leg["exception"] else "",
                ))
    return buffer.getvalue()
