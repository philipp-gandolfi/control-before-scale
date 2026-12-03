"""O13 (Logbuch v20): the package reads neither the clock nor a random source. The clock is passed in (`Receiver.clock`,
`at=` arguments), so every run of the same input gives the same output and every test can pin the time."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "emh"
BANNED_MODULES = frozenset({"random", "secrets", "time"})
BANNED_NAMES = frozenset(
    {"now", "utcnow", "today", "uuid1", "uuid4", "urandom", "getrandbits", "randbytes", "token_hex", "token_bytes",
     "token_urlsafe", "getrandom", "SystemRandom", "monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns",
     "time_ns", "process_time", "process_time_ns", "thread_time", "clock_gettime", "clock_gettime_ns"}
)  # fmt: skip
DYNAMIC_IMPORTS = frozenset({"__import__", "import_module"})  # a module by name escapes the import check (EM13 G-F16)


def offenders(source: str, name: str = "<source>") -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [f"{name}:{node.lineno} import {a.name}" for a in node.names if a.name.split(".")[0] in BANNED_MODULES]
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in BANNED_MODULES:
                found.append(f"{name}:{node.lineno} from {node.module}")
            found += [f"{name}:{node.lineno} import {a.name}" for a in node.names if a.name in BANNED_NAMES]
        elif isinstance(node, ast.Attribute) and node.attr in BANNED_NAMES | DYNAMIC_IMPORTS:
            found.append(f"{name}:{node.lineno} .{node.attr}")
        elif isinstance(node, ast.Name) and node.id in DYNAMIC_IMPORTS:
            found.append(f"{name}:{node.lineno} {node.id}")
        elif isinstance(node, ast.Constant) and node.value in BANNED_NAMES | BANNED_MODULES:
            found.append(f"{name}:{node.lineno} {node.value!r}")  # getattr(x, "now"), import_module("time")
    return found


def test_o13_the_package_reads_no_clock_and_no_random_source() -> None:
    files = sorted(SRC.rglob("*.py"))
    assert len(files) > 40
    assert [o for path in files for o in offenders(path.read_text(encoding="utf-8"), path.name)] == []


def test_o13_the_check_finds_what_it_bans() -> None:
    for snippet in (
        "import datetime as dt\nx = dt.datetime.now(dt.UTC)",
        "import datetime\nx = datetime.date.today()",
        "from datetime import datetime\nx = datetime.utcnow()",
        "import time\nx = time.time()",
        "import random",
        "from secrets import token_hex",
        "import uuid\nx = uuid.uuid4()",
        "from uuid import uuid4",
        "import os\nx = os.urandom(8)",
        "import importlib\nx = importlib.import_module('time').monotonic()",  # EM13 G-F16
        "x = __import__('time').time()",
        "import datetime as dt\nx = getattr(dt.datetime, 'now')()",
        "import os\nx = os.getrandom(8)",
        "from importlib import import_module\nx = import_module('secrets')",
    ):
        assert offenders(snippet), snippet
    assert offenders("import uuid\nx = uuid.uuid5(uuid.NAMESPACE_URL, 'a')") == []
