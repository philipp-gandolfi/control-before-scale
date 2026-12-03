"""Checks the whole kit: generated files match the model, code blocks fit the contract.

Run from the kit root: python -m control_tower.kit check
"""
from __future__ import annotations

import csv
import filecmp
import glob
import json
import os
import re
import tempfile

from control_tower.kit import gen
from control_tower.kit import model as D

EXEMPT_FIELDS = {"Value", "DisplayName", "ID", "Media", "FileName", "Attachments", "Selected"}
PERSON_KEYS = {"Value", "Id", "Claims", "DisplayName", "Email", "Department", "JobTitle", "Picture"}
LISTS = r"Tasks|Questions|Answers|RoleHolders|Branches|ReasonCodes|Milestones|TouchLog|Roles|Evidence"


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def generated_drift(root: str) -> list[str]:
    """Regenerate into a temporary folder; every difference is a problem (rule S1)."""
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        for rel in gen.generate(tmp):
            mine, fresh = os.path.join(root, rel), os.path.join(tmp, rel)
            if not os.path.exists(mine):
                problems.append(f"{rel} is missing. Run: python -m control_tower.kit gen")
            elif not filecmp.cmp(mine, fresh, shallow=False):
                problems.append(f"{rel} differs from the model. Edit control_tower/kit, then regenerate;"
                                " never edit it by hand")
    return problems


def balance(code: str) -> bool:
    stripped = re.sub(r'"(?:[^"]|"")*"', '""', code)
    stripped = re.sub(r"'[^'\n]*'", "''", stripped)
    stripped = re.sub(r"//[^\n]*", "", stripped)
    pairs = {"(": ")", "{": "}", "[": "]"}
    stack: list[str] = []
    for ch in stripped:
        if ch in pairs:
            stack.append(pairs[ch])
        elif ch in pairs.values() and (not stack or stack.pop() != ch):
            return False
    return not stack


def code_blocks(root: str) -> list[tuple[str, str, str]]:
    blocks = []
    for path in sorted(glob.glob(os.path.join(root, "BK0*.md"))):
        text = _read(path)
        name = os.path.basename(path)
        for m in re.finditer(r"```(\w*)\n(.*?)```", text, re.S):
            blocks.append((name, m.group(1), m.group(2)))
        if name == "BK03_App.md":
            outside = re.sub(r"```.*?```", "", text, flags=re.S)
            for m in re.finditer(r"`([^`\n]+)`", outside):
                if "(" in m.group(1) or "{" in m.group(1):
                    blocks.append((name, "inline", m.group(1)))
    return blocks


def doc_problems(root: str) -> list[str]:
    problems: list[str] = []
    cols = {name: {c[0] for c in cs} for name, _, _, cs in D.LISTS + D.LIBRARIES}
    all_cols = set().union(*cols.values()) | {"ID", "Modified", "Created", "Value", "Claims", "Id"}
    blocks = code_blocks(root)
    for fname, lang, code in blocks:
        if lang in ("powerfx", "inline", "powerquery", "dax") and not balance(code):
            problems.append(f"{fname}: unbalanced brackets [{lang}]: {code[:80]!r}")
        if lang not in ("powerfx", "inline"):
            continue
        for m in re.finditer(r"\b(ThisItem|varTask|varQuestion|varBranchRec|rc|rec|hb|h|g|o)\.(\w+)", code):
            if m.group(2) not in EXEMPT_FIELDS and m.group(2) not in all_cols:
                problems.append(f"{fname}: {m.group(1)}.{m.group(2)} is not a column in the contract")
        for m in re.finditer(r"Patch\((\w+),[^{]*\{(.*?)\}\)", code, re.S):
            lst = m.group(1)
            if lst in cols:
                for k in re.findall(r"(?:^|[,{\s])(\w+):", m.group(2)):
                    if k not in PERSON_KEYS and k not in cols[lst]:
                        problems.append(f"{fname}: Patch({lst}) writes {k}, not a column of {lst}")
        for m in re.finditer(rf"(?:Filter|LookUp)\(({LISTS})\b,([^)]*)", code):
            lst, cond = m.group(1), m.group(2)
            for ident in re.findall(r"\b([A-Z][A-Za-z]+)\s*(?:=|<|>|\.Value)", cond):
                if ident not in ("Today", "Now", "Modified", "ID") and ident not in cols[lst]:
                    problems.append(f"{fname}: {lst} filtered on {ident}, not a column of {lst}")
    bk03 = _read(os.path.join(root, "BK03_App.md"))
    for m in re.finditer(rf"(?:Filter|LookUp)\(({LISTS}|MyHolders)\b([^\n]*)", bk03):
        cond = m.group(2)
        if (re.search(r"<>\s*\"", cond) or " in " in cond or "IsBlank(" in cond or "Search(" in cond
                or re.search(r"!\w", cond)):
            problems.append(f"BK03 delegation smell: {m.group(0)[:120]}")
    bk04 = _read(os.path.join(root, "BK04_Flows.md"))
    for m in re.finditer(r"(?:`|\b(?:and|or) )([A-Za-z]+) (?:eq|ne|lt|ge|gt|le) ", bk04):
        if m.group(1) not in all_cols:
            problems.append(f"BK04 filter on unknown column {m.group(1)}")
    for m in re.finditer(r"\['body/([A-Za-z]+)", bk04):
        if m.group(1) not in all_cols | {"value", "ID", "ItemId", "Path", "atMention"}:
            problems.append(f"BK04 trigger field {m.group(1)} unknown")
    bk05 = _read(os.path.join(root, "BK05_PowerBI_Cockpit.md"))
    select = r'Source\{\[Title = "(\w+)"\]\}\[Items\],\s*\n\s*Kept = Table.SelectColumns\(Items, \{([^}]*)\}'
    for m in re.finditer(select, bk05):
        for c in re.findall(r'"(\w+)"', m.group(2)):
            if c not in cols[m.group(1)]:
                problems.append(f"BK05 {m.group(1)} selects unknown column {c}")
    with open(os.path.join(root, "data", "BK02_seed_Tasks.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["ProofRequired"] == "Yes" and not r["ProofHint"]:
                problems.append(f"task {r['No']} requires evidence but has no hint")
    for j in glob.glob(os.path.join(root, "*.json")) + glob.glob(os.path.join(root, "data", "*.json")):
        try:
            json.loads(_read(j))
        except ValueError as e:
            problems.append(f"{os.path.basename(j)} is not valid JSON: {e}")
    problems += _table_problems(root) + _word_problems(root)
    return problems


def _table_problems(root: str) -> list[str]:
    problems = []
    for path in sorted(glob.glob(os.path.join(root, "BK*.md"))):
        in_code, table = False, []
        for line in _read(path).split("\n") + [""]:
            if line.startswith("```"):
                in_code = not in_code
            if in_code:
                continue
            if line.startswith("|"):
                table.append(line)
                continue
            if table:
                count = [re.sub(r"`[^`]*`", "X", t).count("|") for t in table]
                for t, n in zip(table[1:], count[1:], strict=False):
                    if n != count[0]:
                        problems.append(f"{os.path.basename(path)}: table row has {n} cells, header {count[0]}: {t[:90]}")
                table = []
    return problems


def _word_problems(root: str) -> list[str]:
    """No Kinward Freight executive names, no sharp s, no retired library name, anywhere in the kit."""
    problems = []
    names = ["Rei" + "ner", "Reis" + "dorf"]
    paths = glob.glob(os.path.join(root, "*.md")) + glob.glob(os.path.join(root, "data", "*"))
    for path in sorted(paths):
        text = _read(path)
        for n in names:
            if n in text:
                problems.append(f"{os.path.basename(path)} names {n}")
        if "ß" in text:
            problems.append(f"{os.path.basename(path)} contains the sharp s")
        if "/ProofOfDelivery" in text:
            problems.append(f"{os.path.basename(path)} uses the retired library name")
    return problems


def check(root: str) -> list[str]:
    D.checks()
    return generated_drift(root) + doc_problems(root)
