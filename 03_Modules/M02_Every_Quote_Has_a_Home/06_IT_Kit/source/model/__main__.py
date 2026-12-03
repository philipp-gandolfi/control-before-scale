"""Command-line interface for the offline model."""

import argparse
import json
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .catalog import DATA_DIR, load_catalog
from .coverage import coverage_report, load_exceptions, load_legs, report_csv
from .pareto import demand_report, load_history
from .pricing import MODEL_NOW, RULE_REVISION, QuoteRequest, calculate


def decimal_arg(value: str) -> Decimal:
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("Decimal number expected") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Every Quote Has a Home · synthetic model C1")
    commands = parser.add_subparsers(dest="command", required=True)

    quote = commands.add_parser("quote", help="Price one model inquiry")
    door = quote.add_mutually_exclusive_group(required=True)
    door.add_argument("--org", help="Organization code; its contract rates apply")
    door.add_argument("--guest", action="store_true", help="Guest inquiry on the standard tariff")
    quote.add_argument("--product", required=True)
    quote.add_argument("--pickup", type=date.fromisoformat, required=True)
    quote.add_argument("--service-end", type=date.fromisoformat)
    quote.add_argument("--units", type=int, default=1)
    quote.add_argument("--as-of", type=datetime.fromisoformat, default=MODEL_NOW)
    quote.add_argument("--catalog", type=Path, default=DATA_DIR / "catalog.json")

    pareto = commands.add_parser("pareto", help="Rank demand and rate gaps from the model inquiries")
    pareto.add_argument("--as-of", type=date.fromisoformat, default=MODEL_NOW.date())
    pareto.add_argument("--target", type=decimal_arg, default=Decimal("80"))
    pareto.add_argument("--history", type=Path, default=DATA_DIR / "inquiries.csv")

    coverage = commands.add_parser("coverage", help="Check the rate coverage policy on the most-booked legs")
    coverage.add_argument("--top-legs-pct", type=decimal_arg, default=Decimal("16"),
                          help="Share of all legs in scope, ranked by bookings; default 16")
    coverage.add_argument("--lead-days", type=int, default=14, help="Days of coverage the rule requires")
    coverage.add_argument("--escalation-days", type=int, default=7,
                          help="Below this, the Pricing lead is alerted as well")
    coverage.add_argument("--as-of", type=datetime.fromisoformat, default=MODEL_NOW)
    coverage.add_argument("--catalog", type=Path, default=DATA_DIR / "catalog.json")
    coverage.add_argument("--history", type=Path, default=DATA_DIR / "inquiries.csv")
    coverage.add_argument("--legs", type=Path, default=DATA_DIR / "legs.csv")
    coverage.add_argument("--exceptions", type=Path, default=DATA_DIR / "coverage_exceptions.csv")
    coverage.add_argument("--csv", action="store_true", help="One row per check, for the weekly report")

    args = parser.parse_args()
    try:
        if args.command == "quote":
            catalog = load_catalog(args.catalog)
            request = QuoteRequest(
                product=args.product, pickup=args.pickup, service_end=args.service_end, units=args.units
            )
            price = calculate(catalog, None if args.guest else args.org, request, args.as_of)
            result = {
                "model": True, "schema_revision": "MODEL-C1-2",
                "catalog_revision": catalog.revision, "rule_revision": RULE_REVISION,
                "calculated_at": args.as_of.astimezone(UTC).isoformat(),
                "tariff": "standard" if args.guest else "organization",
                "product": request.product, "scope": catalog.products[request.product].scope,
                "pickup": request.pickup.isoformat(), "service_end": request.last_day.isoformat(),
                "units": request.units, "customer_terms": price.customer_terms(),
                "price_in_minor_units": price.snapshot(),
            }
        elif args.command == "coverage":
            catalog = load_catalog(args.catalog)
            register = load_legs(catalog, args.legs)
            result = coverage_report(
                catalog, register, load_history(args.history), load_exceptions(register, args.exceptions),
                args.as_of, args.top_legs_pct, args.lead_days, args.escalation_days,
            )
            if args.csv:
                print(report_csv(result), end="")
                return
        else:
            result = {"model": True, **demand_report(load_history(args.history), args.as_of, args.target)}
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
