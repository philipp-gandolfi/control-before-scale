"""Count demand at the original scope and report variants separately."""

import csv
from calendar import monthrange
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, ValidationError, model_validator

from .catalog import DATA_DIR, Code, ModelRecord


HISTORY_COLUMNS = (
    "organization", "request_id", "revision", "requested_on", "recorded_on",
    "channel", "original_product", "product", "status", "outcome", "failure", "rate_gaps",
)
Status = Literal["open", "offered", "lost", "unanswered", "booked"]
Outcome = Literal["firm", "budget", "unavailable", "unassessed"]


class Observation(ModelRecord):
    organization: Code
    request_id: Code
    revision: int = Field(ge=1)
    requested_on: date
    recorded_on: date
    channel: Literal["portal", "email", "edi"]
    original_product: Code
    product: Code
    status: Status
    outcome: Outcome
    failure: Literal["TECHNICAL_OUTAGE"] | None
    rate_gaps: tuple[Code, ...]

    @model_validator(mode="after")
    def check_observation(self) -> Self:
        if self.recorded_on < self.requested_on:
            raise ValueError("Edition recorded before the inquiry arrived")
        if len(set(self.rate_gaps)) != len(self.rate_gaps):
            raise ValueError("A rate gap is recorded once per inquiry")
        if self.rate_gaps and self.outcome not in {"budget", "unavailable"}:
            raise ValueError("Rate gaps need a recorded price decision")
        if self.failure and (self.rate_gaps or self.outcome not in {"unavailable", "unassessed"}):
            raise ValueError("A technical outage and a price decision must be recorded separately")
        return self

    def demand_facts(self) -> tuple:
        return (
            self.requested_on, self.original_product, self.product, self.status, self.outcome,
            self.failure, frozenset(self.rate_gaps),
        )


@dataclass(frozen=True)
class Family:
    requested_on: date
    original_product: str
    assessments: dict[str, Observation]
    original_status: Status | None
    had_technical_outage: bool


def load_history(path: Path = DATA_DIR / "inquiries.csv") -> list[Observation]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != HISTORY_COLUMNS:
            raise ValueError(f"{path.name}: header does not match the model data set")
        observations = []
        for data in reader:
            if None in data or any(value is None for value in data.values()):
                raise ValueError(f"{path.name}, line {reader.line_num}: wrong number of columns")
            gaps = data.pop("rate_gaps")
            try:
                observations.append(Observation.model_validate({
                    **data, "rate_gaps": gaps.split("|") if gaps else [], "failure": data["failure"] or None,
                }))
            except ValidationError as exc:
                raise ValueError(f"{path.name}, line {reader.line_num}: invalid model inquiry") from exc
    return observations


def as_of_families(history: list[Observation], as_of: date) -> list[Family]:
    families: dict[tuple[str, str], dict[int, Observation]] = defaultdict(dict)
    for row in history:
        if row.recorded_on > as_of:
            continue
        key = (row.organization, row.request_id)
        revisions = families[key]
        previous = revisions.get(row.revision)
        if previous and previous.demand_facts() != row.demand_facts():
            raise ValueError(f"Conflicting copies: {key[0]} / {key[1]} / {row.revision}")
        if previous is None:
            revisions[row.revision] = row

    selected = []
    for key, revisions in families.items():
        origins = {(row.requested_on, row.original_product) for row in revisions.values()}
        if len(origins) != 1:
            raise ValueError(f"Conflicting inquiry data: {key[0]} / {key[1]}")
        requested_on, original_product = origins.pop()
        assessments: dict[str, Observation] = {}
        original_status = None
        had_technical_outage = False
        for revision in sorted(revisions):
            row = revisions[revision]
            if row.product == original_product:
                original_status = row.status
            if row.failure == "TECHNICAL_OUTAGE":
                had_technical_outage = True
            elif row.outcome != "unassessed":
                assessments[row.product] = row
        selected.append(Family(requested_on, original_product, assessments, original_status, had_technical_outage))
    return selected


def percentage(part: int, total: int) -> str:
    ratio = Decimal(part * 100) / total
    return format(ratio.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def report_window(
    selected: list[Family], first_day: date, as_of: date, target: Decimal
) -> dict:
    products: dict[str, list[Family]] = defaultdict(list)
    variants: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    for family in selected:
        if not first_day <= family.requested_on <= as_of:
            continue
        original = family.original_product
        products[original].append(family)
        for code, row in family.assessments.items():
            if code != original and row.outcome in {"firm", "budget"}:
                variants[original, code][row.outcome] += 1

    total = sum(len(families) for families in products.values())
    cumulative = 0
    last_selected_size = None
    rankings = []
    priorities = []
    for code, families in sorted(products.items(), key=lambda item: (-len(item[1]), item[0])):
        size = len(families)
        in_priority = cumulative * 100 < target * total or size == last_selected_size
        if in_priority:
            last_selected_size = size

        cumulative += size
        known = [family.assessments[code] for family in families if code in family.assessments]
        outcomes = Counter(row.outcome for row in known)
        statuses = Counter(family.original_status for family in families)
        gaps = Counter(gap for row in known for gap in row.rate_gaps)
        single_gaps = Counter(row.rate_gaps[0] for row in known if len(row.rate_gaps) == 1)
        rankings.append({
            "product": code,
            "requests": size,
            "capture_gap": "unknown",
            "demand_pct": percentage(size, total),
            "cumulative_pct": percentage(cumulative, total),
            "care_priority": in_priority,
            "firm": outcomes["firm"],
            "budget": outcomes["budget"],
            "unavailable": outcomes["unavailable"],
            "unassessed": size - len(known),
            "lost": statuses["lost"],
            "unanswered": statuses["unanswered"],
            "booked": statuses["booked"],
            "technical_outages": sum(family.had_technical_outage for family in families),
            "requests_with_rate_gaps": sum(bool(row.rate_gaps) for row in known),
        })
        priorities.extend(
            {
                "product": code, "charge": charge, "blocked_requests": count,
                "only_recorded_rate_gap": single_gaps[charge],
            }
            for charge, count in gaps.items()
        )

    priorities.sort(key=lambda row: (-row["blocked_requests"], row["product"], row["charge"]))
    return {
        "from": first_day.isoformat(), "through": as_of.isoformat(), "total_requests": total,
        "capture_gap": "unknown", "ranking": rankings, "rate_gap_priorities": priorities,
        "offered_variants": [
            {
                "original_product": original, "variant_product": variant,
                "firm": counts["firm"], "budget": counts["budget"],
            }
            for (original, variant), counts in sorted(variants.items())
        ],
    }


def twelve_month_start(as_of: date) -> date:
    """First day of the rolling 12-month window that ends on as_of."""
    end = as_of + timedelta(days=1)
    start_year = end.year - 1
    return date(start_year, end.month, min(end.day, monthrange(start_year, end.month)[1]))


def demand_report(history: list[Observation], as_of: date, target: Decimal) -> dict:
    if not target.is_finite() or not 0 < target <= 100:
        raise ValueError("The Pareto target must be above zero and at most 100")
    if not date(2, 1, 1) <= as_of < date.max:
        raise ValueError("The as-of date is outside the range the data covers")

    first_day = twelve_month_start(as_of)
    selected = as_of_families(history, as_of)
    return {
        "target_pct": format(target, "f"),
        "last_12_months": report_window(selected, first_day, as_of, target),
        "last_90_days": report_window(selected, as_of - timedelta(days=89), as_of, target),
    }
