"""«Never delete» as a static test (Engineering Standard 1.10 and section 3; Design 5.7): no code path deletes a
message or a document, and the Graph adapter of C2 only reads.

Since C3 v2 (C-07) the scan sees every way to name a delete or a write, not only a direct call: an alias or a method
reference (`d = client.delete`), an import, a name in a string (`getattr(client, "delete")`,
`operator.methodcaller("delete")`) and SQL that removes rows or tables. A name built at run time cannot pass either:
`getattr`, `setattr` and `delattr` take a constant name, or work on `self`, and the package has no `eval`, `exec` or
`compile`. Since C3 v3 (EM15 G-F42) `remove` is a delete name too (`os.remove`), and strings joined with `+` are read
as the one string they make (`"DELE" + "TE FROM action"`). The network modules are banned outside the Graph client by
`tests/static/test_static.py`, so no module outside `adapters/` can write over HTTP either.
"""

import ast
import re
from collections.abc import Callable
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "emh"
ADAPTERS = SRC / "adapters"
DELETE_ATTRS = frozenset(
    {"delete", "remove", "remove_item", "purge", "rmtree", "unlink", "rmdir", "removedirs", "permanent_delete", "empty_trash"}
)
WRITE_METHODS = frozenset({"post", "put", "patch", "delete", "request", "send"})
GRAPH_WRITE_PATHS = re.compile(
    r"/(?:move|copy|send|sendMail|reply|replyAll|forward|createReply|createReplyAll|createForward|permanentDelete)\b|\$batch"
)
SQL_REMOVAL = re.compile(r"\b(?:delete\s+from|drop\s+(?:table|index|view|trigger)|truncate\s+table)\b", re.IGNORECASE)
DYNAMIC_ATTRIBUTE = frozenset({"getattr", "setattr", "delattr"})
DYNAMIC_CODE = frozenset({"eval", "exec", "compile", "vars", "globals", "locals", "__builtins__"})


def _joined(node: ast.AST) -> str | None:
    """The string a constant, or a `+` of constants, makes; None for anything else."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _joined(node.left), _joined(node.right)
        return None if left is None or right is None else left + right
    return None


def _strings(tree: ast.Module) -> list[tuple[int, str]]:
    """Every whole string in the source: a constant, or the largest `+` of constants it is part of (EM15 G-F42)."""
    inner = {id(child) for node in ast.walk(tree) if isinstance(node, ast.BinOp) for child in (node.left, node.right)}
    return [
        (getattr(node, "lineno", 0), text)
        for node in ast.walk(tree)
        if id(node) not in inner and (text := _joined(node)) is not None
    ]


def _names(source: str, name: str, banned: frozenset[str]) -> list[str]:
    """Every attribute, import, definition and whole string that carries a banned name, in any case."""
    found: list[str] = []
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr.lower() in banned:
            found.append(f"{name}:{node.lineno} .{node.attr}")  # a call, an alias or a method reference
        elif isinstance(node, ast.alias) and node.name.rsplit(".", 1)[-1].lower() in banned:
            found.append(f"{name}:{node.lineno} import {node.name}")
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.lower() in banned:
            found.append(f"{name}:{node.lineno} def {node.name}")
    found += [f"{name}:{line} {text!r}" for line, text in _strings(tree) if text.strip().lower() in banned]
    return found


def delete_offenders(source: str, name: str = "<source>") -> list[str]:
    found = _names(source, name, DELETE_ATTRS)
    found += [f"{name}:{line} SQL {text[:40]!r}" for line, text in _strings(ast.parse(source)) if SQL_REMOVAL.search(text)]
    return found


def write_offenders(source: str, name: str = "<source>") -> list[str]:
    found = _names(source, name, WRITE_METHODS)
    found += [f"{name}:{line} path {text[:40]!r}" for line, text in _strings(ast.parse(source)) if GRAPH_WRITE_PATHS.search(text)]
    return found


def dynamic_offenders(source: str, name: str = "<source>") -> list[str]:
    """A name built at run time escapes every scan above, so the package builds none: `getattr`, `setattr` and
    `delattr` take a constant name, which the scans above read, or work on `self` (EM15 G-F42)."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in DYNAMIC_ATTRIBUTE:
            target = node.args[0] if node.args else None
            attribute = node.args[1] if len(node.args) > 1 else None
            on_self = isinstance(target, ast.Name) and target.id == "self"
            constant = isinstance(attribute, ast.Constant) and isinstance(attribute.value, str)
            if not (on_self or constant):
                found.append(f"{name}:{node.lineno} {node.func.id} with a name built at run time")
        elif isinstance(node, ast.Name) and node.id in DYNAMIC_CODE:
            found.append(f"{name}:{node.lineno} {node.id}")
        elif isinstance(node, ast.Attribute) and node.attr in {"__dict__", "__getattribute__", "__builtins__"}:
            found.append(f"{name}:{node.lineno} .{node.attr}")
    return found


def _scan(root: Path, rule: Callable[[str, str], list[str]]) -> list[str]:
    files = sorted(root.rglob("*.py"))
    assert files
    return [o for p in files for o in rule(p.read_text(encoding="utf-8"), str(p.relative_to(SRC)))]


def test_no_delete_call_anywhere_in_the_package() -> None:
    assert _scan(SRC, delete_offenders) == []
    for sql in sorted(SRC.rglob("*.sql")):  # the schema files ship with the package
        assert not SQL_REMOVAL.search(sql.read_text(encoding="utf-8")), sql


# C5 (O19): the subscription writer; C7: the effect writers. tests/static/test_static.py holds each to its methods and
# paths, and the import contract `writers-only-from-the-app` to the app layer. Neither deletes anything.
WRITERS = frozenset({ADAPTERS / "graph" / "subscriptions.py", ADAPTERS / "graph" / "writers.py"})


def test_the_adapters_make_no_writing_http_call() -> None:
    readers = [p for p in sorted(ADAPTERS.rglob("*.py")) if p not in WRITERS]
    assert len(readers) > 10
    assert [o for p in readers for o in write_offenders(p.read_text(encoding="utf-8"), str(p.relative_to(SRC)))] == []
    for path in readers:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert node.value.upper() not in {"POST", "PUT", "PATCH", "DELETE"}, f"{path}: method {node.value}"


def test_the_package_builds_no_name_at_run_time() -> None:
    assert _scan(SRC, dynamic_offenders) == []


def test_the_static_scan_would_see_a_delete() -> None:
    """The scan is not vacuous: each rule flags what it bans, in every form C-07 named and in a few more."""
    for snippet in (
        "client.delete(url)",
        "d = client.delete\nd(url)",
        'getattr(client, "delete")(url)',
        'import operator\noperator.methodcaller("delete", url)(client)',
        "from shutil import rmtree\nrmtree(p)",
        "import shutil as s\ns.rmtree(p)",
        "client.Purge()",
        "def permanent_delete(x): ...",
        'db.execute("DELETE FROM action WHERE 1 = 1")',
        'db.execute("drop table journal")',
        "import os\nos.remove(path)",
        'db.execute("DELE" + "TE FROM action")',
        'getattr(client, "de" + "lete")(url)',
    ):
        assert delete_offenders(snippet), snippet
    for snippet in (
        'client.request("POST", "/users/x/messages/y/move")',
        "p = client.post\np(url)",
        'getattr(client, "patch")(url)',
        'path = "/users/x/sendMail"',
        'url = "/users/x/messages/y/forward"',
    ):
        assert write_offenders(snippet), snippet
    for snippet in (
        'getattr(client, "de" + "lete")(url)',
        "setattr(obj, name, value)",
        'eval("client.delete(url)")',
        'exec("x = 1")',
        "client.__dict__[name](url)",
        "vars(client)[name](url)",
        "getattr(client, name)(url)",
        "getattr(client)",
    ):
        assert dynamic_offenders(snippet), snippet
    assert dynamic_offenders("value = getattr(self, name)") == []  # the mirrors read their own fields
    assert dynamic_offenders('code = getattr(page, "status_code")') == []  # a constant name is read by the scans
    assert delete_offenders('label = "de" + "fault"') == []  # a joined string is judged whole
    assert delete_offenders('"""V2 never deletes a message."""') == []  # prose is not a delete
