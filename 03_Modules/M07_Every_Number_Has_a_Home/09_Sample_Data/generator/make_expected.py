#!/usr/bin/env python3
"""Expected results that ship with the sample data (09_Sample_Data/expected_results)."""
import csv, json, shutil
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "model_data" / "inbox_sequence"
OUT = ROOT / "model_data" / "expected_results"
PACKS = ROOT / "claude_pack_model"
STEPS = [("Step_1_through_2026-09-04", "2026-09-04T11:15:00Z"),
         ("Step_2_through_2026-10-06", "2026-10-06T11:15:00Z"),
         ("Step_3_through_2026-11-05", "2026-11-05T12:15:00Z")]

def step_of(asof):
    for name, cut in STEPS:
        if asof <= cut:
            return name
    raise ValueError(asof)

rows = []
for f in sorted(INBOX.glob("CW_ExportControls_*.csv")):
    c = pd.read_csv(f, dtype=str, keep_default_na=False)
    asof = c.SourceAsOfUTC.iloc[0]
    rows.append({"SourceAsOfUTC": asof, "Seq": 0, "FileName": f.name, "Kind": "E07", "ExportSetID": c.ExportSetID.iloc[0],
                 "DataRows": len(c)})
    for i, r in enumerate(c.itertuples(), 1):
        n = sum(1 for _ in open(INBOX / r.ExpectedFileName, encoding="utf-8")) - 1
        assert n == int(r.ExpectedRows), r.ExpectedFileName
        rows.append({"SourceAsOfUTC": r.SourceAsOfUTC, "Seq": i, "FileName": r.ExpectedFileName, "Kind": r.SourceKind,
                     "ExportSetID": r.ExportSetID, "DataRows": n})
seq = pd.DataFrame(rows).sort_values(["SourceAsOfUTC", "ExportSetID", "Seq"]).reset_index(drop=True)
seq.insert(0, "Step", seq.SourceAsOfUTC.map(step_of))
seq.insert(1, "Order", range(1, len(seq) + 1))
seq["ExpectedStatus"] = "Accepted"
OUT.mkdir(parents=True, exist_ok=True)
seq[["Step", "Order", "FileName", "Kind", "ExportSetID", "SourceAsOfUTC", "DataRows", "ExpectedStatus"]].to_csv(
    OUT / "sequence_import_expected.csv", index=False, lineterminator="\r\n")

kpi = []
for rid in ("RPT-202608-01", "RPT-202609-01", "RPT-202610-01"):
    for r in csv.DictReader(open(PACKS / rid / "01_KPI_Summary.csv", encoding="utf-8")):
        kpi.append({"ReportID": rid, "KPI_ID": r["KPI_ID"], "Label": r["Label"], "Value": r["Value"],
                    "DisplayValue": r["DisplayValue"], "DisplayPriorValue": r["DisplayPriorValue"],
                    "DisplayChange": r["DisplayChange"], "Status": r["Status"], "StatusReason": r["StatusReason"],
                    "Numerator": r["Numerator"], "Denominator": r["Denominator"], "Coverage": r["Coverage"]})
pd.DataFrame(kpi).to_csv(OUT / "kpi_expected.csv", index=False, lineterminator="\r\n")

y = pd.read_csv(ROOT / "reference_results" / "reference_yield.csv")
y["ReportID"] = y.Report
# displays come from the unrounded ratios (no double rounding), half away from zero
from decimal import Decimal, ROUND_HALF_UP
def hu(x, q):
    return Decimal(repr(float(x))).quantize(Decimal(q), rounding=ROUND_HALF_UP)
yv = y.GPClosed / y.VolumeClosed
cv = y.VolumeClosed / y.VolumeDeparted
y["DisplayYield"] = [("$%s" % hu(v, "1") if m == "DET01" else "$%s" % hu(v, "0.01")) if v == v else "" for v, m in zip(yv, y.Measure)]
y["DisplayCoverage"] = ["%s%%" % hu(c * 100, "0.1") for c in cv]
y["Yield"] = yv.round(4)
y["Coverage"] = cv.round(4)
y["Status"] = "Not rated"
y["StatusReason"] = "no target set"
y[["ReportID", "Measure", "CohortYM", "HousesDeparted", "HousesClosed", "VolumeDeparted", "VolumeClosed", "Coverage",
   "GPClosed", "Yield", "DisplayYield", "DisplayCoverage", "Status", "StatusReason"]].to_csv(
    OUT / "yield_expected.csv", index=False, lineterminator="\r\n")

dst = OUT / "claude_pack_expected"
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(PACKS, dst)
print(seq.groupby("Step").agg(files=("FileName", "count")).to_string())
print(seq.Kind.value_counts().to_string())
print(pd.read_csv(OUT / "yield_expected.csv")[["ReportID", "Measure", "CohortYM", "DisplayYield", "DisplayCoverage"]].to_string(index=False))
