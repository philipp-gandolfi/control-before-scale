#!/usr/bin/env python3
"""
Every Number Has a Home - reference Claude Pack (Beta edition)

Builds the nine Claude Pack files for each released MODEL report, exactly as
CargoVault's "Export Claude Pack" is specified to do. Used as the expected
result for the pilot test and as the input for the example letter.

Usage:
    python3 make_claude_pack.py --data ./model_data --out ./claude_pack_model
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, str(Path(__file__).parent))
import reference_kpis as ref                      # noqa: E402
from model_targets import TARGETS, status, fmt   # noqa: E402

MIN_HOUSES = 5
RELEASED = {202608: "2026-09-04 10:00 CT", 202609: "2026-10-06 10:00 CT", 202610: "2026-11-05 10:00 CT"}
DEFINITIONS = {
    "KPI01": ("Departed house shipments", "Number of valid house shipments whose main-carriage departure (ATD) falls in the month.", "ATD month", "COO"),
    "KPI02": ("Recognized revenue", "Revenue recognized in the finance period, in USD, from the approved CargoWise finance report, credit notes included.", "Finance period", "CFO"),
    "KPI03": ("Gross profit", "Recognized revenue minus recognized direct cost, accruals included, for the same finance period.", "Finance period", "CFO"),
    "KPI04": ("Gross margin", "Gross profit divided by recognized revenue; not rated when revenue is zero or negative.", "Finance period", "CFO"),
    "KPI05": ("Departed FCL TEU", "TEU allocated to valid FCL house shipments that departed in the month, counted once per house.", "ATD month", "COO"),
    "KPI06": ("Departed air chargeable weight", "Chargeable weight of valid air house shipments that departed in the month, counted once per house.", "ATD month", "COO"),
    "KPI07": ("Arrival by first observed ETA", "Share of measurable house shipments due in the month that arrived no later than one day after their first ETA; a due house without an arrival counts as late.", "Month of first ETA, up to cutoff", "COO"),
    "KPI08": ("Net open trade receivables", "Signed open trade receivables in USD at cutoff, after payments, credit notes and unapplied receipts.", "Cutoff", "CFO"),
    "KPI09": ("Share of receivables more than 30 days past due", "Positive open receivables more than 30 days past due divided by all positive open receivables at cutoff.", "Cutoff", "CFO"),
    "KPI10": ("Top-10 customer share of revenue", "Revenue of the ten largest reporting customers divided by the revenue of all reporting customers with positive revenue in the finance period.", "Finance period", "CFO"),
    "KPI11": ("Recognized unbilled revenue", "Revenue already recognized but not yet invoiced at cutoff, from the approved unbilled report.", "Cutoff", "CFO"),
    "KPI12": ("Late financial job close rate", "Share of finance jobs whose close deadline (operations complete plus 10 calendar days) fell in the month and that were not closed by that deadline.", "Deadline month, up to cutoff", "Controller"),
}
MESSAGES = {
    "DQ-101": "Customer code not approved in the customer master.",
    "DQ-102": "Finance line without a house link.",
    "DQ-103": "First ETA recorded after departure; the house is not measurable.",
    "DQ-104": "Lane not in the trade-lane map.",
    "DQ-105": "ETA passed, no arrival recorded.",
    "BX-201": "House with negative gross profit.",
    "BX-202": "Credit note issued in the period.",
    "BX-203": "Customer margin below the watch level.",
    "BX-204": "Customer receivables more than 30 days past due above the watch level.",
}


def hu(x, n=0):
    """Round half away from zero from the exact decimal text of the float, as CargoVault (VBA) does."""
    q = Decimal(1).scaleb(-n)
    d = Decimal(repr(abs(float(x)))).quantize(q, rounding=ROUND_HALF_UP)
    return float(-d if float(x) < 0 else d)


def disp(v, kind):
    if v == "" or v is None or v != v:
        return ""
    if kind == "usd":
        v = hu(v, 0)
        return f"-${abs(v):,.0f}" if v < 0 else f"${v:,.0f}"
    if kind == "pct":          # value already in percent units, one decimal
        return f"{hu(v, 1):.1f}%"
    if kind == "frac":         # value is a fraction
        return f"{hu(float(v) * 100, 1):.1f}%"
    return f"{hu(v, 0):,.0f}"


def add_display(header, rows, spec):
    """Append a DisplayX column for every column X in spec ({column: kind})."""
    idx = [(header.index(c), k) for c, k in spec.items()]
    header = header + ["Display" + c for c in spec]
    rows = [r + [disp(r[i], k) for i, k in idx] for r in rows]
    return header, rows


def write(path: Path, header: list[str], rows: list[list], spec=None) -> None:
    if spec:
        header, rows = add_display(header, rows, spec)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\r\n")
        w.writerow(header)
        w.writerows(rows)


def pct1(x):
    return "" if x is None or x != x else hu(x * 100, 1)


def money(x):
    return "" if x is None or x != x else hu(x, 2)


def rawv(kid, v):
    """Raw value as CargoVault writes it: money to the cent, ratios to six decimals, counts as integers."""
    if v is None or v != v:
        return ""
    unit = TARGETS[kid][1]
    if unit == "usd":
        return money(v)
    if unit == "pct":
        return hu(v, 6)
    return int(v)


def build(data_dir: Path, out_dir: Path) -> None:
    res = ref.compute(data_dir)
    inbox = data_dir / "inbox_sequence"
    lane_map = pd.read_csv(data_dir / "TradeLaneMap_MODEL.csv", dtype=str)
    periods = sorted(res)
    for p in periods:
        rid = f"RPT-{p}-01"
        k = res[p]["kpi"]
        src = res[p]["sources"]
        pp = ref.prior(p)
        kp = res[pp]["kpi"] if pp in res else None
        cutoff = ref.month_end(p)
        folder = out_dir / rid
        suppress_notes = []

        # 01 KPI summary
        rows = []
        cov_full = {}
        for kid, (label, unit, better, target, watch) in TARGETS.items():
            v = k[kid]
            cov = k.get("KPI07_coverage") if kid == "KPI07" else None
            cov_full[kid] = cov
            st = status(kid, v, cov)
            pv = kp[kid] if kp else None
            if pv is None or v is None:
                ch, chu, dch = "", "", ""
            elif unit == "pct":
                ch, chu = hu((v - pv) * 100, 1), "points"
                dch = f"{ch:+.1f} pts"
            else:
                ch, chu = hu((v / pv - 1) * 100, 1), "percent"
                dch = f"{ch:+.1f}%"
            num = den = ""
            if kid in ("KPI07", "KPI12"):
                num, den = k[f"{kid}_num"], k[f"{kid}_den"]
            if kid == "KPI09":
                num, den = k["KPI09_num"], k["KPI09_den"]
            rows.append([kid, label, unit, rawv(kid, v), fmt(kid, v),
                         rawv(kid, pv), fmt(kid, pv) if pv is not None else "",
                         ch, chu, dch, "" if target is None else target, "" if watch is None else watch, better,
                         st.split(" (")[0], st[st.find("(") + 1:-1] if "(" in st else "",
                         num, den, "" if cov is None else hu(cov, 4), DEFINITIONS[kid][2]])
        write(folder / "01_KPI_Summary.csv",
              ["KPI_ID", "Label", "Unit", "Value", "DisplayValue", "PriorValue", "DisplayPriorValue", "Change",
               "ChangeUnit", "DisplayChange", "Target", "WatchLevel", "Better", "Status", "StatusReason",
               "Numerator", "Denominator", "Coverage", "Basis"], rows,
              spec=None)
        # display columns for numerator, denominator and coverage
        hdr = ["KPI_ID", "Label", "Unit", "Value", "DisplayValue", "PriorValue", "DisplayPriorValue", "Change",
               "ChangeUnit", "DisplayChange", "Target", "WatchLevel", "Better", "Status", "StatusReason",
               "Numerator", "Denominator", "Coverage", "Basis"]
        extra = []
        for r in rows:
            kind = "usd" if r[0] == "KPI09" else "count"
            # coverage display from the unrounded value, never from the rounded cell
            extra.append(r + [disp(r[15], kind), disp(r[16], kind), disp(cov_full[r[0]], "frac")])
        write(folder / "01_KPI_Summary.csv", hdr + ["DisplayNumerator", "DisplayDenominator", "DisplayCoverage"], extra)

        # 02 trend (released reports up to this one)
        trend = []
        for q in [x for x in periods if x <= p]:
            for kid in TARGETS:
                v = res[q]["kpi"][kid]
                cov = res[q]["kpi"].get("KPI07_coverage") if kid == "KPI07" else None
                trend.append([q, f"RPT-{q}-01", kid, TARGETS[kid][0], rawv(kid, v),
                              fmt(kid, v), status(kid, v, cov).split(" (")[0]])
        write(folder / "02_Trend.csv", ["PeriodYM", "ReportID", "KPI_ID", "Label", "Value", "DisplayValue", "Status"], trend)

        # Shared detail frames
        e01 = pd.read_csv(inbox / src["E01"], dtype=str, keep_default_na=False)
        e02 = pd.read_csv(inbox / src["E02"], dtype=str, keep_default_na=False)
        e02["Amt"] = e02.AmountReport.astype(float)
        e02["Signed"] = e02.apply(lambda r: r.Amt if r.LineClass == "Revenue" else -r.Amt, axis=1)
        det = res[p]["detail"]

        # 03 branches
        br = []
        for b in det["branches"]:
            br.append([b["BranchCode"], int(b["Departed"]), money(b["Revenue"]), money(b["GP"]),
                       pct1(b["GP"] / b["Revenue"] if b["Revenue"] else None),
                       money(b["Unbilled"])])
        promise = branch_counts(inbox, res, p)
        rows = []
        for r in br:
            m = promise.get(r[0], {})
            rows.append(r[:5] + [m.get("measured", 0), m.get("met", 0), m.get("jobs_due", 0), m.get("jobs_late", 0)] + [r[5]])
        write(folder / "03_Branch_Summary.csv",
              ["BranchCode", "DepartedShipments", "Revenue", "GrossProfit", "GrossMarginPct", "ArrivalsMeasured",
               "ArrivalsOnTime", "JobsDue", "JobsClosedLate", "UnbilledRevenue"], rows,
              spec={"Revenue": "usd", "GrossProfit": "usd", "GrossMarginPct": "pct", "UnbilledRevenue": "usd"})

        # 04 trade lanes, with small-group merge
        e02l = e02.merge(lane_map, on=["OriginCode", "DestinationCode", "Mode"], how="left")
        e02l["TradeLane"] = e02l.TradeLane.fillna("Unmapped lane")
        houses = e02l[e02l.ShipmentID != ""].groupby(["TradeLane", "Mode"]).ShipmentID.nunique()
        lanes = {(l["TradeLane"] if not l["TradeLane"].startswith("Unmapped") else "Unmapped lane", l["Mode"]): l for l in det["lanes"]}
        rows, other = [], {"h": 0, "rev": 0.0, "gp": 0.0, "mea": 0, "met": 0, "n": 0}
        for (tl, mode), l in sorted(lanes.items(), key=lambda x: -x[1]["GP"]):
            h = int(houses.get((tl, mode), 0))
            if h < MIN_HOUSES and l["Measured"] < MIN_HOUSES:
                other["h"] += h; other["rev"] += l["Revenue"]; other["gp"] += l["GP"]
                other["mea"] += int(l["Measured"]); other["met"] += int(l["Met"]); other["n"] += 1
                continue
            rows.append([tl, mode, h, money(l["Revenue"]), money(l["GP"]), pct1(l["GP"] / l["Revenue"] if l["Revenue"] else None),
                         int(l["Measured"]), int(l["Met"])])
        if other["n"]:
            if other["h"] >= MIN_HOUSES or other["mea"] >= MIN_HOUSES:
                rows.append(["Other lanes", "mixed", other["h"], money(other["rev"]), money(other["gp"]),
                             pct1(other["gp"] / other["rev"] if other["rev"] else None), other["mea"], other["met"]])
                suppress_notes.append(f"04_Trade_Lane_Summary.csv: {other['n']} small lane{'s' if other['n'] != 1 else ''} merged into 'Other lanes'")
            else:
                suppress_notes.append(f"04_Trade_Lane_Summary.csv: {other['n']} small lane{'s' if other['n'] != 1 else ''} suppressed")
        write(folder / "04_Trade_Lane_Summary.csv",
              ["TradeLane", "Mode", "HousesWithRevenue", "Revenue", "GrossProfit", "GrossMarginPct",
               "ArrivalsMeasured", "ArrivalsOnTime"], rows,
              spec={"Revenue": "usd", "GrossProfit": "usd", "GrossMarginPct": "pct"})

        # 05 customers: reporting codes only, at least five contributing houses
        e06 = pd.read_csv(inbox / src["E06"], dtype=str, keep_default_na=False).set_index("CustomerCode")
        rv = e02[e02.ShipmentID != ""].copy()
        rv["Group"] = rv.CustomerCode.map(lambda c: e06.loc[c, "ReportingCustomerID"] if (c in e06.index and e06.loc[c, "IsApproved"] == "1" and e06.loc[c, "ReportingCustomerID"]) else "UNAPPROVED")
        g = rv.groupby("Group").agg(Houses=("ShipmentID", "nunique"),
                                    Revenue=("Amt", lambda s: s[rv.loc[s.index, "LineClass"] == "Revenue"].sum()),
                                    GP=("Signed", "sum"))
        e03 = pd.read_csv(inbox / src["E03"], dtype=str, keep_default_na=False)
        e03["Amt"] = e03.OpenAmountReport.astype(float)
        e03["Group"] = e03.CustomerCode.map(lambda c: e06.loc[c, "ReportingCustomerID"] if (c in e06.index and e06.loc[c, "IsApproved"] == "1" and e06.loc[c, "ReportingCustomerID"]) else "UNAPPROVED")
        pos = e03[e03.Amt > 0].copy()
        pos["Over30"] = ((pd.Timestamp(cutoff) - pd.to_datetime(pos.DueDateLocal)).dt.days > 30)
        g = g.join(pos.groupby("Group").Amt.sum().rename("PositiveAR"), how="left")
        g = g.join(pos[pos.Over30].groupby("Group").Amt.sum().rename("Over30AR"), how="left").fillna(0)
        g = g.sort_values("Revenue", ascending=False)
        rows, oth = [], g[g.Houses < MIN_HOUSES]
        for grp, r in g[g.Houses >= MIN_HOUSES].iterrows():
            rows.append([grp, int(r.Houses), money(r.Revenue), money(r.GP), pct1(r.GP / r.Revenue if r.Revenue else None),
                         money(r.PositiveAR), money(r.Over30AR)])
        if len(oth):
            if oth.Houses.sum() >= MIN_HOUSES:
                rows.append(["OTHER", int(oth.Houses.sum()), money(oth.Revenue.sum()), money(oth.GP.sum()),
                             pct1(oth.GP.sum() / oth.Revenue.sum() if oth.Revenue.sum() else None),
                             money(oth.PositiveAR.sum()), money(oth.Over30AR.sum())])
                suppress_notes.append(f"05_Customer_Summary.csv: {len(oth)} customer{'s' if len(oth) != 1 else ''} with fewer than {MIN_HOUSES} houses merged into 'OTHER'")
            else:
                suppress_notes.append(f"05_Customer_Summary.csv: {len(oth)} small customer{'s' if len(oth) != 1 else ''} suppressed")
        write(folder / "05_Customer_Summary.csv",
              ["ReportingCustomer", "Houses", "Revenue", "GrossProfit", "GrossMarginPct", "PositiveOpenAR",
               "ARMoreThan30DaysPastDue"], rows,
              spec={"Revenue": "usd", "GrossProfit": "usd", "GrossMarginPct": "pct", "PositiveOpenAR": "usd",
                    "ARMoreThan30DaysPastDue": "usd"})

        # 06 receivables and unbilled
        rows = [["AR aging, positive items", b, money(v), ""] for b, v in det["ar_aging"].items() if b != "Credits and unapplied receipts"]
        rows.append(["AR credits and unapplied receipts", "All", money(det["ar_aging"]["Credits and unapplied receipts"]), ""])
        e05 = pd.read_csv(inbox / src["E05"], dtype=str, keep_default_na=False)
        e05["Amt"] = e05.BalanceReport.astype(float)
        for b, grp in e05.groupby("BranchCode"):
            rows.append(["Unbilled revenue by branch", b, money(grp.Amt.sum()), len(grp)])
        write(folder / "06_AR_Unbilled_Summary.csv", ["Section", "Item", "AmountUSD", "Items"], rows,
              spec={"AmountUSD": "usd"})

        # 07 quality summary
        q = quality_counts(inbox, res, p, e01, e02, e06, g)
        write(folder / "07_Quality_Summary.csv", ["Code", "Count", "Message"],
              [[c, q[c], MESSAGES[c]] for c in MESSAGES])

        # 08 definitions and targets
        write(folder / "08_Definitions_and_Targets.csv",
              ["KPI_ID", "Label", "FullName", "Definition", "Basis", "Owner", "Better", "Target", "WatchLevel", "EffectiveFrom"],
              [[kid, TARGETS[kid][0], *DEFINITIONS[kid][:2], DEFINITIONS[kid][2], DEFINITIONS[kid][3], TARGETS[kid][2],
                "" if TARGETS[kid][3] is None else TARGETS[kid][3], "" if TARGETS[kid][4] is None else TARGETS[kid][4],
                "2026-08-01"] for kid in TARGETS])

        # 00 manifest (written last)
        files = sorted(x.name for x in folder.glob("0[1-8]_*.csv"))
        man = [["ReportID", rid], ["DataClass", "MODEL"], ["PeriodYM", p], ["CutoffLocalDate", cutoff.isoformat()],
               ["ReleasedAtLocal", RELEASED[p]], ["ReleasedByRole", "CFO"],
               ["DefinitionSet", "MODEL definitions effective 2026-08-01"], ["TargetSet", "MODEL targets effective 2026-08-01"],
               ["Sources", "; ".join(src[k2] for k2 in sorted(src))]]
        for fname in files:
            with (folder / fname).open(encoding="utf-8") as fh:
                n = sum(1 for _ in fh) - 1
            man.append([f"File {fname}", f"{n} rows"])
        for note in suppress_notes:
            man.append(["Suppression", note])
        write(folder / "00_Pack_Manifest.csv", ["Item", "Value"], man)
    print("packs written:", ", ".join(f"RPT-{p}-01" for p in periods))


def branch_counts(inbox, res, p):
    """Arrivals measured/met and jobs due/late per branch, from the same rules as the reference."""
    src = res[p]["sources"]
    cutoff = pd.Timestamp(ref.month_end(p))
    out = {}
    e04 = pd.read_csv(inbox / src["E04"], dtype=str, keep_default_na=False)
    e04 = e04[(e04.IsCancelled != "1") & (e04.OpsCompletedDateLocal != "")].copy()
    e04["dl"] = pd.to_datetime(e04.OpsCompletedDateLocal) + timedelta(days=ref.JOB_CLOSE_DAYS)
    jc = e04[(e04.dl.dt.year * 100 + e04.dl.dt.month == p) & (e04.dl <= cutoff)].copy()
    closed = pd.to_datetime(jc.FinancialClosedDateLocal.replace("", None))
    jc["late"] = closed.isna() | (closed > jc.dl)
    for b, grp in jc.groupby("BranchCode"):
        out.setdefault(b, {}).update({"jobs_due": len(grp), "jobs_late": int(grp.late.sum())})
    m = res[p]["detail"].get("_measurable_by_branch")
    # Recompute arrivals per branch with the reference rules
    ctrl = ref.load_controls(inbox)
    e01_files = ctrl[ctrl.SourceKind == "E01"].sort_values("SourceAsOf")
    sel = e01_files[e01_files.ExpectedFileName == src["E01"]].iloc[0]
    hist = []
    for _, r in e01_files[e01_files.SourceAsOf <= sel.SourceAsOf].iterrows():
        d = pd.read_csv(inbox / r.ExpectedFileName, dtype=str, keep_default_na=False,
                        usecols=["ShipmentID", "CurrentETALocalDate"])
        d["Obs"] = pd.Timestamp(r.ReportAsOfLocalDate)
        hist.append(d)
    first = pd.concat(hist).drop_duplicates("ShipmentID", keep="first")
    e01 = pd.read_csv(inbox / src["E01"], dtype=str, keep_default_na=False).merge(first, on="ShipmentID", suffixes=("", "_first"))
    e01["Base"] = pd.to_datetime(e01.CurrentETALocalDate_first)
    e01["ATD"] = pd.to_datetime(e01.ATDLocalDate.replace("", None))
    e01["ATA"] = pd.to_datetime(e01.ATALocalDate.replace("", None))
    e01["Canc"] = pd.to_datetime(e01.CancelledAtLocal.replace("", None))
    c = e01[(e01.Base.dt.year * 100 + e01.Base.dt.month == p) & (e01.Base <= cutoff)]
    c = c[~((c.IsCancelled == "1") & (c.Canc < c.Base))]
    mea = c[c.ATD.isna() | (c.Obs <= c.ATD)]
    met = mea[mea.ATA.notna() & (mea.ATA <= mea.Base + pd.Timedelta(days=ref.ARRIVAL_TOLERANCE_DAYS))]
    for b, grp in mea.groupby("BranchCode"):
        out.setdefault(b, {}).update({"measured": len(grp), "met": int((grp.index.isin(met.index)).sum())})
    return out


def quality_counts(inbox, res, p, e01, e02, e06, cust_groups):
    det = res[p]["detail"]["quality"]
    cutoff = pd.Timestamp(ref.month_end(p))
    lane_map = pd.read_csv(inbox.parent / "TradeLaneMap_MODEL.csv", dtype=str)
    q = {}
    unapproved = set(e06[e06.IsApproved == "0"].index)
    dep = e01[(e01.ATDLocalDate.str[:7] == f"{p // 100}-{p % 100:02d}")]
    q["DQ-101"] = int(dep.CustomerCode.isin(unapproved).sum())
    q["DQ-102"] = int((e02.ShipmentID == "").sum())
    q["DQ-103"] = int(det["departed_without_baseline_before_departure"])
    keys = set(zip(lane_map.OriginCode, lane_map.DestinationCode, lane_map.Mode))
    q["DQ-104"] = int(sum(1 for _, r in dep.iterrows() if (r.OriginCode, r.DestinationCode, r.Mode) not in keys))
    eta = pd.to_datetime(e01.CurrentETALocalDate.replace("", None))
    q["DQ-105"] = int(((eta <= cutoff) & (e01.ATALocalDate == "") & (e01.IsCancelled != "1") & (e01.ATDLocalDate != "")).sum())
    reg = e02[e02.RecognitionDateLocal != ""]
    gp = reg.groupby("ShipmentID").Signed.sum()
    q["BX-201"] = int((gp[gp.index != ""] < 0).sum())
    q["BX-202"] = int(((e02.LineClass == "Revenue") & (e02.Amt < 0)).sum())
    g = cust_groups
    q["BX-203"] = int(((g.Revenue >= 5000) & ((g.GP / g.Revenue) < TARGETS["KPI04"][4])).sum())
    q["BX-204"] = int(((g.PositiveAR >= 5000) & ((g.Over30AR / g.PositiveAR.replace(0, float("nan"))) > TARGETS["KPI09"][4])).sum())
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="model_data")
    ap.add_argument("--out", default="claude_pack_model")
    args = ap.parse_args()
    build(Path(args.data), Path(args.out))


if __name__ == "__main__":
    main()
