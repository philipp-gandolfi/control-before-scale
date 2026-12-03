"""MODEL targets and status rules (policy P07, MODEL values, effective Aug. 1, 2026)."""
TARGETS = {  # id: (cockpit label, unit, better, target, watch)
    "KPI01": ("Departed shipments", "count", "higher", 155, 140),
    "KPI02": ("Revenue", "usd", "higher", 750000, 625000),
    "KPI03": ("Gross profit", "usd", "higher", 115000, 100000),
    "KPI04": ("Gross margin", "pct", "higher", 0.160, 0.145),
    "KPI05": ("Ocean FCL TEU", "count", "higher", 170, 140),
    "KPI06": ("Air chargeable kg", "count", "higher", 45000, 38000),
    "KPI07": ("Arrived by first ETA", "pct", "higher", 0.85, 0.75),
    "KPI08": ("Open receivables", "usd", "lower", None, None),
    "KPI09": ("Receivables 30+ days late", "pct", "lower", 0.08, 0.12),
    "KPI10": ("Top-10 customer share", "pct", "lower", 0.65, 0.75),
    "KPI11": ("Unbilled revenue", "usd", "lower", 90000, 140000),
    "KPI12": ("Jobs closed late", "pct", "lower", 0.08, 0.12),
}
MIN_COVERAGE = 0.80   # KPI07 needs at least 80 percent measurable houses for a status


def status(kpi_id, value, coverage=None):
    label, unit, better, target, watch = TARGETS[kpi_id]
    if value is None:
        return "Not rated (no value)"
    if kpi_id == "KPI07" and coverage is not None and coverage < MIN_COVERAGE:
        # one decimal, from the unrounded value, same as DisplayCoverage
        from decimal import Decimal, ROUND_HALF_UP
        c = Decimal(repr(float(coverage) * 100)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return f"Not rated (coverage {c}%, minimum {MIN_COVERAGE:.0%})"
    if target is None:
        return "Not rated (no target set)"
    if better == "higher":
        return "On plan" if value >= target else ("Watch" if value >= watch else "Critical")
    return "On plan" if value <= target else ("Watch" if value <= watch else "Critical")


def fmt(kpi_id, v):
    unit = TARGETS[kpi_id][1]
    if v is None:
        return "n/a"
    from decimal import Decimal, ROUND_HALF_UP
    hu = lambda x, n: float(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP))
    if unit == "usd":
        return f"${hu(v, 0):,.0f}"
    if unit == "pct":
        return f"{hu(v * 100, 1):.1f}%"
    return f"{hu(v, 0):,.0f}"
