"""Touchless Engine · Kinward Freight Control Tower pilot · v2 (Build Kit v4, BK06)

Reads two CSV exports from CargoWise One (CW1):

  jobs file    one row per shipment in scope:
               JobRef, BranchCode, ProductGroup, CohortDate [, SkipSteps]
  events file  one row per recorded activity on a process step:
               JobRef, Step, UserCode [, EventTime]

and measures, for one ISO week, the share of applicable process steps that ran
without manual work. It writes three files:

  touchless-YYYY-WW.csv            for the TouchlessDrops library. Frozen header:
                                   Week,BranchCode,Product,TouchlessPct,SourceFile
  touchless-YYYY-WW-audit.csv      counts per step, kept with the export
  touchless-YYYY-WW-manifest.json  kept with the export: engine version, SHA-256 and row
                                   count of both exports and the config, the rates, every
                                   warning of the run, SHA-256 of the two outputs (decision E6)

A step is touchless when the events show it ran and no person touched it.
Any event by a person makes the step manual. A step without evidence counts
as not touchless and shows as "unknown" in the audit: missing evidence never
improves the rate. "All" means all standard products; project logistics is
measured on its own and never folded into All.

Writing (rule S9). Each file is written under a temporary name in the audit folder
and then moved to its name in one step that never replaces an existing file. The
drop folder, which OneDrive syncs, never holds a half-written file. Order: audit,
manifest, drop. If any step fails, the files this run wrote are removed again, so
the library never receives a drop file without its evidence, and no manifest
vouches for a drop file that does not exist. The audit folder and the drop folder
must be on the same drive.

No output holds a job number, a customer, a freight rate or a name.
Standard library only. Python 3.12 or later.

Exit codes: 0 done (warnings may be printed), 2 input problem (nothing written),
3 output problem or unexpected error (nothing written).
"""
from __future__ import annotations

import argparse
import csv
import errno
import hashlib
import io
import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

VERSION = "2.0.2"
MAX_ROWS = 500_000          # an export larger than this is a wrong export, not a busy week
CONFIG_KEYS = {"_read_me", "automation_users", "product_map", "branch_map", "product_skip_steps",
               "date_format", "unknown_warn_pct"}

STEPS = ["Order intake", "Rate", "Carrier booking", "Documents", "Status",
         "Customs data", "Invoice", "Cost match"]
CLASSES = ["GeneralCargo", "Project", "Other"]
DROP_HEADER = ["Week", "BranchCode", "Product", "TouchlessPct", "SourceFile"]
AUDIT_HEADER = ["Week", "BranchCode", "ProductClass", "Step", "Jobs", "Applicable",
                "Touchless", "Manual", "Unknown", "NotApplicable"]
JOB_COLUMNS = ["JobRef", "BranchCode", "ProductGroup", "CohortDate"]
EVENT_COLUMNS = ["JobRef", "Step", "UserCode"]


class InputError(Exception):
    """A problem in the exports or the config. Nothing is written."""


# ----------------------------------------------------------------- weeks
def parse_week(text: str) -> tuple[int, int]:
    """'2026-W49' -> (2026, 49)."""
    t = text.strip().upper()
    if len(t) != 8 or t[4:6] != "-W" or not (t[:4] + t[6:]).isdigit():
        raise InputError(f"Week must look like 2026-W49, not {text!r}.")
    year, week = int(t[:4]), int(t[6:])
    try:
        date.fromisocalendar(year, week, 1)
    except ValueError:
        raise InputError(f"{text} is not a week of {year}.") from None
    return year, week


def last_full_week(today: date) -> tuple[int, int]:
    y, w, _ = (today - timedelta(days=7)).isocalendar()
    return y, w


def week_label(year: int, week: int) -> str:
    return f"{year}-W{week:02d}"


# ----------------------------------------------------------------- config
@dataclass
class Config:
    automation_users: set[str]
    product_map: dict[str, str]
    branch_map: dict[str, str] = field(default_factory=dict)
    product_skip_steps: dict[str, list[str]] = field(default_factory=dict)
    date_format: str = "%m/%d/%Y"
    unknown_warn_pct: float = 5.0


def load_config(path: str) -> Config:
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise InputError(f"Cannot read the config {path}: {e}") from None
    if not isinstance(raw, dict):
        raise InputError("The config must be one JSON object.")
    unknown = sorted(set(raw) - CONFIG_KEYS)
    if unknown:
        raise InputError(f"The config has unknown keys {unknown}. Check the spelling against BK06. Allowed: "
                         + ", ".join(sorted(CONFIG_KEYS)) + ".")
    for key, kind in (("automation_users", list), ("product_map", dict), ("branch_map", dict),
                      ("product_skip_steps", dict), ("date_format", str), ("unknown_warn_pct", (int, float))):
        if key in raw and not isinstance(raw[key], kind):
            raise InputError(f"The config key {key} has the wrong type.")
    users = {str(u).strip().upper() for u in raw.get("automation_users", []) if str(u).strip()}
    if not users:
        raise InputError("The config lists no automation_users. Without them no step can count as touchless.")
    pmap: dict[str, str] = {}
    for k, v in raw.get("product_map", {}).items():
        if v not in CLASSES:
            raise InputError(f"product_map sends {k!r} to {v!r}. Use GeneralCargo, Project or Other.")
        pmap[str(k).strip().upper()] = v
    if not pmap:
        raise InputError("The config has no product_map.")
    skips: dict[str, list[str]] = {}
    for k, v in raw.get("product_skip_steps", {}).items():
        if k not in CLASSES:
            raise InputError(f"product_skip_steps uses {k!r}. Use GeneralCargo, Project or Other.")
        bad = [s for s in v if s not in STEPS]
        if bad:
            raise InputError(f"product_skip_steps for {k} names unknown steps: {bad}.")
        skips[k] = list(v)
    return Config(
        automation_users=users,
        product_map=pmap,
        branch_map={str(k).strip().upper(): str(v).strip() for k, v in raw.get("branch_map", {}).items()},
        product_skip_steps=skips,
        date_format=raw.get("date_format", "%m/%d/%Y"),
        unknown_warn_pct=float(raw.get("unknown_warn_pct", 5.0)),
    )


# ----------------------------------------------------------------- reading
def read_table(path: str, required: list[str], label: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Return rows keyed by canonical column names, and notes for the console."""
    notes: list[str] = []
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise InputError(f"Cannot read the {label} file {path}: {e}") from None
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")
        notes.append(f"The {label} file is not UTF-8; read it as Windows-1252.")
    if not text.strip():
        raise InputError(f"The {label} file is empty.")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        delim = dialect.delimiter
    except csv.Error:
        delim = ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    header = next(reader)
    canon = {h.strip().lower().replace(" ", ""): i for i, h in enumerate(header)}
    index: dict[str, int] = {}
    for col in required:
        key = col.lower()
        if key not in canon:
            raise InputError(f"The {label} file has no column {col}. Found: {', '.join(h.strip() for h in header)}.")
        index[col] = canon[key]
    for opt in ("SkipSteps", "EventTime"):
        if opt.lower() in canon:
            index[opt] = canon[opt.lower()]
    rows: list[dict[str, Any]] = []
    for n, rec in enumerate(reader, start=2):
        if not any(c.strip() for c in rec):
            continue
        if len(rows) >= MAX_ROWS:
            raise InputError(f"The {label} file holds more than {MAX_ROWS:,} rows. Export one week, as BK06 describes.")
        row: dict[str, Any] = {"_line": n}
        for col, i in index.items():
            row[col] = rec[i].strip() if i < len(rec) else ""
        rows.append(row)
    return rows, notes


def parse_date(text: str, fmt: str) -> date | None:
    """ISO dates first (2026-11-30, with or without a time), then the config's format."""
    t = text.strip()
    if not t:
        return None
    if len(t) >= 10 and t[4] == "-" and t[7] == "-":
        try:
            return date.fromisoformat(t[:10])
        except ValueError:
            return None
    for candidate in (t, t.split(" ")[0], t.split("T")[0]):
        try:
            return datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue
    return None


# ----------------------------------------------------------------- measuring
@dataclass
class Counts:
    jobs: int = 0
    applicable: int = 0
    touchless: int = 0
    manual: int = 0
    unknown: int = 0
    not_applicable: int = 0

    def add(self, other: Counts) -> None:
        for k in vars(self):
            setattr(self, k, getattr(self, k) + getattr(other, k))


def pct(touchless: int, applicable: int) -> str:
    if applicable == 0:
        return ""
    v = Decimal(touchless * 100) / Decimal(applicable)
    return str(v.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def measure(jobs_rows: list[dict[str, Any]], event_rows: list[dict[str, Any]], cfg: Config, year: int,
            week: int) -> tuple[dict[tuple[str, str, str], Counts], list[str], list[str]]:
    """Return (cells, warnings, branches). cells[(branch, class, step)] -> Counts."""
    warnings: list[str] = []
    problems: list[str] = []
    jobs: dict[str, dict[str, Any]] = {}
    unmapped_products: set[str] = set()
    unmapped_branches: set[str] = set()
    bad_dates: list[int] = []
    bad_skips: list[tuple[int, list[str]]] = []
    for r in jobs_rows:
        ref = r["JobRef"]
        if not ref:
            problems.append(f"jobs line {r['_line']}: JobRef is empty.")
            continue
        if ref in jobs:
            problems.append(f"jobs line {r['_line']}: a JobRef appears twice.")
            continue
        branch_raw = r["BranchCode"]
        branch = cfg.branch_map.get(branch_raw.upper(), branch_raw)
        if not branch:
            unmapped_branches.add(branch_raw or "(blank)")
        pclass = cfg.product_map.get(r["ProductGroup"].upper())
        if pclass is None:
            unmapped_products.add(r["ProductGroup"] or "(blank)")
        d = parse_date(r["CohortDate"], cfg.date_format)
        if d is None:
            bad_dates.append(r["_line"])
        skips = [s.strip() for s in r.get("SkipSteps", "").split("|") if s.strip()]
        unknown_skips = [s for s in skips if s not in STEPS]
        if unknown_skips:
            bad_skips.append((r["_line"], unknown_skips))
        jobs[ref] = {"branch": branch, "class": pclass, "date": d, "skips": set(skips)}
    if unmapped_products:
        problems.append("These ProductGroup values are not in product_map: " + ", ".join(sorted(unmapped_products)) + ".")
    if unmapped_branches:
        problems.append("Rows without a BranchCode: " + ", ".join(sorted(unmapped_branches)) + ".")
    if bad_dates:
        more = " and more." if len(bad_dates) > 10 else "."
        problems.append(f"CohortDate unreadable on jobs lines {bad_dates[:10]}{more}")
    for line, s in bad_skips[:10]:
        problems.append(f"jobs line {line}: SkipSteps names unknown steps {s}.")

    bad_steps = sorted({e["Step"] or "(blank)" for e in event_rows if e["Step"] not in STEPS})
    if bad_steps:
        problems.append("These Step values are not one of the eight steps: " + ", ".join(bad_steps) + ".")
    if problems:
        raise InputError("\n".join(problems))

    monday = date.fromisocalendar(year, week, 1)
    sunday = monday + timedelta(days=6)
    cohort = {ref: j for ref, j in jobs.items() if monday <= j["date"] <= sunday}
    outside = len(jobs) - len(cohort)

    evidence: dict[tuple[str, str], dict[str, bool]] = {}  # (ref, step) -> {"manual": bool, "auto": bool, "blank": bool}
    orphans = 0
    for e in event_rows:
        ref = e["JobRef"]
        if ref not in jobs:
            orphans += 1
            continue
        if ref not in cohort:
            continue
        slot = evidence.setdefault((ref, e["Step"]), {"manual": False, "auto": False, "blank": False})
        user = e["UserCode"].strip().upper()
        if not user:
            slot["blank"] = True
        elif user in cfg.automation_users:
            slot["auto"] = True
        else:
            slot["manual"] = True

    cells: dict[tuple[str, str, str], Counts] = {}
    for ref, j in cohort.items():
        product_skips = set(cfg.product_skip_steps.get(j["class"], []))
        for step in STEPS:
            c = cells.setdefault((j["branch"], j["class"], step), Counts())
            c.jobs += 1
            if step in j["skips"] or step in product_skips:
                c.not_applicable += 1
                continue
            c.applicable += 1
            ev = evidence.get((ref, step))
            if ev and ev["manual"]:
                c.manual += 1
            elif ev and ev["auto"] and not ev["blank"]:
                c.touchless += 1
            else:
                c.unknown += 1

    if outside:
        warnings.append(f"{outside} jobs fall outside {week_label(year, week)} and were left out.")
    if orphans:
        warnings.append(f"{orphans} events belong to no job in the jobs file. Check the two exports cover the same jobs.")
    if not cohort:
        warnings.append(f"No job has a CohortDate in {week_label(year, week)}.")
    branches = sorted({j["branch"] for j in jobs.values()})
    return cells, warnings, branches


def summarize(cells: dict[tuple[str, str, str], Counts], branches: list[str]) -> dict[str, dict[str, Counts]]:
    """Per branch: All (GeneralCargo + Other), GeneralCargo, Project."""
    out = {b: {"All": Counts(), "GeneralCargo": Counts(), "Project": Counts()} for b in branches}
    for (branch, pclass, _step), c in cells.items():
        b = out[branch]
        if pclass == "Project":
            b["Project"].add(c)
        else:
            b["All"].add(c)
            if pclass == "GeneralCargo":
                b["GeneralCargo"].add(c)
    return out


# ----------------------------------------------------------------- writing
def free_name(out_dir: str, audit_dir: str, year: int, week: int) -> tuple[str, str, str]:
    """Never overwrite: touchless-2026-49.csv, then _v2, _v3 ... Audit and manifest take the same version."""
    base = f"touchless-{year}-{week:02d}"
    v = 1
    while True:
        stem = base if v == 1 else f"{base}_v{v}"
        drop = os.path.join(out_dir, stem + ".csv")
        audit = os.path.join(audit_dir, stem + "-audit.csv")
        manifest = os.path.join(audit_dir, stem + "-manifest.json")
        if not any(os.path.exists(x) for x in (drop, audit, manifest)):
            return drop, audit, manifest
        v += 1


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _place(tmp: str, final: str) -> None:
    """Gives a finished file its name in one step. Never replaces a file that is already there.

    The refusal names the file that was already there, not the temporary one (CT13 N1)."""
    try:
        if os.name == "nt":
            os.rename(tmp, final)    # Windows refuses to rename onto an existing file
        else:
            os.link(tmp, final)      # POSIX: refuses an existing name; rename would replace it
    except FileExistsError as e:
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), final) from e
    if os.name != "nt":
        os.unlink(tmp)


def write_new(path: str, data: bytes, staging: str) -> None:
    """Writes data under a temporary name in the staging folder, then places it at path (CT10 finding 4)."""
    fd, tmp = tempfile.mkstemp(prefix=".touchless-", suffix=".part", dir=staging)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        _place(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def other_drive(e: OSError) -> bool:
    return e.errno == errno.EXDEV or getattr(e, "winerror", None) == 17


def csv_text(header: list[str], rows: list[list[Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def run(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    year, week = parse_week(args.week) if args.week else last_full_week(date.today())
    label = week_label(year, week)
    jobs_rows, n1 = read_table(args.jobs, JOB_COLUMNS, "jobs")
    event_rows, n2 = read_table(args.events, EVENT_COLUMNS, "events")
    for n in n1 + n2:
        print("Note: " + n)
    cells, warnings, branches = measure(jobs_rows, event_rows, cfg, year, week)
    summary = summarize(cells, branches)

    out_dir = os.path.abspath(args.out)
    audit_dir = os.path.abspath(args.audit or os.path.dirname(os.path.abspath(args.jobs)))
    if out_dir == audit_dir:
        raise InputError("The audit file stays with the export. Choose an audit folder other than the drop folder.")
    for d in (out_dir, audit_dir):
        if not os.path.isdir(d):
            raise InputError(f"Folder not found: {d}")

    source = os.path.basename(args.jobs) + " + " + os.path.basename(args.events)
    products = ("All", "GeneralCargo", "Project")
    drop_rows: list[list[Any]] = [[label, b, p, pct(summary[b][p].touchless, summary[b][p].applicable), source]
                                  for b in sorted(summary) for p in products]
    order = sorted(cells, key=lambda k: (k[0], CLASSES.index(k[1]), STEPS.index(k[2])))
    audit_rows: list[list[Any]] = [[label, b, c, st, cells[(b, c, st)].jobs, cells[(b, c, st)].applicable,
                                    cells[(b, c, st)].touchless, cells[(b, c, st)].manual, cells[(b, c, st)].unknown,
                                    cells[(b, c, st)].not_applicable] for (b, c, st) in order]

    # The console lines and every warning first, so the manifest records all of them (CT10 finding 3).
    lines: list[str] = []
    for branch in sorted(summary):
        for product in products:
            c = summary[branch][product]
            rate = pct(c.touchless, c.applicable)
            shown = (rate + "%") if rate else "none measured"
            unknown_share = pct(c.unknown, c.applicable) or "0.0"
            lines.append(f"  {branch} · {product:<12} {shown:>14}   steps {c.applicable:>5}   manual {c.manual:>5}"
                         f"   unknown {c.unknown:>4} ({unknown_share}%)")
            if c.applicable and Decimal(unknown_share) > Decimal(str(cfg.unknown_warn_pct)):
                warnings.append(f"{branch} {product}: {unknown_share}% of the steps have no evidence. They count as"
                                " not touchless. Give the gap an owner before you drop the file.")

    drop_bytes = csv_text(DROP_HEADER, drop_rows).encode("utf-8")
    audit_bytes = csv_text(AUDIT_HEADER, audit_rows).encode("utf-8")
    drop_path, audit_path, manifest_path = free_name(out_dir, audit_dir, year, week)
    manifest = {
        "engine": f"Touchless Engine {VERSION}",
        "week": label,
        "inputs": {
            "jobs": {"file": os.path.basename(args.jobs), "sha256": sha256(args.jobs), "rows": len(jobs_rows)},
            "events": {"file": os.path.basename(args.events), "sha256": sha256(args.events), "rows": len(event_rows)},
            "config": {"file": os.path.basename(args.config), "sha256": sha256(args.config)}},
        "rates": [{"branch": r[1], "product": r[2], "touchless_pct": r[3]} for r in drop_rows],
        "outputs": {
            "drop": {"file": os.path.basename(drop_path), "rows": len(drop_rows),
                     "sha256": hashlib.sha256(drop_bytes).hexdigest()},
            "audit": {"file": os.path.basename(audit_path), "rows": len(audit_rows),
                      "sha256": hashlib.sha256(audit_bytes).hexdigest()}},
        "warnings": list(warnings),
    }
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")

    written: list[str] = []
    try:
        for path, data in ((audit_path, audit_bytes), (manifest_path, manifest_bytes), (drop_path, drop_bytes)):
            write_new(path, data, audit_dir)
            written.append(path)
    except OSError as e:
        for path in reversed(written):          # roll back this run's own files: nothing half done remains
            try:
                os.remove(path)
            except OSError:
                print(f"Could not remove {path}. Delete it by hand before the next run.", file=sys.stderr)
        if isinstance(e, FileExistsError):
            print(f"Stopped: {e.filename} already exists. Nothing was overwritten, nothing was written.",
                  file=sys.stderr)
        elif other_drive(e):
            print("Stopped: the drop folder and the audit folder must be on the same drive. Nothing was written.",
                  file=sys.stderr)
        else:
            print(f"Stopped: cannot write the output: {e}. Nothing was written.", file=sys.stderr)
        return 3

    print(f"Touchless Engine {VERSION} · {label} · {date.fromisocalendar(year, week, 1)}"
          f" to {date.fromisocalendar(year, week, 7)}")
    for line in lines:
        print(line)
    for wmsg in warnings:
        print("Warning: " + wmsg)
    print(f"Drop file:  {drop_path}")
    print(f"Audit file: {audit_path}  (keep it with the export, do not drop it)")
    print(f"Manifest:   {manifest_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Touchless Engine: weekly touchless rate from CW1 exports.")
    p.add_argument("--jobs", required=True, help="CW1 jobs export (CSV)")
    p.add_argument("--events", required=True, help="CW1 step events export (CSV)")
    p.add_argument("--config", required=True, help="touchless_config.json")
    p.add_argument("--week", help="ISO week such as 2026-W49. Default: the last full week")
    p.add_argument("--out", required=True, help="Folder for the drop file, for example the synced TouchlessDrops library")
    p.add_argument("--audit", help="Folder for the audit file. Default: the folder of the jobs export")
    args = p.parse_args(argv)
    try:
        return run(args)
    except InputError as e:
        print("Stopped. Nothing was written.\n" + str(e), file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 (rule S3: every stop names its cause and exits 3)
        print(f"Stopped by an unexpected error: {type(e).__name__}: {e}. No drop file was written.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
