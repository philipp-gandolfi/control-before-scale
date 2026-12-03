"""Reading the kit's CSV files and dates, the same way for every command."""
from __future__ import annotations

import csv
import datetime as dt
import io
import os

from control_tower.errors import InputProblem


def read_csv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    """Header and non-empty rows. Accepts UTF-8 (with or without BOM) and Windows-1252, comma or semicolon."""
    if not os.path.exists(path):
        raise InputProblem(f"{path} is missing.")
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    first = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if first.count(";") > first.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    header = [h.strip() for h in (reader.fieldnames or [])]
    rows = []
    for r in reader:
        row = {(k or "").strip(): (v or "").strip() for k, v in r.items() if k is not None and not isinstance(v, list)}
        if any(row.values()):
            rows.append(row)
    return header, rows


def yes(value: str, where: str, default: bool = False) -> bool:
    t = value.strip().lower()
    if t == "":
        return default
    if t in ("yes", "y", "true", "1"):
        return True
    if t in ("no", "n", "false", "0"):
        return False
    raise InputProblem(f"{where}: '{value}' is not Yes or No.")


def parse_day(value: str, where: str) -> dt.date:
    t = value.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S"):
        try:
            return dt.datetime.strptime(t, fmt).date()
        except ValueError:
            pass
    raise InputProblem(f"{where}: '{value}' is not a date. Use YYYY-MM-DD, for example 2027-01-04.")


def noon_utc(day: dt.date) -> str:
    """Every date the kit stores sits at 12:00 UTC (BK-5): 6:00 AM in Houston in winter."""
    return f"{day.isoformat()}T12:00:00Z"
