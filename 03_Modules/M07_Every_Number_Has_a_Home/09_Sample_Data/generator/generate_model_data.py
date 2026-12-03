#!/usr/bin/env python3
"""
Every Number Has a Home - MODEL data generator (Beta edition)

Creates fictional CargoWise-style export files for a fictional U.S. forwarder
with the company code USMODEL and four branches (HOU, CHI, LAX, ATL).

All data is MODEL data. No real company, customer, carrier or person is shown.
Report and field names follow the package's file contract; the real CargoWise
report and field names are to be confirmed with the CargoWise administrator.

Usage:
    python3 generate_model_data.py --out ./model_data

The output is deterministic: the same seed always produces the same files.
"""
from __future__ import annotations

import argparse
import csv
import math
import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

# --------------------------------------------------------------------------
# Fixed MODEL settings
# --------------------------------------------------------------------------
SEED = 20261102
CT = ZoneInfo("America/Chicago")
UTC = ZoneInfo("UTC")
TZ_NAME = "America/Chicago"

COMPANY = "USMODEL"
SCOPE_ID = "PILOTUSMODEL"
SCOPE_DEF = "PILOT-USMODEL-01"
DATA_CLASS = "MODEL"

WORLD_START = date(2026, 4, 1)      # first booking in the simulated world
SCOPE_START = date(2026, 7, 13)     # pilot base set: open on this day or booked since
PILOT_START = date(2026, 8, 3)      # first daily export
LAST_BOOKING = date(2026, 11, 4)
LAST_EXPORT = date(2026, 11, 5)
HOLIDAYS = {date(2026, 9, 7)}       # Labor Day: no daily export

# Finance close (working day 4 of the following month)
CLOSE_DATE = {
    202607: date(2026, 8, 6),
    202608: date(2026, 9, 4),
    202609: date(2026, 10, 6),
    202610: date(2026, 11, 5),
    202611: date(2026, 12, 4),
}
REPORT_PERIODS = [202608, 202609, 202610]

# MODEL monthly FX rates to USD (fictional, documented as MODEL)
FX_TO_USD = {
    "EUR": {202604: 1.081, 202605: 1.079, 202606: 1.083, 202607: 1.086, 202608: 1.091,
            202609: 1.088, 202610: 1.084, 202611: 1.080},
    "CNY": {202604: 0.1382, 202605: 0.1384, 202606: 0.1386, 202607: 0.1389, 202608: 0.1391,
            202609: 0.1394, 202610: 0.1392, 202611: 0.1390},
    "CHF": {202604: 1.121, 202605: 1.118, 202606: 1.124, 202607: 1.129, 202608: 1.132,
            202609: 1.127, 202610: 1.125, 202611: 1.122},
}

# --------------------------------------------------------------------------
# Lanes: key, mode, service, direction, origin, destination, branch,
#        planned transit days, booking weight, base gross margin
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Lane:
    key: str
    mode: str
    service: str
    direction: str
    origin: str
    dest: str
    branch: str
    transit: int
    weight: float
    margin: float


LANES = [
    Lane("CNSHA-USHOU-FCL", "SEA", "FCL", "IMP", "CNSHA", "USHOU", "HOU", 30, 13, 0.165),
    Lane("CNSHA-USHOU-LCL", "SEA", "LCL", "IMP", "CNSHA", "USHOU", "HOU", 33, 4, 0.235),
    Lane("DEHAM-USHOU-FCL", "SEA", "FCL", "IMP", "DEHAM", "USHOU", "HOU", 22, 7, 0.170),
    Lane("NLRTM-USHOU-FCL", "SEA", "FCL", "IMP", "NLRTM", "USHOU", "HOU", 21, 6, 0.168),
    Lane("USHOU-BRSSZ-FCL", "SEA", "FCL", "EXP", "USHOU", "BRSSZ", "HOU", 19, 4, 0.150),
    Lane("USIAH-MXMEX-AIR", "AIR", "AIR", "EXP", "USIAH", "MXMEX", "HOU", 1, 5, 0.200),
    Lane("USHOU-MXMTY-FTL", "ROAD", "FTL", "EXP", "USHOU", "MXMTY", "HOU", 3, 6, 0.130),
    Lane("CNNGB-USLAX-FCL", "SEA", "FCL", "IMP", "CNNGB", "USLAX", "LAX", 18, 9, 0.160),
    Lane("VNSGN-USLAX-FCL", "SEA", "FCL", "IMP", "VNSGN", "USLAX", "LAX", 22, 6, 0.120),
    Lane("CNPVG-USLAX-AIR", "AIR", "AIR", "IMP", "CNPVG", "USLAX", "LAX", 2, 5, 0.190),
    Lane("DEFRA-USORD-AIR", "AIR", "AIR", "IMP", "DEFRA", "USORD", "CHI", 2, 8, 0.200),
    Lane("CNPVG-USORD-AIR", "AIR", "AIR", "IMP", "CNPVG", "USORD", "CHI", 3, 6, 0.180),
    Lane("DEHAM-USCHI-LCL", "SEA", "LCL", "IMP", "DEHAM", "USCHI", "CHI", 28, 4, 0.230),
    Lane("ITGOA-USSAV-FCL", "SEA", "FCL", "IMP", "ITGOA", "USSAV", "ATL", 20, 6, 0.160),
    Lane("CHZRH-USATL-AIR", "AIR", "AIR", "IMP", "CHZRH", "USATL", "ATL", 2, 5, 0.210),
]
# A lane that appears only in October and is not in the trade-lane map (test case)
NEW_LANE = Lane("KRPUS-USLAX-FCL", "SEA", "FCL", "IMP", "KRPUS", "USLAX", "LAX", 14, 0, 0.160)

# Trade-lane map shipped with the package (MODEL). Key: origin, destination, mode.
TRADE_LANE_MAP = [
    ("CNSHA", "USHOU", "SEA", "Asia - US Gulf, ocean"),
    ("DEHAM", "USHOU", "SEA", "North Europe - US Gulf, ocean"),
    ("NLRTM", "USHOU", "SEA", "North Europe - US Gulf, ocean"),
    ("USHOU", "BRSSZ", "SEA", "US Gulf - South America, ocean"),
    ("USIAH", "MXMEX", "AIR", "US - Mexico, air"),
    ("USHOU", "MXMTY", "ROAD", "US - Mexico, road"),
    ("CNNGB", "USLAX", "SEA", "Asia - US West Coast, ocean"),
    ("VNSGN", "USLAX", "SEA", "Asia - US West Coast, ocean"),
    ("CNPVG", "USLAX", "AIR", "Asia - US, air"),
    ("CNPVG", "USORD", "AIR", "Asia - US, air"),
    ("DEFRA", "USORD", "AIR", "Europe - US, air"),
    ("CHZRH", "USATL", "AIR", "Europe - US, air"),
    ("DEHAM", "USCHI", "SEA", "North Europe - US Midwest, ocean"),
    ("ITGOA", "USSAV", "SEA", "Mediterranean - US Southeast, ocean"),
]

# --------------------------------------------------------------------------
# Customers (fictional)
# --------------------------------------------------------------------------
FIRST = ["Lone Star", "Gulf Coast", "Bayou", "Prairie", "Harbor", "Great Lakes", "Redwood",
         "Peachtree", "Pacific", "Alpine", "Desert", "Magnolia", "Riverbend", "Cedar", "Summit",
         "Ironwood", "Bluebonnet", "Granite", "Silverline", "Northfield", "Westport", "Eastgate",
         "Pinecrest", "Clearwater", "Brightwater", "Oakridge", "Sandstone", "Copperfield",
         "Stonebridge", "Fairhaven", "Lakeshore", "Highland", "Southfork", "Mesa", "Coastal",
         "Midland"]
INDUSTRY = ["Machinery", "Chemicals", "Medical Devices", "Auto Parts", "Home Goods", "Apparel",
            "Precision Tools", "Energy Equipment", "Packaging", "Solar Systems", "Furniture",
            "Electronics", "Foods", "Polymers", "Steel Works", "Pharma Supply", "Outdoor Gear",
            "Beverages", "Aerospace Parts", "Pumps and Valves"]
SUFFIX = ["Inc.", "Co.", "LLC", "Corp."]


@dataclass
class Customer:
    code: str
    name: str
    segment: str
    weight: float
    reporting_id: str
    approved: bool = True
    pay_mean: float = 2.0
    pay_sd: float = 6.0
    margin_adj: float = 0.0
    first_active: date = WORLD_START


def make_customers(rng: random.Random) -> list[Customer]:
    custs = []
    for i in range(36):
        code = f"C{i + 1:03d}"
        name = f"{FIRST[i]} {INDUSTRY[i % len(INDUSTRY)]} {SUFFIX[i % 4]}"
        seg = "Key account" if i < 6 else ("Core" if i < 20 else "Small")
        weight = 1.0 / ((i + 1) ** 0.8)
        custs.append(Customer(code, name, seg, weight, f"R{code[1:]}",
                              pay_mean=rng.uniform(-3, 7), pay_sd=5.5))
    # Story settings (all MODEL)
    by = {c.code: c for c in custs}
    by["C007"].margin_adj = -0.045      # pricing pressure
    by["C015"].margin_adj = -0.055
    by["C022"].margin_adj = -0.040
    by["C029"].pay_mean = 44            # chronic slow payer
    by["C036"].reporting_id = "R011"    # affiliate of C011, one reporting customer
    # New customer code created in October, not yet approved in the master
    custs.append(Customer("C037", "Bayou City Retail Supply LLC", "Small", 0.0, "",
                          approved=False, first_active=date(2026, 10, 12)))
    return custs


# --------------------------------------------------------------------------
# Data structures
# --------------------------------------------------------------------------
@dataclass
class FinLine:
    line_id: str
    line_class: str          # Revenue / DirectCost
    amount_usd: float        # reporting currency USD, signed
    txn_currency: str
    posting: date
    recognition: date | None
    period: int
    alloc_id: str = ""
    linked: bool = True      # False = missing house link in first September export


@dataclass
class ARItem:
    item_id: str
    doc_no: str
    doc_type: str            # INV / CRN / RCP
    doc_date: date
    due_date: date
    amount: float            # signed USD
    payments: list = field(default_factory=list)   # (date, amount) reducing the open balance


@dataclass
class House:
    num: int
    lane: Lane
    cust: Customer
    booked: date
    etd_plan: date
    atd: date | None
    ata: date | None
    delivery: date | None
    eta_changes: list        # (effective date, eta)
    atd_lag: int
    ata_lag: int
    del_lag: int
    cancelled_at: date | None
    teu: int | None
    air_kg: int | None
    revenue: float
    cost: float
    recognition: date | None = None
    invoice_date: date | None = None
    close_date: date | None = None
    fin: list = field(default_factory=list)

    @property
    def shipment_id(self) -> str:
        return f"S26{self.num:05d}"

    @property
    def job_id(self) -> str:
        return f"J26{self.num:05d}"


def ym(d: date) -> int:
    return d.year * 100 + d.month


def month_end(p: int) -> date:
    y, m = divmod(p, 100)
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return nxt - timedelta(days=1)


def r2(x: float) -> float:
    return float(f"{x:.2f}")


# --------------------------------------------------------------------------
# Simulation
# --------------------------------------------------------------------------
def simulate(rng: random.Random):
    custs = make_customers(rng)
    approved = [c for c in custs if c.approved]
    houses: list[House] = []
    num = 0
    d = WORLD_START
    acc = 0.0
    while d <= LAST_BOOKING:
        weekday = d.weekday() < 5
        lam = 6.6 if weekday else 1.2
        if date(2026, 9, 18) <= d <= date(2026, 10, 25):
            lam *= 1.12                              # seasonal peak
        acc += lam                                   # smooth daily bookings (MODEL)
        n = int(acc)
        acc -= n
        for _ in range(n):
            num += 1
            lane = rng.choices(LANES, weights=[l.weight for l in LANES])[0]
            cust = rng.choices(approved, weights=[c.weight for c in approved])[0]
            houses.append(make_house(rng, num, lane, cust, d))
        # Special cases
        if d in (date(2026, 10, 5), date(2026, 10, 13)):
            num += 1
            cust = rng.choices(approved, weights=[c.weight for c in approved])[0]
            houses.append(make_house(rng, num, NEW_LANE, cust, d))
        if d in (date(2026, 10, 12), date(2026, 10, 16), date(2026, 10, 21)):
            num += 1
            lane = next(l for l in LANES if l.key == "USHOU-MXMTY-FTL")
            houses.append(make_house(rng, num, lane, custs[-1], d))
        d += timedelta(days=1)
    for h in houses:
        finance_and_billing(rng, h)
    ar_items = build_ar(rng, houses, custs)
    return custs, houses, ar_items


def poisson(rng: random.Random, lam: float) -> int:
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


def make_house(rng: random.Random, num: int, lane: Lane, cust: Customer, booked: date) -> House:
    if lane.mode == "SEA":
        lead = rng.randint(7, 21)
        dep_delay = rng.choices([0, 1, 2, 3, 5], [75, 12, 7, 4, 2])[0]
    elif lane.mode == "AIR":
        lead = rng.choices([0, 1, 2, 3], [20, 35, 30, 15])[0]
        dep_delay = rng.choices([0, 1], [85, 15])[0]
    else:
        lead = rng.choices([1, 2, 3], [40, 40, 20])[0]
        dep_delay = rng.choices([0, 1], [80, 20])[0]
    etd_plan = booked + timedelta(days=lead)
    cancelled_at = None
    if rng.random() < 0.02 and lead >= 2:
        cancelled_at = booked + timedelta(days=rng.randint(1, lead - 1))
    atd = None if cancelled_at else etd_plan + timedelta(days=dep_delay)

    # Arrival delay against the plan (MODEL story: congestion on Asia - US Gulf from late August)
    if lane.origin == "CNSHA":
        if atd and atd >= date(2026, 8, 20):
            arr_delay = rng.choices([0, 1, 2, 3, 4, 6, 8, 10], [10, 10, 14, 15, 15, 15, 12, 9])[0]
        else:
            arr_delay = rng.choices([-1, 0, 1, 2, 3], [10, 45, 20, 15, 10])[0]
    elif lane.mode == "SEA":
        arr_delay = rng.choices([-2, -1, 0, 1, 2, 3, 5], [6, 14, 55, 12, 7, 4, 2])[0]
    elif lane.mode == "AIR":
        arr_delay = rng.choices([0, 1, 2], [78, 17, 5])[0]
    else:
        arr_delay = rng.choices([0, 1], [85, 15])[0]

    eta0 = etd_plan + timedelta(days=lane.transit)
    eta_changes = [(booked, eta0)]
    ata = delivery = None
    if atd:
        eta_dep = atd + timedelta(days=lane.transit)
        if eta_dep != eta0:
            eta_changes.append((atd, eta_dep))
        ata = atd + timedelta(days=max(1, lane.transit + arr_delay))
        if ata != eta_dep:
            span = (ata - atd).days
            notice = atd + timedelta(days=rng.randint(1, span - 1)) if span > 2 else atd
            eta_changes.append((notice, ata))
        if lane.mode == "SEA":
            delivery = ata + timedelta(days=rng.randint(1, 4))
        elif lane.mode == "AIR":
            delivery = ata + timedelta(days=rng.randint(0, 2))
        else:
            delivery = ata + timedelta(days=rng.randint(0, 1))

    teu = air_kg = None
    if lane.service == "FCL":
        teu = rng.choices([1, 2, 3, 4], [35, 35, 18, 12])[0]
        revenue = teu * rng.uniform(1900, 3100) + rng.uniform(300, 850)
    elif lane.service == "LCL":
        revenue = rng.uniform(1.5, 14) * rng.uniform(120, 185) + rng.uniform(220, 420)
    elif lane.service == "AIR":
        air_kg = int(min(max(round(math.exp(rng.gauss(6.6, 0.75))), 60), 6000))
        revenue = air_kg * rng.uniform(3.1, 5.6) + rng.uniform(150, 380)
    else:
        revenue = rng.uniform(1700, 3600)

    margin = max(0.02, lane.margin + cust.margin_adj + rng.gauss(0, 0.025))
    if lane.origin == "CNSHA" and lane.service == "FCL" and atd and atd >= date(2026, 9, 1):
        margin -= 0.040                                # rate pressure (MODEL)
    if lane.origin == "VNSGN" and atd and atd >= date(2026, 9, 1):
        margin -= 0.020
    if rng.random() < 0.012:
        margin = rng.uniform(-0.08, -0.01)             # business exception: loss job
    revenue = r2(revenue)
    cost = r2(revenue * (1 - margin))
    lag = lambda: rng.choices([0, 1, 2], [60, 30, 10])[0]
    return House(num, lane, cust, booked, etd_plan, atd, ata, delivery, eta_changes,
                 lag(), lag(), lag(), cancelled_at, teu, air_kg, revenue, cost)


def finance_and_billing(rng: random.Random, h: House) -> None:
    if h.cancelled_at:
        return
    h.recognition = h.ata if h.lane.direction == "IMP" else h.atd
    rec = h.recognition
    period = ym(rec)
    seq = h.num * 10

    def add(cls, amt, cur, posting, recog, per, alloc=""):
        nonlocal seq
        seq += 1
        h.fin.append(FinLine(f"FL{seq:08d}", cls, r2(amt), cur, posting, recog, per, alloc))

    freight = r2(h.revenue * rng.uniform(0.78, 0.90))
    add("Revenue", freight, "USD", rec, rec, period)
    add("Revenue", r2(h.revenue - freight), "USD", rec, rec, period)
    carrier = r2(h.cost * rng.uniform(0.82, 0.92))
    alloc = f"AL{h.num:06d}" if h.lane.service == "LCL" else ""
    add("DirectCost", carrier, "USD", rec, rec, period, alloc)
    agent_cur = {"DE": "EUR", "NL": "EUR", "IT": "EUR", "CH": "CHF", "CN": "CNY"}.get(h.lane.origin[:2], "USD")
    add("DirectCost", r2(h.cost - carrier), agent_cur, rec, rec, period)

    # Cost true-up after the period (accrual adjustment), MODEL 14 percent of houses
    if rng.random() < 0.14:
        post = rec + timedelta(days=rng.randint(18, 45))
        add("DirectCost", h.cost * rng.uniform(-0.06, 0.08), "USD", post, None, ym(post))
    # Credit note (revenue reversal), MODEL 2.5 percent of houses
    if rng.random() < 0.025:
        post = rec + timedelta(days=rng.randint(8, 40))
        add("Revenue", -h.revenue * rng.choice([0.10, 0.25, 0.50, 1.00]), "USD", post, None, ym(post))

    # Invoice timing (MODEL story: LAX invoices later from September)
    br = h.lane.branch
    if br == "LAX":
        lo, hi = ((2, 8) if rec < date(2026, 9, 1) else (6, 16))
    else:
        lo, hi = {"HOU": (0, 3), "CHI": (0, 4), "ATL": (1, 5)}[br]
    h.invoice_date = rec + timedelta(days=rng.randint(lo, hi))

    # Financial close after operational completion (MODEL story: ATL slows down)
    if br == "ATL":
        if h.delivery < date(2026, 8, 15):
            lo, hi = 4, 12
        elif h.delivery < date(2026, 9, 15):
            lo, hi = 6, 16
        else:
            lo, hi = 8, 21
    else:
        lo, hi = {"HOU": (2, 11), "CHI": (3, 9), "LAX": (4, 13)}[br]
    h.close_date = h.delivery + timedelta(days=rng.randint(lo, hi))


def build_ar(rng: random.Random, houses: list[House], custs: list[Customer]) -> list[ARItem]:
    items: list[ARItem] = []
    n = 0
    for h in houses:
        if h.cancelled_at:
            continue
        c = h.cust
        n += 1
        inv_amount = r2(sum(f.amount_usd for f in h.fin
                            if f.line_class == "Revenue" and f.recognition is not None))
        terms = 45 if c.segment == "Key account" else 30
        due = h.invoice_date + timedelta(days=terms)
        item = ARItem(f"AR{n:07d}", f"INV{h.num:06d}", "INV", h.invoice_date, due, inv_amount)
        mean = c.pay_mean
        if c.code == "C004" and h.invoice_date >= date(2026, 7, 15):
            mean = 40                                  # key account starts paying late (MODEL)
        delay = round(rng.gauss(mean, c.pay_sd))
        if rng.random() < 0.12:                        # some invoices are paid much later
            delay += rng.randint(25, 75)
        pay = max(h.invoice_date + timedelta(days=3), due + timedelta(days=delay))
        if rng.random() < 0.06:                        # partial payment
            first = r2(inv_amount * rng.uniform(0.4, 0.8))
            item.payments = [(pay, first),
                             (pay + timedelta(days=rng.randint(15, 45)), r2(inv_amount - first))]
        else:
            item.payments = [(pay, inv_amount)]
        items.append(item)
        for f in h.fin:                                # credit notes
            if f.line_class == "Revenue" and f.recognition is None:
                n += 1
                applied = f.posting + timedelta(days=rng.randint(5, 30))
                items.append(ARItem(f"AR{n:07d}", f"CRN{h.num:06d}", "CRN", f.posting, f.posting,
                                    f.amount_usd, [(applied, f.amount_usd)]))
    # Unapplied receipts (customer paid without a usable reference), MODEL
    for d0, code, amt, days in [(date(2026, 9, 14), "C003", -4200.00, 24),
                                (date(2026, 10, 9), "C012", -2650.00, 33),
                                (date(2026, 10, 27), "C001", -8900.00, 19)]:
        n += 1
        items.append(ARItem(f"AR{n:07d}", f"RCP{n:06d}", "RCP", d0, d0, amt,
                            [(d0 + timedelta(days=days), amt)]))
        items[-1].customer = code
    return items


# --------------------------------------------------------------------------
# Views at a point in time
# --------------------------------------------------------------------------
def in_scope(h: House) -> bool:
    if h.booked >= SCOPE_START:
        return True
    if h.cancelled_at:
        return h.cancelled_at >= SCOPE_START
    return h.close_date is not None and h.close_date >= SCOPE_START


def eta_at(h: House, snap_day: date) -> date:
    eta = h.eta_changes[0][1]
    for eff, val in h.eta_changes:
        if eff < snap_day:
            eta = val
    return eta


def visible(event: date | None, lag: int, snap_day: date) -> bool:
    return event is not None and event + timedelta(days=lag) < snap_day


def shipments_rows(houses: list[House], snap_day: date) -> list[dict]:
    rows = []
    for h in houses:
        if not in_scope(h) or h.booked >= snap_day:
            continue
        cancelled = h.cancelled_at is not None and h.cancelled_at < snap_day
        rows.append({
            "CompanyCode": COMPANY,
            "ShipmentID": h.shipment_id,
            "FinanceJobID": h.job_id,
            "BranchCode": h.lane.branch,
            "Mode": h.lane.mode,
            "ServiceType": h.lane.service,
            "Direction": h.lane.direction,
            "CustomerCode": h.cust.code,
            "OriginCode": h.lane.origin,
            "DestinationCode": h.lane.dest,
            "BookedDateLocal": h.booked.isoformat(),
            "ATDLocalDate": h.atd.isoformat() if visible(h.atd, h.atd_lag, snap_day) else "",
            "CurrentETALocalDate": eta_at(h, snap_day).isoformat(),
            "ATALocalDate": h.ata.isoformat() if visible(h.ata, h.ata_lag, snap_day) else "",
            "DeliveryDateLocal": h.delivery.isoformat() if visible(h.delivery, h.del_lag, snap_day) else "",
            "IsCancelled": "1" if cancelled else "0",
            "CancelledAtLocal": h.cancelled_at.isoformat() if cancelled else "",
            "AllocatedFCLTEU": str(h.teu) if h.teu else "",
            "AirChargeableKg": str(h.air_kg) if h.air_kg else "",
            "ConfirmedPromiseLocalDate": "",
        })
    return rows


def finance_rows(houses, custs_by_code, period: int, first_sep_export: bool) -> list[dict]:
    rows = []
    unlinked = 0
    for h in houses:
        for f in h.fin:
            if f.period != period:
                continue
            linked = True
            if first_sep_export and period == 202609 and f.line_class == "DirectCost" \
                    and f.recognition is not None and unlinked < 2 and h.lane.branch == "CHI" \
                    and f.txn_currency != "USD":
                linked = False
                unlinked += 1
            cur = f.txn_currency
            rate = 1.0 if cur == "USD" else FX_TO_USD[cur][f.period]
            amt_txn = f.amount_usd if cur == "USD" else r2(f.amount_usd / rate)
            rows.append({
                "CompanyCode": COMPANY,
                "FinanceLineID": f.line_id,
                "SourceLedgerLineID": "GL" + f.line_id[2:],
                "AllocationID": f.alloc_id,
                "FinanceJobID": h.job_id if linked else "",
                "ShipmentID": h.shipment_id if linked else "",
                "BranchCode": h.lane.branch,
                "CustomerCode": h.cust.code,
                "ReportingCustomerID": custs_by_code[h.cust.code].reporting_id,
                "Mode": h.lane.mode,
                "OriginCode": h.lane.origin,
                "DestinationCode": h.lane.dest,
                "FinancePeriodYM": str(f.period),
                "PostingDateLocal": f.posting.isoformat(),
                "RecognitionDateLocal": f.recognition.isoformat() if f.recognition else "",
                "LineClass": f.line_class,
                "AmountTxn": f"{amt_txn:.2f}",
                "TxnCurrency": cur,
                "AmountLocal": f"{f.amount_usd:.2f}",
                "LocalCurrency": "USD",
                "AmountReport": f"{f.amount_usd:.2f}",
                "ReportCurrency": "USD",
                "FXBasis": "USD" if cur == "USD" else "CW period rate (MODEL)",
                "FXRateDateLocal": "" if cur == "USD" else date(f.period // 100, f.period % 100, 1).isoformat(),
            })
    rows.sort(key=lambda r: r["FinanceLineID"])
    return rows


def ar_rows(ar_items, houses_by_invoice, custs_by_code, asof: date) -> list[dict]:
    rows = []
    for it in ar_items:
        if it.doc_date > asof:
            continue
        paid = sum(a for d, a in it.payments if d <= asof)
        open_amt = r2(it.amount - paid)
        if abs(open_amt) < 0.005:
            continue
        if it.doc_type == "RCP":
            cust, branch = it.customer, "HOU"
        else:
            h = houses_by_invoice[it.doc_no[3:]]
            cust, branch = h.cust.code, h.lane.branch
        rows.append({
            "CompanyCode": COMPANY, "ARItemID": it.item_id, "DocumentNo": it.doc_no,
            "DocumentType": it.doc_type, "CustomerCode": cust, "BranchCode": branch,
            "DocumentDateLocal": it.doc_date.isoformat(), "DueDateLocal": it.due_date.isoformat(),
            "OpenAmountTxn": f"{open_amt:.2f}", "TxnCurrency": "USD",
            "OpenAmountLocal": f"{open_amt:.2f}", "LocalCurrency": "USD",
            "OpenAmountReport": f"{open_amt:.2f}", "ReportCurrency": "USD",
            "FXBasis": "USD", "FXRateDateLocal": "",
        })
    return rows


def job_rows(houses, asof: date) -> list[dict]:
    rows = []
    for h in houses:
        if not in_scope(h) or h.booked > asof:
            continue
        cancelled = h.cancelled_at is not None and h.cancelled_at <= asof
        ops = h.delivery if (h.delivery and h.delivery + timedelta(days=h.del_lag) <= asof) else None
        closed = h.close_date if (h.close_date and h.close_date <= asof and ops) else None
        rows.append({
            "CompanyCode": COMPANY, "FinanceJobID": h.job_id, "BranchCode": h.lane.branch,
            "IsOperationallyComplete": "1" if ops else "0",
            "OpsCompletedDateLocal": ops.isoformat() if ops else "",
            "IsFinanciallyClosed": "1" if closed else "0",
            "FinancialClosedDateLocal": closed.isoformat() if closed else "",
            "IsCancelled": "1" if cancelled else "0",
            "CancelledAtLocal": h.cancelled_at.isoformat() if cancelled else "",
        })
    return rows


def unbilled_rows(houses, asof: date) -> list[dict]:
    rows = []
    for h in houses:
        if h.cancelled_at or h.recognition is None:
            continue
        if h.recognition <= asof < h.invoice_date:
            bal = r2(sum(f.amount_usd for f in h.fin
                         if f.line_class == "Revenue" and f.recognition is not None))
            rows.append({
                "CompanyCode": COMPANY, "UnbilledItemID": f"UB{h.num:06d}{asof:%m%d}",
                "FinanceJobID": h.job_id, "ShipmentID": h.shipment_id, "BranchCode": h.lane.branch,
                "CustomerCode": h.cust.code, "BalanceClass": "RecognizedUnbilledRevenue",
                "BalanceAsOfLocalDate": asof.isoformat(),
                "BalanceTxn": f"{bal:.2f}", "TxnCurrency": "USD",
                "BalanceLocal": f"{bal:.2f}", "LocalCurrency": "USD",
                "BalanceReport": f"{bal:.2f}", "ReportCurrency": "USD",
                "FXBasis": "USD", "FXRateDateLocal": "",
            })
    return rows


def customer_rows(custs, asof: date) -> list[dict]:
    rows = []
    for c in custs:
        if c.first_active > asof:
            continue
        rows.append({"CompanyCode": COMPANY, "CustomerCode": c.code,
                     "ReportingCustomerID": c.reporting_id, "CustomerName": c.name,
                     "Segment": c.segment, "IsApproved": "1" if c.approved else "0",
                     "MasterAsOfLocalDate": asof.isoformat()})
    return rows


# --------------------------------------------------------------------------
# Writing files and manifests
# --------------------------------------------------------------------------
CONTROL_COLS = ["ExportSetID", "ExpectedFileName", "SourceKind", "CompanyScope", "ScopeID",
                "ScopeDefinitionID", "DataClass", "ReportAsOfLocalDate", "SourceAsOfUTC",
                "ExportedAtUTC", "ReportTimeZone", "FinancePeriodYM", "IsComplete", "ExpectedRows",
                "ControlHouseCount", "ControlFCLTEU", "ControlAirKg", "ControlRevenueUSD",
                "ControlDirectCostUSD", "ControlGPUSD", "ControlPositiveARUSD",
                "ControlNegativeARUSD", "ControlUnbilledUSD", "ControlBasisRef"]


def stamp(dt_local: datetime) -> str:
    return dt_local.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def iso_utc(dt_local: datetime) -> str:
    return dt_local.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_csv(path: Path, rows: list[dict], cols: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\r\n")
        w.writeheader()
        w.writerows(rows)


def control_row(set_id, fname, kind, rows, asof_local: date, src: datetime, exp: datetime,
                period: str = "") -> dict:
    c = {k: "" for k in CONTROL_COLS}
    c.update({"ExportSetID": set_id, "ExpectedFileName": fname, "SourceKind": kind,
              "CompanyScope": COMPANY, "ScopeID": SCOPE_ID, "ScopeDefinitionID": SCOPE_DEF,
              "DataClass": DATA_CLASS, "ReportAsOfLocalDate": asof_local.isoformat(),
              "SourceAsOfUTC": iso_utc(src), "ExportedAtUTC": iso_utc(exp),
              "ReportTimeZone": TZ_NAME, "FinancePeriodYM": period, "IsComplete": "1",
              "ExpectedRows": str(len(rows)),
              "ControlBasisRef": "MODEL generator totals (independent source in LIVE)"})
    if kind == "E01":
        c["ControlHouseCount"] = str(len(rows))
        c["ControlFCLTEU"] = str(sum(int(r["AllocatedFCLTEU"] or 0) for r in rows))
        c["ControlAirKg"] = str(sum(int(r["AirChargeableKg"] or 0) for r in rows))
    if kind == "E02":
        rev = sum(float(r["AmountReport"]) for r in rows if r["LineClass"] == "Revenue")
        cost = sum(float(r["AmountReport"]) for r in rows if r["LineClass"] == "DirectCost")
        c["ControlRevenueUSD"] = f"{rev:.2f}"
        c["ControlDirectCostUSD"] = f"{cost:.2f}"
        c["ControlGPUSD"] = f"{rev - cost:.2f}"
    if kind == "E03":
        c["ControlPositiveARUSD"] = f"{sum(max(float(r['OpenAmountReport']), 0) for r in rows):.2f}"
        c["ControlNegativeARUSD"] = f"{sum(min(float(r['OpenAmountReport']), 0) for r in rows):.2f}"
    if kind == "E05":
        c["ControlUnbilledUSD"] = f"{sum(float(r['BalanceReport']) for r in rows):.2f}"
    return c


def ct_dt(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), tzinfo=CT)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="model_data")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    out = Path(args.out)
    inbox = out / "inbox_sequence"
    inbox.mkdir(parents=True, exist_ok=True)
    for p in inbox.glob("*.csv"):
        p.unlink()

    rng = random.Random(args.seed)
    custs, houses, ar_items = simulate(rng)
    custs_by_code = {c.code: c for c in custs}
    houses_by_invoice = {f"{h.num:06d}": h for h in houses}

    e01_cols = list(shipments_rows(houses, LAST_EXPORT)[0].keys())
    written = 0

    def export_set(set_id, files, asof, src_dt):
        """files: list of (kind, name_core, rows, cols, period)"""
        nonlocal written
        exp_dt = src_dt + timedelta(minutes=4)
        ctrl = []
        for kind, core, rows, cols, period in files:
            fname = f"{core}_ASOF_{stamp(src_dt)}.csv"
            write_csv(inbox / fname, rows, cols)
            ctrl.append(control_row(set_id, fname, kind, rows, asof, src_dt, exp_dt, period))
            written += 1
        write_csv(inbox / f"CW_ExportControls_{SCOPE_ID}_ASOF_{stamp(src_dt)}.csv", ctrl, CONTROL_COLS)
        written += 1

    # Daily shipment snapshots, weekdays 06:00 Central
    d = PILOT_START
    while d <= LAST_EXPORT:
        if d.weekday() < 5 and d not in HOLIDAYS:
            rows = shipments_rows(houses, d)
            export_set(f"DLY-{d:%Y%m%d}", [("E01", f"CW_Shipments_{SCOPE_ID}", rows, e01_cols, "")],
                       d, ct_dt(d, 6, 0))
        d += timedelta(days=1)

    # Month-end sets, as of the last day, extracted 00:30 Central on the first day after
    for p in REPORT_PERIODS:
        me = month_end(p)
        src = ct_dt(me + timedelta(days=1), 0, 30)
        e03 = ar_rows(ar_items, houses_by_invoice, custs_by_code, me)
        e04 = job_rows(houses, me)
        e05 = unbilled_rows(houses, me)
        e06 = customer_rows(custs, me)
        export_set(f"MEND-{p}", [
            ("E03", f"CW_AROpen_{SCOPE_ID}_D{me:%Y%m%d}", e03, list(ar_rows(ar_items, houses_by_invoice, custs_by_code, date(2026, 10, 31))[0].keys()), ""),
            ("E04", f"CW_JobStatus_{SCOPE_ID}_D{me:%Y%m%d}", e04, list(e04[0].keys()), ""),
            ("E05", f"CW_Unbilled_{SCOPE_ID}_D{me:%Y%m%d}", e05, list(unbilled_rows(houses, date(2026, 10, 31))[0].keys()), ""),
            ("E06", f"CW_Customers_{SCOPE_ID}", e06, list(e06[0].keys()), ""),
        ], me, src)

    # Finance sets at close (working day 4), 06:15 Central; September is re-exported on Oct. 8
    fin_cols = list(finance_rows(houses, custs_by_code, 202610, False)[0].keys())
    for p in REPORT_PERIODS:
        close = CLOSE_DATE[p]
        rows = finance_rows(houses, custs_by_code, p, first_sep_export=True)
        export_set(f"FIN-{p}-1", [("E02", f"CW_Finance_{SCOPE_ID}_P{p}", rows, fin_cols, str(p))],
                   month_end(p), ct_dt(close, 6, 15))
    rows = finance_rows(houses, custs_by_code, 202609, first_sep_export=False)
    export_set("FIN-202609-2", [("E02", f"CW_Finance_{SCOPE_ID}_P202609", rows, fin_cols, "202609")],
               month_end(202609), ct_dt(date(2026, 10, 8), 6, 15))

    # Trade-lane map as shipped reference data
    with (out / "TradeLaneMap_MODEL.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\r\n")
        w.writerow(["OriginCode", "DestinationCode", "Mode", "TradeLane"])
        w.writerows(TRADE_LANE_MAP)
    print(f"houses simulated: {len(houses)}; files written: {written}")


if __name__ == "__main__":
    main()
