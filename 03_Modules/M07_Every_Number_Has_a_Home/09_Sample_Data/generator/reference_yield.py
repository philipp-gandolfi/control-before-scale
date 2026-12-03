#!/usr/bin/env python3
"""DET01 / DET02 reference: gross profit per FCL TEU and per air chargeable kg, closed jobs.

Cohort: houses that departed (ATD) in a month. Included: houses whose finance job is
financially closed at the report cutoff (E04 as of cutoff). Gross profit: all finance
lines of those houses in every finance period up to the report period, using the latest
finance export of each period accepted before the report was prepared.
"""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import reference_kpis as ref

def yields(data_dir: Path, report_p: int):
    inbox = data_dir / "inbox_sequence"
    res = ref.compute(data_dir)
    src = res[report_p]["sources"]
    ctrl = ref.load_controls(inbox)
    prep = pd.Timestamp(ref.PREP_TIME[report_p])
    fins = []
    for p in [x for x in ref.REPORT_PERIODS if x <= report_p]:
        f = ctrl[(ctrl.SourceKind == "E02") & (ctrl.FinancePeriodYM == str(p)) & (ctrl.ExportedAt <= prep)].sort_values("ExportedAt").iloc[-1]
        d = pd.read_csv(inbox / f.ExpectedFileName, dtype=str, keep_default_na=False)
        fins.append(d)
    fin = pd.concat(fins)
    fin["A"] = fin.AmountReport.astype(float)
    fin["S"] = fin.apply(lambda r: r.A if r.LineClass == "Revenue" else -r.A, axis=1)
    gp = fin[fin.ShipmentID != ""].groupby("ShipmentID").S.sum()
    e01 = pd.read_csv(inbox / src["E01"], dtype=str, keep_default_na=False)
    e04 = pd.read_csv(inbox / src["E04"], dtype=str, keep_default_na=False)
    closed = set(e04[(e04.IsFinanciallyClosed == "1") & (e04.IsCancelled != "1")].FinanceJobID)
    e01 = e01[(e01.ATDLocalDate != "") & (e01.IsCancelled != "1")].copy()
    e01["P"] = e01.ATDLocalDate.str[:4].astype(int) * 100 + e01.ATDLocalDate.str[5:7].astype(int)
    out = []
    for p in [x for x in ref.REPORT_PERIODS if x <= report_p]:
        c = e01[e01.P == p]
        for det, mask, vol in (("DET01", c.ServiceType == "FCL", "AllocatedFCLTEU"), ("DET02", c.Mode == "AIR", "AirChargeableKg")):
            g = c[mask].copy()
            g["V"] = g[vol].replace("", "0").astype(float)
            cl = g[g.FinanceJobID.isin(closed)]
            v_all, v_cl = g.V.sum(), cl.V.sum()
            gp_cl = gp.reindex(cl.ShipmentID).fillna(0).sum()
            out.append({"Report": f"RPT-{report_p}-01", "Measure": det, "CohortYM": p, "HousesDeparted": len(g),
                        "HousesClosed": len(cl), "VolumeDeparted": v_all, "VolumeClosed": v_cl,
                        "Coverage": v_cl / v_all if v_all else None, "GPClosed": round(gp_cl, 2),
                        "Yield": gp_cl / v_cl if v_cl else None})
    return out

if __name__ == "__main__":
    rows = []
    for rp in ref.REPORT_PERIODS:
        rows += yields(Path("model_data"), rp)
    df = pd.DataFrame(rows)
    Path("reference_results").mkdir(exist_ok=True)
    df.to_csv("reference_results/reference_yield.csv", index=False)
    pd.set_option("display.width", 200)
    print(df.round(4).to_string(index=False))
