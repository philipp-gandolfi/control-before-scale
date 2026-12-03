"""Synthetic SAMPLE exports and the sample config for the Touchless Engine (BK06). Not Kinward Freight data."""
from __future__ import annotations

import csv
import json
import os

NAMES = ["data/BK06_SAMPLE_cw1_jobs_2026-W49.csv", "data/BK06_SAMPLE_cw1_events_2026-W49.csv",
         "data/BK06_touchless_config.json"]
STEPS = ["Order intake", "Rate", "Carrier booking", "Documents", "Status", "Customs data", "Invoice", "Cost match"]
# JobRef, ProductGroup, CohortDate, pattern (A auto, M person, B both, U no event, X blank user, N not applicable)
JOBS = [
 ("SAMPLE-0001", "SEA-GC", "11/30/2026", "AAAAAAAA"),
 ("SAMPLE-0002", "SEA-GC", "12/01/2026", "AMAAAAAA"),
 ("SAMPLE-0003", "SEA-GC", "12/01/2026", "ABAAAMAA"),
 ("SAMPLE-0004", "SEA-GC", "2026-12-03", "AAUAAAAA"),
 ("SAMPLE-0005", "AIR-GC", "12/04/2026", "MMAAAAAM"),
 ("SAMPLE-0006", "AIR-GC", "12/06/2026", "AAAXAAAA"),
 ("SAMPLE-0007", "BROKERAGE", "12/02/2026", "AANAMAAA"),
 ("SAMPLE-0008", "BROKERAGE", "12/05/2026", "MANMAAUA"),
 ("SAMPLE-0009", "PROJECT", "12/02/2026", "MMMAMMAM"),
 ("SAMPLE-0010", "PROJECT", "12/03/2026", "MAMUMMAA"),
 ("SAMPLE-0011", "SEA-GC", "11/27/2026", "MMMMMMMM"),
 ("SAMPLE-0012", "AIR-GC", "12/07/2026", "MMMMMMMM"),
]
AUTO = ["EADAPTOR", "workflow", "RATEFEED"]
PEOPLE = ["USER07", "USER12", "USER03"]
def write(data_dir: str) -> None:
    out = data_dir
    with open(os.path.join(out, "BK06_SAMPLE_cw1_jobs_2026-W49.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["JobRef", "BranchCode", "ProductGroup", "CohortDate", "SkipSteps"])
        for ref, prod, d, pat in JOBS:
            skips = "|".join(STEPS[i] for i, c in enumerate(pat) if c == "N")
            w.writerow([ref, "HOU-01", prod, d, skips])
    with open(os.path.join(out, "BK06_SAMPLE_cw1_events_2026-W49.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["JobRef", "Step", "UserCode", "EventTime"])
        for k, (ref, _prod, _day, pat) in enumerate(JOBS):
            for i, c in enumerate(pat):
                t = f"2026-12-0{1 + (k % 6)}T{8 + i:02d}:15:00"
                if c in "AB":
                    w.writerow([ref, STEPS[i], AUTO[(k + i) % 3], t])
                if c in "MB":
                    w.writerow([ref, STEPS[i], PEOPLE[(k + i) % 3], t])
                if c == "X":
                    w.writerow([ref, STEPS[i], "", t])
        w.writerow(["SAMPLE-0099", "Rate", "EADAPTOR", "2026-12-02T09:00:00"])
    cfg = {
        "_read_me": ("SAMPLE values. The CargoWise Specialist replaces automation_users with Kinward Freight's CW1 service accounts"
                     " and product_map with Kinward Freight's own product groups, as agreed in the measurement contract."),
        "automation_users": ["EADAPTOR", "WORKFLOW", "RATEFEED"],
        "product_map": {"SEA-GC": "GeneralCargo", "AIR-GC": "GeneralCargo", "PROJECT": "Project", "BROKERAGE": "Other"},
        "branch_map": {},
        "product_skip_steps": {},
        "date_format": "%m/%d/%Y",
        "unknown_warn_pct": 5
    }
    with open(os.path.join(out, "BK06_touchless_config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
