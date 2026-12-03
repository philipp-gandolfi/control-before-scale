"""The list contract (BK09_contract.json) and the starter files, checked before anything else happens.

Every problem found here is an input problem: exit 2, before the sign-in and before any write (rule S3).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from control_tower.errors import InputProblem
from control_tower.textio import noon_utc, parse_day, read_csv, yes

TYPES = {"Text", "Note", "Number", "Boolean", "Choice", "DateOnly", "DateTime", "User", "Lookup", "URL"}
CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,11}$")


def _need(cond: bool, where: str, what: str) -> None:
    if not cond:
        raise InputProblem(f"BK09_contract.json, {where}: {what}. Regenerate it: python -m control_tower.kit gen")


def load_contract(path: str) -> dict[str, Any]:
    if not os.path.exists(path):
        raise InputProblem(f"{path} is missing. Keep the kit's folders together.")
    try:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
    except ValueError as e:
        raise InputProblem(f"{path} is not valid JSON: {e}") from e
    _need(isinstance(c, dict), "top", "must be an object")
    for key, kind in (("kit", str), ("lists", list), ("levels", dict), ("files", dict), ("expected", dict), ("time", dict)):
        _need(isinstance(c.get(key), kind), key, f"must be a {kind.__name__}")
    titles = {lst.get("title") for lst in c["lists"] if isinstance(lst, dict)}
    for i, lst in enumerate(c["lists"]):
        where = f"lists[{i}]"
        _need(isinstance(lst, dict) and isinstance(lst.get("title"), str), where, "needs a title")
        where = f"list {lst['title']}"
        _need(lst.get("kind") in ("list", "library"), where, "kind must be list or library")
        _need(isinstance(lst.get("versions"), int) and lst["versions"] > 0, where, "versions must be a positive number")
        _need(lst.get("members") in set(c["levels"]) | {"Read"}, where, "members must name Read or a level")
        _need(isinstance(lst.get("columns"), list) and isinstance(lst.get("views"), list), where, "needs columns and views")
        for col in lst["columns"]:
            cw = f"{where}, column {col.get('name')}"
            _need(isinstance(col.get("name"), str) and col.get("type") in TYPES, cw, "needs a name and a known type")
            for flag in ("required", "indexed", "unique"):
                _need(isinstance(col.get(flag), bool), cw, f"{flag} must be true or false")
            if col["type"] == "Choice":
                _need(bool(col.get("choices")) and all(isinstance(x, str) for x in col["choices"]), cw, "needs choices")
            if col["type"] == "Lookup":
                _need(isinstance(col.get("lookup"), dict) and col["lookup"].get("list") in titles, cw,
                      "must look up a list of the contract")
        for v in lst["views"]:
            vw = f"{where}, view {v.get('title')}"
            _need(isinstance(v.get("title"), str) and isinstance(v.get("default"), bool), vw,
                  "needs a title and a default flag")
            _need(v.get("filter") is None or v["filter"].get("op") in ("Eq", "Neq"), vw, "filter must be Eq or Neq")
        if lst["kind"] == "list":
            _need(sum(1 for v in lst["views"] if v["default"]) == 1, where, "needs exactly one default view")
    for name, spec in c["levels"].items():
        _need(isinstance(spec.get("remove"), list) and bool(spec["remove"]), f"level {name}",
              "must name the rights to remove")
    return c


def rule_ok(col: dict[str, Any], value: str) -> bool:
    """The two validation rules of BK01, applied before SharePoint sees the value."""
    rule = col.get("validation")
    if not rule:
        return True
    formula = rule["formula"]
    if formula.startswith("=OR(") and value == "":
        return True
    lo = re.search(r"LEN\(\[\w+\]\)>=(\d+)", formula)
    hi = re.search(r"LEN\(\[\w+\]\)<=(\d+)", formula)
    return (value == value.upper() and " " not in value
            and (not lo or len(value) >= int(lo.group(1))) and (not hi or len(value) <= int(hi.group(1))))


def convert(col: dict[str, Any], value: str, where: str) -> Any:
    t, v = col["type"], value.strip()
    if t == "Boolean":
        return yes(v, where, default=col.get("default") == "1")
    if v == "":
        return None
    if t in ("Text", "Note"):
        if t == "Text" and len(v) > 255:
            raise InputProblem(f"{where}: longer than 255 characters.")
        if not rule_ok(col, v):
            raise InputProblem(f"{where}: '{v}' breaks the rule: {col['validation']['message']}")
        return v
    if t == "Choice":
        if v not in col["choices"]:
            raise InputProblem(f"{where}: '{v}' is not one of: {', '.join(col['choices'])}.")
        return v
    if t == "Number":
        try:
            return int(v) if re.fullmatch(r"-?\d+", v) else float(v)
        except ValueError as e:
            raise InputProblem(f"{where}: '{v}' is not a number.") from e
    if t in ("DateTime", "DateOnly"):
        return noon_utc(parse_day(v, where))
    raise InputProblem(f"{where}: a {t} column cannot be loaded from a file.")


def seed_rows(lst: dict[str, Any], data_dir: str) -> list[dict[str, Any]]:
    """Branches, Roles, ReasonCodes, Milestones: one CSV column per list column."""
    path = os.path.join(data_dir, lst["seed"]["file"])
    name = os.path.basename(path)
    header, rows = read_csv(path)
    cols = {c["name"]: c for c in lst["columns"]}
    extra = [h for h in header if h not in cols]
    if extra:
        raise InputProblem(f"{name}: the columns {', '.join(extra)} are not in the list {lst['title']}.")
    key = lst["seed"]["key"]
    items: list[dict[str, Any]] = []
    seen: set[Any] = set()
    for n, r in enumerate(rows, 2):
        item = {h: v for h, raw in r.items() if (v := convert(cols[h], raw, f"{name} row {n}, {h}")) is not None}
        for c in lst["columns"]:
            if c["required"] and c["type"] not in ("Lookup", "User") and c["name"] not in item:
                raise InputProblem(f"{name} row {n}: {c['name']} is required.")
        if item[key] in seen:
            raise InputProblem(f"{name} row {n}: {key} {item[key]} appears twice.")
        seen.add(item[key])
        items.append(item)
    return items


@dataclass(frozen=True)
class SeedTask:
    title: str
    owner: str
    asked_by: str
    milestone: str
    due_day: int
    proof_required: bool
    proof_hint: str
    notes: str
    where: str


def task_rows(path: str) -> list[SeedTask]:
    name = os.path.basename(path)
    header, rows = read_csv(path)
    need = ["Title", "OwnerRoleCode", "RequestedByRoleCode", "MilestoneCode", "DueDay", "ProofRequired", "ProofHint",
            "Notes"]
    missing = [h for h in need if h not in header]
    if missing:
        raise InputProblem(f"{name}: the columns {', '.join(missing)} are missing.")
    tasks: list[SeedTask] = []
    titles: set[str] = set()
    for n, r in enumerate(rows, 2):
        where = f"{name} row {n}"
        if not r["Title"] or len(r["Title"]) > 255:
            raise InputProblem(f"{where}: the title is empty or longer than 255 characters.")
        if r["Title"] in titles:
            raise InputProblem(f"{where}: the title '{r['Title']}' appears twice. Titles keep the load safe to repeat.")
        if not re.fullmatch(r"\d{1,4}", r["DueDay"]):
            raise InputProblem(f"{where}: DueDay '{r['DueDay']}' must be a whole number of days from Day 0.")
        titles.add(r["Title"])
        tasks.append(SeedTask(r["Title"], r["OwnerRoleCode"], r["RequestedByRoleCode"], r["MilestoneCode"],
                              int(r["DueDay"]), yes(r["ProofRequired"], where + ", ProofRequired"),
                              r["ProofHint"], r["Notes"], where))
    if not tasks:
        raise InputProblem(f"{name} holds no tasks.")
    return tasks


@dataclass(frozen=True)
class SeedAnswer:
    question: str
    answer: str
    role: str
    where: str


def faq_rows(path: str) -> list[SeedAnswer]:
    name = os.path.basename(path)
    header, rows = read_csv(path)
    for h in ("Question", "Answer", "RoleCode"):
        if h not in header:
            raise InputProblem(f"{name}: the column {h} is missing.")
    out = []
    for n, r in enumerate(rows, 2):
        if not (0 < len(r["Question"]) <= 255 and 0 < len(r["Answer"]) <= 255):
            raise InputProblem(f"{name} row {n}: question and answer must each hold 1 to 255 characters.")
        out.append(SeedAnswer(r["Question"], r["Answer"], r["RoleCode"], f"{name} row {n}"))
    return out


@dataclass(frozen=True)
class Holder:
    title: str
    branch: str
    role: str
    email: str
    primary: bool
    active_from: date | None
    where: str


def holder_rows(path: str) -> list[Holder]:
    name = os.path.basename(path)
    header, rows = read_csv(path)
    for h in ("BranchCode", "RoleCode", "PersonEmail"):
        if h not in header:
            raise InputProblem(f"{name}: the column {h} is missing.")
    out = []
    for n, r in enumerate(rows, 2):
        where = f"{name} row {n}"
        email = r.get("PersonEmail", "").strip().lower()
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise InputProblem(f"{where}: '{email}' is not a sign-in name.")
        start = parse_day(r["ActiveFrom"], where + ", ActiveFrom") if r.get("ActiveFrom") else None
        out.append(Holder(r.get("Title", ""), r["BranchCode"], r["RoleCode"], email,
                          yes(r.get("IsPrimary", ""), where + ", IsPrimary", True), start, where))
    return out
