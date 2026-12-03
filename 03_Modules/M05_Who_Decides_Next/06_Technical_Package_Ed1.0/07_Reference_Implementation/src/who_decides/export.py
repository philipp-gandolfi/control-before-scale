"""Working files for the desk, generated from the canon and the replay.

The CSV files open in Excel (UTF-8 with a byte-order mark). The build script
copies them to 04_Working_Files and 05_Working_Files; the tests check that the
copies are byte-identical to a fresh generation.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from . import canon
from .scenario import replay

BLANK = ""


def _csv(header: list, rows: list) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def _limit(value) -> str:
    return BLANK if value is None else f"{value:,}"


def build_files() -> dict:
    """Return {file name: bytes} for every working file."""
    files = {}
    rights = canon.load("decision_rights")["rows"]
    files["Decision_Rights_Matrix.csv"] = _csv(
        ["ID", "Moment", "Decides", "Deputy", "Limit (MODEL)", "Limit USD (MODEL)", "Your limit",
         "Evidence that closes", "Escalate to", "Never combined with", "Window"],
        [[r["id"], r["moment"], r["decides"], r["deputy"], r["limit"], _limit(r["limit_usd"]), BLANK,
          r["evidence"], r["escalate"], r["never_with"], r["window"]] for r in rights])

    roster = canon.load("roster")
    files["Roster_MODEL.csv"] = _csv(
        ["Mandate", "Scope", "Primary", "Deputy", "Limit", "Review", "Critical", "Window"],
        [[m["kind"], m["scope"], m["holder"], m["deputy"] or BLANK, _limit(m["limit_usd"]), m["review"],
          "yes" if m["critical"] else "no", m["window"]] for m in roster["mandates"]])
    files["Roster_Blank.csv"] = _csv(
        ["Mandate", "Scope", "Primary", "Deputy", "Limit", "Review", "Critical", "Window"],
        [[m["kind"], m["scope"], BLANK, BLANK, BLANK, BLANK, "yes" if m["critical"] else "no", BLANK]
         for m in roster["mandates"]])

    events = canon.load("events")
    case = canon.load("case")
    files["Handover_Checklist.csv"] = _csv(
        ["Key", "Item", "MODEL value", "Read back by receiver (yes/no)"],
        [[c["key"], c["text"], case["handover_values"].get(c["key"], "Named on the roster"), BLANK]
         for c in events["handover_checklist"]])

    cases = canon.load("acceptance_cases")["cases"]
    files["Acceptance_Cases.csv"] = _csv(
        ["ID", "Case", "Reviewer", "Expected observation", "Evidence", "Week zero", "MODEL steps", "MODEL tests",
         "Result in Kinward Freight's test company", "Evidence reference", "Date", "Status"],
        [[c["id"], c["title"], c["reviewer"], c["expected"], c["evidence"], " ".join(c["week_zero"]),
          " ".join(c["model_steps"]), " ".join(c["tests"]), BLANK, BLANK, BLANK, "OPEN"] for c in cases])

    demos = canon.load("week_zero")["demos"]
    files["Week_Zero_Demonstrations.csv"] = _csv(
        ["ID", "Question", "Proof", "Fallback", "Owner", "Cases", "Edition and environment observed",
         "Demonstrated by", "Positive case", "Negative case", "Result", "Evidence", "Date"],
        [[d["id"], d["question"], d["proof"], d["fallback"], d["owner"], d["cases"], BLANK, BLANK, BLANK, BLANK,
          "OPEN", BLANK, BLANK] for d in demos])

    measures = canon.load("scorecard")["measures"]
    files["Baseline_Scorecard.csv"] = _csv(
        ["ID", "Measure", "Definition", "Source", "Denominator", "Class", "Direction", "Baseline",
         "Midpoint", "Day 90", "Finance verified"],
        [[m["id"], m["measure"], m["definition"], m["source"], m["denominator"], m["class"], m["direction"],
          "OPEN", BLANK, BLANK, BLANK] for m in measures])

    backlog = canon.load("backlog")["items"]
    files["Automation_Backlog.csv"] = _csv(
        ["ID", "Item", "Trigger", "Input", "Output", "Authority", "Evidence", "Due-time rule", "Retry",
         "Exception goes to", "Support owner"],
        [[b["id"], b["item"], b["trigger"], b["input"], b["output"], b["authority"], b["evidence"], b["due"],
          b["retry"], b["exception_to"], b["support"]] for b in backlog])

    world = replay()
    files["MODEL_Shipment_Trace.csv"] = _csv(
        ["Step", "Local time", "Desk", "Scene", "Actor", "Action", "Expected", "Outcome", "What happens",
         "Customer sees"],
        [[r.step, r.local, r.desk, r.scene, r.actor, r.action, r.expected, r.outcome, r.what, r.customer_sees]
         for r in world.trace])

    profiles = canon.load("profiles")
    files["Job_Profile_Mapping.csv"] = _csv(
        ["No.", "Profile", "Global family", "Markers", "Combinable locally", "Never combined with",
         "Separate mandates", "Pilot changes", "Recruiting example"],
        [[p["n"], p["title"], p["global_family"], "; ".join(p["markers"]), p["combinable"], p["never_with"],
          "; ".join(p["mandates"]), " ".join(p["changes"]) or BLANK, p["recruiting_example"]]
         for p in profiles["profiles"]])
    files["Job_Evaluation_Worksheet.csv"] = _csv(
        ["No.", "Profile", "Local recruiting title", "Employing entity", "Reporting line", "Current grade",
         "Level selected", "Hours", "Languages", "Desk", "Mandates held", "Deputy", "Numeric limits",
         "Incompatible duties checked", "Local HR consultation needed", "Casework evidence", "Reviewer", "Date"],
        [[p["n"], p["title"]] + [BLANK] * 16 for p in profiles["profiles"]])

    gaps = canon.load("integration_gaps")["gaps"]
    files["Integration_Gaps.csv"] = _csv(
        ["ID", "Operating rule", "CargoWise proposition", "Limit", "Manual control in the pilot", "Test", "Status"],
        [[g["id"], g["rule"], g["proposition"], g["limit"], g["control"], g["test"], g["status"]] for g in gaps])

    points = canon.load("open_points")["items"]
    files["Open_Points.csv"] = _csv(
        ["ID", "Open point", "Owner", "By", "Blocks", "Status"],
        [[p["id"], p["point"], p["owner"], p["by"], p["blocks"], "OPEN"] for p in points])

    decisions = canon.load("decisions")["decisions"]
    files["Decision_Register.csv"] = _csv(
        ["ID", "Decision", "Why", "Proof", "Status"],
        [[d["id"], d["decision"], d["why"], d["test"], "PROPOSAL" if d["id"].startswith("E") else "DECIDED"]
         for d in decisions])

    capacity = canon.load("capacity")["roles"]
    files["Capacity_Plan.csv"] = _csv(
        ["Role", "Who", "Days (MODEL)", "Basis", "Confirmed days", "Backfill requested"],
        [[c["role"], c["who"], f"{c['days']:g}", c["basis"], BLANK, BLANK] for c in capacity])

    channels = canon.load("channels")["channels"]
    files["Channel_Register.csv"] = _csv(
        ["ID", "Purpose", "Medium", "Address", "Owner", "Status", "Note"],
        [[c["id"], c["purpose"], c["medium"], c["address"], c["owner"], c["status"], c["note"]] for c in channels])

    arithmetic = canon.load("arithmetic")["items"]
    files["Value_Model_Arithmetic.csv"] = _csv(
        ["ID", "Effect", "Inputs (MODEL)", "Result", "What it is"],
        [[a["id"], a["effect"], a["inputs"],
          f"${a['result_usd_month']:,} a month" if "result_usd_month" in a
          else (f"{a['result_minutes_week']} minutes a week" if "result_minutes_week" in a
                else f"about ${round(a['result_usd_once'], -3):,.0f} once"),
          a["kind"]] for a in arithmetic])
    return files


def write_files(folder: Path) -> list:
    """Write every working file into folder; returns the paths written."""
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, data in sorted(build_files().items()):
        path = folder / name
        path.write_bytes(data)
        written.append(path)
    return written
