"""Static gates: the domain core and the receiving end are pure, nothing deletes, and no contract has a field for
content or people. Since C2 one adapter may talk to the network: the Graph read adapter, through httpx only."""

import ast
from pathlib import Path

from emh import contracts
from emh.domain import model

SRC = Path(__file__).resolve().parents[2] / "src" / "emh"
FORBIDDEN_FIELDS = {
    "body",
    "subject",
    "sender",
    "address",
    "from_address",
    "display_name",
    "phone",
    "email",
    "person",
    "person_name",
    "staff_name",
}
NETWORK_MODULES = {"socket", "http", "urllib", "requests", "httpx", "smtplib", "ftplib", "ssl"}


def _modules() -> list[tuple[Path, ast.Module]]:
    return [(p, ast.parse(p.read_text(encoding="utf-8"))) for p in sorted(SRC.rglob("*.py"))]


def test_no_delete_calls() -> None:
    for path, tree in _modules():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr.lower() not in {"delete", "remove_item", "purge", "rmtree", "unlink"}, path


GRAPH_CLIENT = SRC / "adapters" / "graph" / "client.py"
GRAPH_CLIENT_NETWORK = {"httpx": {"httpx"}, "urllib": {"urllib.parse"}}  # the only network imports anywhere
# C5: the subscription writer, the one module that writes to Graph, and only subscriptions (O19)
SUBSCRIPTION_WRITER = SRC / "adapters" / "graph" / "subscriptions.py"
SUBSCRIPTION_WRITER_NETWORK = {"httpx": {"httpx"}}
# C7: the effect writers (O18, O19), switched on per effect after its tenant test (EMH_WRITERS)
EFFECT_WRITERS = SRC / "adapters" / "graph" / "writers.py"
NETWORK_ADAPTERS = {
    GRAPH_CLIENT: GRAPH_CLIENT_NETWORK,
    SUBSCRIPTION_WRITER: SUBSCRIPTION_WRITER_NETWORK,
    EFFECT_WRITERS: GRAPH_CLIENT_NETWORK,
}
# Every Graph path the effect writers name: a new one is a decision with its tenant test, never a side effect
EFFECT_PATHS = {
    "/users/", "/messages", "/messages/", "/move", "/createReply", "/outlook/masterCategories", "/mailFolders/",
    "/mailFolders/inbox", "/mailFolders/inbox/childFolders", "/childFolders", "/drives/", "/root:/", "/items/",
    "/listItem/fields", "/content",
}  # fmt: skip


def _imports(tree: ast.Module) -> list[str]:
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_domain_core_has_no_network_or_process_access() -> None:
    """Every module but the two Graph adapters: no network, no processes, no `os` (C1, kept in C2 and C5)."""
    for path, tree in _modules():
        if path in NETWORK_ADAPTERS:
            continue
        roots = {n.split(".")[0] for n in _imports(tree)}
        assert not roots & (NETWORK_MODULES | {"subprocess", "os"}), f"{path}: {roots}"


def test_the_graph_adapters_reach_the_network_through_httpx_only() -> None:
    for path, allowed in NETWORK_ADAPTERS.items():
        for name in _imports(ast.parse(path.read_text(encoding="utf-8"))):
            root = name.split(".")[0]
            if root in NETWORK_MODULES | {"subprocess", "os"}:
                assert name in allowed.get(root, set()), (path.name, name)


def _methods(tree: ast.Module) -> set[str]:
    """The HTTP methods a module names as text."""
    verbs = {"GET", "POST", "PATCH", "PUT", "DELETE", "HEAD", "OPTIONS"}
    return {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and n.value in verbs}


def test_the_subscription_writer_writes_subscriptions_only_and_deletes_nothing() -> None:
    tree = ast.parse(SUBSCRIPTION_WRITER.read_text(encoding="utf-8"))
    assert _methods(tree) == {"GET", "POST", "PATCH"}
    strings = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    paths = {s for s in strings if s.startswith("/") and "(?" not in s}  # a pattern is no path
    assert paths == {"/subscriptions", "/subscriptions/"}  # no /reauthorize: one PATCH renews and reauthorizes (G-F66)
    assert {s for s in strings if s.startswith("/") and "(?" in s} == {r"/subscriptions(?:\?[^\s#]*)?"}  # NEXT, G-F69
    assert all("DELETE" not in _methods(t) for _, t in _modules())


def test_the_effect_writers_name_their_paths_only_and_delete_nothing() -> None:
    tree = ast.parse(EFFECT_WRITERS.read_text(encoding="utf-8"))
    assert _methods(tree) == {"GET", "POST", "PATCH", "PUT"}
    strings = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert {s for s in strings if s.startswith("/") and len(s) > 1} == EFFECT_PATHS
    assert not any("delete" in s.lower() or "/send" in s or "permanentDelete" in s for s in strings)  # nothing goes out


def test_no_content_or_person_fields_in_core_models() -> None:
    for cls in (
        model.Action,
        model.ActionKeyModel,
        model.WorkItem,
        model.ReferenceModel,
        model.Delivery,
        model.Owner,
        model.Event,
    ):
        names = {f.alias or n for n, f in cls.model_fields.items()}
        assert not names & FORBIDDEN_FIELDS, cls.__name__


def test_no_content_or_person_fields_in_core_schemas() -> None:
    def walk(node: object) -> set[str]:
        found: set[str] = set()
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "properties" and isinstance(value, dict):
                    found |= set(value)
                found |= walk(value)
        elif isinstance(node, list):
            for value in node:
                found |= walk(value)
        return found

    for name in ("action.v1", "workitem.v1", "event.v1", "scorecard.v1", "metrics.v1", "config.v1"):
        assert not walk(contracts.schema(name)) & FORBIDDEN_FIELDS, name
