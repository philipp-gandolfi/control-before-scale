#!/usr/bin/env python3
"""
Every Number Has a Home - reference calculation A (pandas), Beta edition

Reads the MODEL export files exactly as CargoVault would receive them and
computes the twelve CEO measures and the main detail views for each report
period. A second, independent calculation in SQLite (reference_sqlite.py)
must produce the same twelve values.

Usage:
    python3 reference_kpis.py --data ./model_data --out ./reference_results
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

CT = ZoneInfo("America/Chicago")
REPORT_PERIODS = [202608, 202609, 202610]
CLOSE_DATE = {202608: date(2026, 9, 4), 202609: date(2026, 10, 6), 202610: date(2026, 11, 5)}
PREP_TIME = {p: datetime.combine(d, datetime.min.time(), tzinfo=CT).replace(hour=9) for p, d in CLOSE_DATE.items()}
JOB_CLOSE_DAYS = 10          # MODEL policy P08
ARRIVAL_TOLERANCE_DAYS = 1   # MODEL policy P04: arrived no later than the day after the first ETA
SMALL_GROUP_MIN = 5          # MODEL policy P11 (Claude Pack only)


def month_end(p: int) -> date:
    y, m = divmod(p, 100)
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return nxt - timedelta(days=1)


def prior(p: int) -> int:
    y, m = divmod(p, 100)
    return (y - 1) * 100 + 12 if m == 1 else p - 1


def load_controls(inbox: Path) -> pd.DataFrame:
    frames = [pd.read_csv(f, dtype=str, keep_default_na=False) for f in sorted(inbox.glob("CW_ExportControls_*.csv"))]
    c = pd.concat(frames, ignore_index=True)
    c["SourceAsOf"] = pd.to_datetime(c["SourceAsOfUTC"], utc=True)
    c["ExportedAt"] = pd.to_datetime(c["ExportedAtUTC"], utc=True)
    return c


def read(inbox: Path, name: str) -> pd.DataFrame:
    return pd.read_csv(inbox / name, dtype=str, keep_default_na=False)


def to_date(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s.replace("", None), format="%Y-%m-%d")


def compute(data_dir: Path) -> dict:
    inbox = data_dir / "inbox_sequence"
    ctrl = load_controls(inbox)
    lane_map = pd.read_csv(data_dir / "TradeLaneMap_MODEL.csv", dtype=str)
    results = {}

    # All daily shipment snapshots, in source order
    e01_files = ctrl[ctrl.SourceKind == "E01"].sort_values("SourceAsOf")
    snaps = []
    for _, r in e01_files.iterrows():
        df = read(inbox, r.ExpectedFileName)
        df["SnapSourceAsOf"] = r.SourceAsOf
        df["SnapLocalDate"] = pd.Timestamp(r.ReportAsOfLocalDate)
        snaps.append(df)
    allsnap = pd.concat(snaps, ignore_index=True)
    allsnap["CurrentETA"] = to_date(allsnap["CurrentETALocalDate"])

    published = {}
    for p in REPORT_PERIODS:
        cutoff = pd.Timestamp(month_end(p))
        prep = pd.Timestamp(PREP_TIME[p])
        # ---- source selection (what the controller would pick in a Draft report)
        e01_sel = e01_files[e01_files.SourceAsOf <= prep].iloc[-1]
        mend = ctrl[ctrl.ExportSetID == f"MEND-{p}"].set_index("SourceKind")
        fin = ctrl[(ctrl.SourceKind == "E02") & (ctrl.FinancePeriodYM == str(p)) & (ctrl.ExportedAt <= prep)]
        fin_sel = fin.sort_values("ExportedAt").iloc[-1]

        e01 = read(inbox, e01_sel.ExpectedFileName)
        for c in ["ATDLocalDate", "ATALocalDate", "CurrentETALocalDate", "CancelledAtLocal", "DeliveryDateLocal"]:
            e01[c.replace("LocalDate", "").replace("Local", "")] = to_date(e01[c])
        e01["TEU"] = pd.to_numeric(e01["AllocatedFCLTEU"].replace("", None))
        e01["Kg"] = pd.to_numeric(e01["AirChargeableKg"].replace("", None))
        e02 = read(inbox, fin_sel.ExpectedFileName)
        e02["Amt"] = e02["AmountReport"].astype(float)
        e03 = read(inbox, mend.loc["E03", "ExpectedFileName"])
        e03["Amt"] = e03["OpenAmountReport"].astype(float)
        e03["Due"] = to_date(e03["DueDateLocal"])
        e04 = read(inbox, mend.loc["E04", "ExpectedFileName"])
        e04["Ops"] = to_date(e04["OpsCompletedDateLocal"])
        e04["Closed"] = to_date(e04["FinancialClosedDateLocal"])
        e05 = read(inbox, mend.loc["E05", "ExpectedFileName"])
        e05["Amt"] = e05["BalanceReport"].astype(float)
        e06 = read(inbox, mend.loc["E06", "ExpectedFileName"])

        in_month = lambda s: (s.dt.year * 100 + s.dt.month) == p
        valid = ~((e01.IsCancelled == "1") & (e01.CancelledAt <= cutoff))
        dep = e01[valid & in_month(e01.ATD) & (e01.ATD <= cutoff)]

        k = {}
        k["KPI01"] = int(len(dep))
        rev = e02.loc[e02.LineClass == "Revenue", "Amt"].sum()
        cost = e02.loc[e02.LineClass == "DirectCost", "Amt"].sum()
        k["KPI02"] = round(rev, 2)
        k["KPI03"] = round(rev - cost, 2)
        k["KPI04"] = (rev - cost) / rev if rev > 0 else None
        k["KPI05"] = int(dep.loc[dep.ServiceType == "FCL", "TEU"].sum())
        k["KPI06"] = int(dep.loc[dep.Mode == "AIR", "Kg"].sum())

        # ---- KPI07 arrival by first observed ETA
        hist = allsnap[allsnap.SnapSourceAsOf <= e01_sel.SourceAsOf].sort_values("SnapSourceAsOf")
        first = hist.drop_duplicates("ShipmentID", keep="first")[["ShipmentID", "CurrentETA", "SnapLocalDate"]]
        first.columns = ["ShipmentID", "BaselineETA", "BaselineObserved"]
        pr = e01.merge(first, on="ShipmentID", how="left")
        cohort = pr[in_month(pr.BaselineETA) & (pr.BaselineETA <= cutoff)]
        cohort = cohort[~((cohort.IsCancelled == "1") & (cohort.CancelledAt < cohort.BaselineETA))]
        # Measurable: the first ETA was recorded on or before the departure day
        # (a house that has not departed yet was necessarily observed before departure)
        measurable = cohort[cohort.ATD.isna() | (cohort.BaselineObserved <= cohort.ATD)]
        tol = pd.Timedelta(days=ARRIVAL_TOLERANCE_DAYS)
        met = measurable[measurable.ATA.notna() & (measurable.ATA <= measurable.BaselineETA + tol)]
        k["KPI07"] = len(met) / len(measurable) if len(measurable) else None
        k["KPI07_num"], k["KPI07_den"] = int(len(met)), int(len(measurable))
        k["KPI07_cohort"] = int(len(cohort))
        k["KPI07_coverage"] = len(measurable) / len(cohort) if len(cohort) else None

        # ---- AR
        k["KPI08"] = round(e03["Amt"].sum(), 2)
        pos = e03[e03.Amt > 0]
        over30 = pos[(cutoff - pos.Due).dt.days > 30]
        k["KPI09"] = over30.Amt.sum() / pos.Amt.sum() if pos.Amt.sum() > 0 else None
        k["KPI09_num"], k["KPI09_den"] = round(over30.Amt.sum(), 2), round(pos.Amt.sum(), 2)

        # ---- KPI10 top-10 share of positive net customer revenue
        r = e02[e02.LineClass == "Revenue"].copy()
        appr = e06.set_index("CustomerCode")
        r["Group"] = r.apply(lambda x: x.ReportingCustomerID if (x.ReportingCustomerID and appr.loc[x.CustomerCode, "IsApproved"] == "1")
                             else "UNAPPROVED:" + x.CustomerCode, axis=1)
        g = r.groupby("Group").Amt.sum()
        gp = g[g > 0].sort_values(ascending=False)
        k["KPI10"] = gp.head(10).sum() / gp.sum() if gp.sum() > 0 else None
        k["KPI10_groups"] = int(len(gp))

        # ---- KPI11 recognized unbilled revenue
        k["KPI11"] = round(e05.Amt.sum(), 2)

        # ---- KPI12 late financial job close
        jobs = e04[(e04.IsCancelled != "1") & e04.Ops.notna()].copy()
        jobs["Deadline"] = jobs.Ops + pd.Timedelta(days=JOB_CLOSE_DAYS)
        jc = jobs[in_month(jobs.Deadline) & (jobs.Deadline <= cutoff)]
        late = jc[jc.Closed.isna() | (jc.Closed > jc.Deadline)]
        k["KPI12"] = len(late) / len(jc) if len(jc) else None
        k["KPI12_num"], k["KPI12_den"] = int(len(late)), int(len(jc))

        # ---- detail views
        det = {}
        e02m = e02.copy()
        e02m["Signed"] = e02m.apply(lambda x: x.Amt if x.LineClass == "Revenue" else -x.Amt, axis=1)
        br = e02m.groupby("BranchCode").agg(Revenue=("Amt", lambda s: s[e02m.loc[s.index, "LineClass"] == "Revenue"].sum()),
                                           GP=("Signed", "sum"))
        br["Margin"] = br.GP / br.Revenue
        br["Departed"] = dep.groupby("BranchCode").size()
        pc = measurable.groupby("BranchCode").size()
        pm = met.groupby("BranchCode").size()
        br["ArrivalByFirstETA"] = (pm / pc)
        br["LateClose"] = late.groupby("BranchCode").size() / jc.groupby("BranchCode").size()
        br["Unbilled"] = e05.groupby("BranchCode").Amt.sum()
        det["branches"] = br.fillna(0).round(4).reset_index().to_dict("records")

        lm = lane_map.copy()
        e02l = e02m.merge(lm, on=["OriginCode", "DestinationCode", "Mode"], how="left")
        e02l["TradeLane"] = e02l["TradeLane"].fillna("Unmapped: " + e02l.OriginCode + "-" + e02l.DestinationCode)
        ln = e02l.groupby(["TradeLane", "Mode"]).agg(Revenue=("Amt", lambda s: s[e02l.loc[s.index, "LineClass"] == "Revenue"].sum()),
                                                    GP=("Signed", "sum"))
        ln["Margin"] = ln.GP / ln.Revenue
        mm = measurable.merge(lm, on=["OriginCode", "DestinationCode", "Mode"], how="left")
        mm["TradeLane"] = mm["TradeLane"].fillna("Unmapped: " + mm.OriginCode + "-" + mm.DestinationCode)
        mm["Met"] = mm.ATA.notna() & (mm.ATA <= mm.BaselineETA + tol)
        lp = mm.groupby(["TradeLane", "Mode"]).agg(Measured=("Met", "size"), Met=("Met", "sum"))
        ln = ln.join(lp, how="outer").fillna(0)
        ln["ArrivalByFirstETA"] = ln.Met / ln.Measured.replace(0, float("nan"))
        det["lanes"] = ln.round(4).reset_index().sort_values("GP", ascending=False).to_dict("records")

        cu = e02m.groupby("CustomerCode").agg(Revenue=("Amt", lambda s: s[e02m.loc[s.index, "LineClass"] == "Revenue"].sum()),
                                             GP=("Signed", "sum"))
        cu["Margin"] = cu.GP / cu.Revenue
        ar_c = e03.groupby("CustomerCode").Amt.sum()
        od_c = over30.groupby("CustomerCode").Amt.sum()
        pos_c = pos.groupby("CustomerCode").Amt.sum()
        cu = cu.join(ar_c.rename("OpenAR"), how="outer").join(od_c.rename("Over30"), how="outer").join(pos_c.rename("PositiveAR"), how="outer").fillna(0)
        cu["Over30Share"] = cu.Over30 / cu.PositiveAR.replace(0, float("nan"))
        det["customers"] = cu.round(4).reset_index().sort_values("Revenue", ascending=False).to_dict("records")

        buckets = {"Not yet due": (None, 0), "1-30 days": (1, 30), "31-60 days": (31, 60), "61-90 days": (61, 90), "Over 90 days": (91, None)}
        pos_dpd = (cutoff - pos.Due).dt.days
        aging = {}
        for name, (lo, hi) in buckets.items():
            m = pd.Series(True, index=pos.index)
            if lo is not None:
                m &= pos_dpd >= lo
            else:
                m &= pos_dpd <= 0
            if hi is not None and lo is not None:
                m &= pos_dpd <= hi
            aging[name] = round(pos.loc[m, "Amt"].sum(), 2)
        aging["Credits and unapplied receipts"] = round(e03.loc[e03.Amt < 0, "Amt"].sum(), 2)
        det["ar_aging"] = aging

        q = {}
        q["unapproved_customer_houses_departed"] = int(dep.CustomerCode.isin(e06.loc[e06.IsApproved == "0", "CustomerCode"]).sum())
        q["finance_lines_without_house_link"] = int((e02.ShipmentID == "").sum())
        q["departed_without_baseline_before_departure"] = int(len(cohort) - len(measurable))
        q["negative_gp_houses_in_period"] = int((e02m[e02m.ShipmentID != ""].groupby("ShipmentID").Signed.sum() < 0).sum())
        q["credit_note_lines_in_period"] = int(((e02.LineClass == "Revenue") & (e02.Amt < 0)).sum())
        q["unmapped_lane_revenue_lines"] = int(e02l.TradeLane.str.startswith("Unmapped").sum())
        det["quality"] = q

        results[p] = {"kpi": k, "detail": det,
                      "sources": {"E01": e01_sel.ExpectedFileName, "E02": fin_sel.ExpectedFileName,
                                  "E03": mend.loc["E03", "ExpectedFileName"], "E04": mend.loc["E04", "ExpectedFileName"],
                                  "E05": mend.loc["E05", "ExpectedFileName"], "E06": mend.loc["E06", "ExpectedFileName"]}}
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="model_data")
    ap.add_argument("--out", default="reference_results")
    args = ap.parse_args()
    res = compute(Path(args.data))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "reference_pandas.json").write_text(json.dumps(res, indent=2, default=str))
    rows = []
    for p, r in res.items():
        for kk, v in r["kpi"].items():
            rows.append({"PeriodYM": p, "Measure": kk, "Value": v})
    pd.DataFrame(rows).to_csv(out / "reference_pandas_kpis.csv", index=False)
    for p, r in res.items():
        print(p, json.dumps(r["kpi"], default=str))


if __name__ == "__main__":
    main()
