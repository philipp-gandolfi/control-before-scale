"""The inventories only read (Design 4.3, 4.4; C4): no file is opened for writing, created, renamed or changed in
`emh.filing` and in the file adapter, and the PST inventory never parses a message.

Since C4 v2 (EM16 G-F56) a changing name counts as an attribute, as a called name and as an import, and the modules
that can create a file are banned there outright (`os`, `io`, `shutil`, `tempfile`, `sqlite3` and a few more): nothing
in these packages needs them."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "emh"
READERS = (SRC / "filing", SRC / "adapters" / "files")
CHANGING = frozenset(
    {
        "write", "write_text", "write_bytes", "writelines", "touch", "mkdir", "makedirs", "rename", "replace", "chmod",
        "lchmod", "chown", "symlink_to", "hardlink_to", "link_to", "truncate", "copy", "copy2", "copyfile", "copytree",
        "move", "copyfileobj", "connect", "utime", "mkstemp", "mkdtemp", "NamedTemporaryFile", "TemporaryFile",
        "SpooledTemporaryFile", "TemporaryDirectory", "symlink", "link", "mknod", "mkfifo",
    }
)  # fmt: skip
BANNED_MODULES = frozenset({"os", "io", "shutil", "tempfile", "sqlite3", "subprocess", "pickle", "shelve", "dbm"})
READ_MODES = frozenset({"r", "rb"})
PARSERS = frozenset({"pypff", "libpff", "extract_msg", "win32com", "email"})  # no message parsing in the inventory


def offenders(source: str, name: str = "<source>") -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr in CHANGING:
            found.append(f"{name}:{node.lineno} .{node.attr}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in CHANGING:
            found.append(f"{name}:{node.lineno} {node.func.id}()")  # a name imported with `from`
        if isinstance(node, ast.alias) and (
            node.name.split(".")[0] in BANNED_MODULES or node.name.rsplit(".", 1)[-1] in CHANGING
        ):
            found.append(f"{name}:{getattr(node, 'lineno', 0)} import {node.name}")
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in BANNED_MODULES:
            found.append(f"{name}:{node.lineno} from {node.module}")
        if isinstance(node, ast.Call) and (
            (isinstance(node.func, ast.Name) and node.func.id == "open")
            or (isinstance(node.func, ast.Attribute) and node.func.attr == "open")
        ):
            mode = node.args[0] if isinstance(node.func, ast.Attribute) and node.args else None
            if isinstance(node.func, ast.Name):
                mode = node.args[1] if len(node.args) > 1 else None
            mode = next((k.value for k in node.keywords if k.arg == "mode"), mode)
            if not (isinstance(mode, ast.Constant) and mode.value in READ_MODES):
                found.append(f"{name}:{node.lineno} open without a constant read mode")
    return found


def parsers(source: str, name: str = "<source>") -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        found += [f"{name}:{node.lineno} import {n}" for n in names if n.split(".")[0] in PARSERS]
    return found


def test_the_inventories_and_the_file_adapter_only_read() -> None:
    files = sorted(p for root in READERS for p in root.rglob("*.py"))
    assert files
    assert [o for p in files for o in offenders(p.read_text(encoding="utf-8"), str(p.relative_to(SRC)))] == []


def test_the_pst_inventory_parses_no_message() -> None:
    files = sorted((SRC / "filing" / "pst").rglob("*.py"))
    assert [o for p in files for o in parsers(p.read_text(encoding="utf-8"), str(p.relative_to(SRC)))] == []


def test_the_scans_would_see_a_write() -> None:
    for snippet in (
        'open(p, "w")',
        "open(p, mode='ab')",
        "open(p)",
        'Path(p).open("r+b")',
        "Path(p).open(mode)",
        "p.write_text('x')",
        "p.touch()",
        "p.rename(q)",
        "shutil.copy2(a, b)",
        "handle.write(b'x')",
        "shutil.copyfileobj(src, dst)",
        "from shutil import copyfileobj\ncopyfileobj(src, dst)",
        "import sqlite3\nsqlite3.connect(path)",
        "from sqlite3 import connect",
        "import tempfile\ntempfile.NamedTemporaryFile(dir=root, delete=False)",
        "from tempfile import mkstemp",
        "import os\nos.utime(path, (at, mt))",
        "import io\nio.open(p, 'w')",
        "os.open(p, flags)",
    ):
        assert offenders(snippet), snippet
    for snippet in ('open(p, "rb")', 'Path(p).open("rb")', "Path(p).open(mode='r')", "h.read(5)"):
        assert not offenders(snippet), snippet
    assert parsers("import pypff") and parsers("from email import message_from_bytes") and not parsers("import hashlib")
