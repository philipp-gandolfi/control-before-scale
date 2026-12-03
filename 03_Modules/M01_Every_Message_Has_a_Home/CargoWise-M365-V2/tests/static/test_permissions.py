"""C5: the declared permissions are the ones the code and the templates use, no more (Engineering Standard 3, "Rechte")."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = (ROOT / "docs" / "permissions.md").read_text(encoding="utf-8")
GUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def _section(title: str) -> str:
    return DOC.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0]


def _rows(title: str) -> list[list[str]]:
    rows = [line for line in _section(title).splitlines() if line.startswith("| ") and not line.startswith("|---")]
    return [[c.strip() for c in row.strip("|").split("|")] for row in rows[1:]]


def test_the_azure_roles_are_exactly_the_ones_bicep_assigns() -> None:
    """The templates name a GUID only as a role definition; every one of them is declared, and every declared one used."""
    declared = {row[1]: row[3] for row in _rows("Azure roles")}
    used = {g for path in (ROOT / "infra").rglob("*.bicep") for g in re.findall(rf"'({GUID})'", path.read_text(encoding="utf-8"))}
    assert used == set(declared), used ^ set(declared)
    assert set(declared.values()) == {"runtime"}


def test_no_wide_azure_role_is_assigned_by_the_templates() -> None:
    for path in (ROOT / "infra").rglob("*.bicep"):
        text = path.read_text(encoding="utf-8")
        for wide in (
            "8e3af657-a8ff-443c-a75c-2fe8c4bcb635",
            "b24988ac-6180-42a0-ab88-20f7382dd24c",
            "18d7d88d-d35e-4fb5-a5c3-7773c20a72d9",
        ):
            assert wide not in text, (path.name, wide)  # Owner, Contributor, User Access Administrator


def test_graph_permissions_granted_in_c5_are_mail_read_only() -> None:
    granted = [row for row in _rows("Microsoft Graph application permissions") if row[3].startswith("C5")]
    assert [(row[0], row[1]) for row in granted] == [("Mail.Read", "runtime")]
    others = [row for row in _rows("Microsoft Graph application permissions") if not row[3].startswith("C5")]
    assert all(row[3].startswith("not granted") for row in others)


def test_the_package_calls_graph_only_where_mail_read_suffices() -> None:
    writer = (ROOT / "src" / "emh" / "adapters" / "graph" / "subscriptions.py").read_text(encoding="utf-8")
    assert "RESOURCE = \"users/{}/mailFolders('inbox')/messages\"" in writer  # a message subscription needs Mail.Read
    probe = (ROOT / "src" / "emh" / "app" / "probe.py").read_text(encoding="utf-8")
    assert '"$select": "id"' in probe


def test_the_exchange_roles_the_module_can_assign_are_declared() -> None:
    module = (ROOT / "exchange" / "EmhExchange" / "EmhExchange.psm1").read_text(encoding="utf-8")
    (allowed,) = re.findall(r"\[ValidateSet\(('Application Mail\.[^)]+)\)\]", module)
    roles = set(re.findall(r"'([^']+)'", allowed))
    declared = {row[0] for row in _rows("Exchange Online roles")}
    assert roles == {"Application Mail.Read", "Application Mail.ReadWrite"} and roles <= declared
    assert "[string[]] $Roles = @('Application Mail.Read')" in module


def test_the_append_only_journal_is_declared_and_prepared() -> None:
    sql = (ROOT / "docs" / "sql" / "azure-sql.v1.sql").read_text(encoding="utf-8")
    assert "DENY UPDATE, DELETE ON dbo.filing_journal TO emh_runtime" in sql
    assert "DENY UPDATE and DELETE" in _section("Database")
