#!/usr/bin/env python3
"""
Every Number Has a Home - reference calculation B (SQLite), Beta edition

An independent second calculation of the twelve CEO measures. It loads the
MODEL export files into an in-memory SQLite database and computes every
measure in SQL, without sharing code with reference calculation A (pandas).

Usage:
    python3 reference_sqlite.py --data ./model_data --compare ./reference_results/reference_pandas.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from pathlib import Path

PERIODS = {  # period: (cutoff, preparation time in UTC used for source selection)
    202608: ("2026-08-31", "2026-09-04T14:00:00Z"),
    202609: ("2026-09-30", "2026-10-06T14:00:00Z"),
    202610: ("2026-10-31", "2026-11-05T15:00:00Z"),
}
TOLERANCE_DAYS = 1      # MODEL policy P04
CLOSE_DAYS = 10         # MODEL policy P08


def load(con: sqlite3.Connection, table: str, path: Path, extra: dict) -> None:
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return
    cols = list(rows[0].keys()) + list(extra.keys())
    con.execute(f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(c + ' TEXT' for c in cols)})")
    con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(cols))})",
                    [[r[c] for c in rows[0].keys()] + list(extra.values()) for r in rows])


def build(data_dir: Path) -> sqlite3.Connection:
    inbox = data_dir / "inbox_sequence"
    con = sqlite3.connect(":memory:")
    for f in sorted(inbox.glob("CW_ExportControls_*.csv")):
        load(con, "manifest", f, {})
    for kind, table in [("E01", "snap"), ("E02", "fin"), ("E03", "ar"), ("E04", "job"), ("E05", "unbilled"), ("E06", "cust")]:
        for fname, src, asof in con.execute(
                "SELECT ExpectedFileName, SourceAsOfUTC, ReportAsOfLocalDate FROM manifest WHERE SourceKind=?", (kind,)).fetchall():
            load(con, table, inbox / fname, {"SrcFile": fname, "SrcAsOf": src, "SrcLocalDate": asof})
    return con


def one(con, sql, **p):
    return con.execute(sql, p).fetchone()[0]


def kpis(con: sqlite3.Connection, period: int) -> dict:
    cutoff, prep = PERIODS[period]
    ym = f"{period // 100:04d}-{period % 100:02d}"
    e01 = one(con, "SELECT ExpectedFileName FROM manifest WHERE SourceKind='E01' AND SourceAsOfUTC<=:prep "
                   "ORDER BY SourceAsOfUTC DESC LIMIT 1", prep=prep)
    e01src = one(con, "SELECT SourceAsOfUTC FROM manifest WHERE ExpectedFileName=:f", f=e01)
    e02 = one(con, "SELECT ExpectedFileName FROM manifest WHERE SourceKind='E02' AND FinancePeriodYM=:p "
                   "AND ExportedAtUTC<=:prep ORDER BY ExportedAtUTC DESC LIMIT 1", p=str(period), prep=prep)
    mend = {k: one(con, "SELECT ExpectedFileName FROM manifest WHERE ExportSetID=:s AND SourceKind=:k",
                   s=f"MEND-{period}", k=k) for k in ("E03", "E04", "E05", "E06")}
    p = dict(e01=e01, e01src=e01src, e02=e02, cutoff=cutoff, ym=ym, ar=mend["E03"], job=mend["E04"],
             ub=mend["E05"], cu=mend["E06"])
    dep = ("FROM snap WHERE SrcFile=:e01 AND ATDLocalDate<>'' AND substr(ATDLocalDate,1,7)=:ym "
           "AND ATDLocalDate<=:cutoff AND NOT (IsCancelled='1' AND CancelledAtLocal<=:cutoff)")
    k = {}
    k["KPI01"] = one(con, "SELECT COUNT(*) " + dep, **p)
    rev = one(con, "SELECT SUM(CAST(AmountReport AS REAL)) FROM fin WHERE SrcFile=:e02 AND LineClass='Revenue'", **p)
    cost = one(con, "SELECT SUM(CAST(AmountReport AS REAL)) FROM fin WHERE SrcFile=:e02 AND LineClass='DirectCost'", **p)
    k["KPI02"], k["KPI03"] = round(rev, 2), round(rev - cost, 2)
    k["KPI04"] = (rev - cost) / rev if rev > 0 else None
    k["KPI05"] = one(con, "SELECT COALESCE(SUM(CAST(AllocatedFCLTEU AS INTEGER)),0) " + dep + " AND ServiceType='FCL'", **p)
    k["KPI06"] = one(con, "SELECT COALESCE(SUM(CAST(AirChargeableKg AS INTEGER)),0) " + dep + " AND Mode='AIR'", **p)

    promise = f"""
      WITH firstobs AS (
        SELECT ShipmentID, CurrentETALocalDate AS BaseETA, SrcLocalDate AS ObsDate,
               ROW_NUMBER() OVER (PARTITION BY ShipmentID ORDER BY SrcAsOf) AS rn
        FROM snap WHERE SrcAsOf <= :e01src),
      cohort AS (
        SELECT s.*, f.BaseETA, f.ObsDate FROM snap s
        JOIN firstobs f ON f.ShipmentID = s.ShipmentID AND f.rn = 1
        WHERE s.SrcFile = :e01 AND substr(f.BaseETA,1,7) = :ym AND f.BaseETA <= :cutoff
          AND NOT (s.IsCancelled = '1' AND s.CancelledAtLocal < f.BaseETA)),
      measurable AS (
        SELECT * FROM cohort WHERE ATDLocalDate = '' OR ObsDate <= ATDLocalDate)
      SELECT (SELECT COUNT(*) FROM cohort),
             (SELECT COUNT(*) FROM measurable),
             (SELECT COUNT(*) FROM measurable WHERE ATALocalDate <> ''
                AND julianday(ATALocalDate) <= julianday(BaseETA) + {TOLERANCE_DAYS})"""
    coh, mea, met = con.execute(promise, p).fetchone()
    k["KPI07"] = met / mea if mea else None
    k["KPI07_num"], k["KPI07_den"], k["KPI07_cohort"] = met, mea, coh

    k["KPI08"] = round(one(con, "SELECT SUM(CAST(OpenAmountReport AS REAL)) FROM ar WHERE SrcFile=:ar", **p), 2)
    pos, over = con.execute("""
        SELECT SUM(CASE WHEN CAST(OpenAmountReport AS REAL) > 0 THEN CAST(OpenAmountReport AS REAL) END),
               SUM(CASE WHEN CAST(OpenAmountReport AS REAL) > 0
                         AND julianday(:cutoff) - julianday(DueDateLocal) > 30
                        THEN CAST(OpenAmountReport AS REAL) END)
        FROM ar WHERE SrcFile = :ar""", p).fetchone()
    k["KPI09"] = (over or 0) / pos if pos else None

    k["KPI10"] = one(con, """
        WITH g AS (
          SELECT CASE WHEN f.ReportingCustomerID <> '' AND c.IsApproved = '1'
                      THEN f.ReportingCustomerID ELSE 'UNAPPROVED:' || f.CustomerCode END AS grp,
                 SUM(CAST(f.AmountReport AS REAL)) AS amt
          FROM fin f LEFT JOIN cust c ON c.CustomerCode = f.CustomerCode AND c.SrcFile = :cu
          WHERE f.SrcFile = :e02 AND f.LineClass = 'Revenue' GROUP BY grp),
        r AS (SELECT amt, ROW_NUMBER() OVER (ORDER BY amt DESC) AS rn FROM g WHERE amt > 0)
        SELECT SUM(CASE WHEN rn <= 10 THEN amt ELSE 0 END) / SUM(amt) FROM r""", **p)
    k["KPI11"] = round(one(con, "SELECT COALESCE(SUM(CAST(BalanceReport AS REAL)),0) FROM unbilled WHERE SrcFile=:ub", **p), 2)

    late, due = con.execute(f"""
        WITH j AS (
          SELECT FinancialClosedDateLocal AS closed,
                 date(OpsCompletedDateLocal, '+{CLOSE_DAYS} days') AS deadline
          FROM job WHERE SrcFile = :job AND IsCancelled <> '1' AND OpsCompletedDateLocal <> '')
        SELECT SUM(CASE WHEN closed = '' OR closed > deadline THEN 1 ELSE 0 END), COUNT(*)
        FROM j WHERE substr(deadline,1,7) = :ym AND deadline <= :cutoff""", p).fetchone()
    k["KPI12"] = late / due if due else None
    k["KPI12_num"], k["KPI12_den"] = late, due
    return k


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="model_data")
    ap.add_argument("--compare", default="")
    args = ap.parse_args()
    con = build(Path(args.data))
    res = {p: kpis(con, p) for p in PERIODS}
    ok = True
    if args.compare:
        ref = json.loads(Path(args.compare).read_text())
        for p, k in res.items():
            for name, v in k.items():
                a = ref[str(p)]["kpi"].get(name)
                same = (a is None and v is None) or (a is not None and v is not None and abs(float(a) - float(v)) < 0.005)
                ok &= same
                print(f"{p} {name:12s} pandas={a!s:>22s} sqlite={v!s:>22s} {'OK' if same else 'DIFFERENT'}")
    print("ALL MATCH" if ok else "MISMATCH FOUND")


if __name__ == "__main__":
    main()
