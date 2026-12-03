"""The EWS inventory (Design 4.4, F7): apps and scripts that use EWS, with owner and a path to Graph, never content."""

import dataclasses
import datetime as dt
from collections.abc import Iterator

from emh.adapters.fakes.filing import MemoryFiles
from emh.filing.ews_inventory import EXCHANGE_ONLINE, FINAL_SHUTDOWN, apps, scripts
from emh.ports.files import FileMeta

GRAPH = "00000003-0000-0000-c000-000000000000"  # Microsoft Graph, for an app that already moved


def test_apps_with_an_ews_permission_are_listed_with_their_owner() -> None:
    export = [
        {
            "app_id": "b1",
            "name": "MODEL archive sync",
            "owner": "MODEL\\john.doe",
            "permissions": [{"resource": EXCHANGE_ONLINE, "value": "full_access_as_app", "type": "Role"}],
        },
        {
            "app_id": "a2",
            "name": "MODEL desk add-in",
            "owner": None,
            "permissions": [
                {"resource": EXCHANGE_ONLINE, "value": "EWS.AccessAsUser.All", "type": "Scope"},
                {"resource": EXCHANGE_ONLINE, "value": "EWS.Future.Scope", "type": "Scope"},
            ],
        },
        {"app_id": "c3", "name": "MODEL graph app", "permissions": [{"resource": GRAPH, "value": "Mail.Read", "type": "Role"}]},
        {"app_id": "d4", "name": "MODEL odd app", "permissions": [{"resource": GRAPH, "value": "full_access_as_app"}]},
        {"app_id": "e5", "name": "MODEL empty app"},
    ]
    found = apps(export)
    assert [(f.ref, f.evidence, f.owner) for f in found] == [
        ("a2", ("EWS.AccessAsUser.All", "EWS.Future.Scope"), None),
        ("b1", ("full_access_as_app",), "MODEL\\john.doe"),
    ]
    assert all(f.deadline == FINAL_SHUTDOWN == dt.date(2027, 4, 1) and "RBAC for Applications" in f.migration for f in found)


def test_scripts_report_patterns_and_lines_never_the_lines_themselves() -> None:
    f = MemoryFiles()
    model_line = '$svc.Credentials = "MODEL-not-a-secret"; $url = "https://mail.example.org/EWS/Exchange.asmx"'
    script = "\n".join(["# MODEL mailbox report", "Add-Type -Path Microsoft.Exchange.WebServices.dll", "", "", model_line])
    f.add("scripts", "jobs/report.ps1", script.encode())
    f.add("scripts", "jobs/clean.py", b"import msal  # already Graph\n")
    f.add("scripts", "jobs/huge.js", b"x" * 5000)
    f.add("scripts", "jobs/locked.ps1", b"ExchangeService")
    f.add("scripts", "jobs/readme.md", b"exchangelib")
    f.add("tools", "sync/legacy.py", b"from exchangelib import Account\n")
    f.locked.add(("scripts", "jobs/locked.ps1"))
    found = scripts(f, {"HOU-SCRIPTS": "scripts", "HOU-TOOLS": "tools"}, max_bytes=1000)
    by_ref = {x.ref: x for x in found}
    report = by_ref["HOU-SCRIPTS:jobs/report.ps1"]
    assert (report.evidence, report.lines, report.status) == (("ews_endpoint", "ews_managed_api"), (2, 5), "uses_ews")
    assert report.migration == "Microsoft Graph REST API v1.0; Microsoft Graph SDK for .NET"
    assert by_ref["HOU-SCRIPTS:jobs/huge.js"].status == "too_large"
    assert by_ref["HOU-SCRIPTS:jobs/locked.ps1"].status == "unreadable"
    assert by_ref["HOU-TOOLS:sync/legacy.py"].evidence == ("exchangelib",)
    assert "HOU-SCRIPTS:jobs/clean.py" not in by_ref and "HOU-SCRIPTS:jobs/readme.md" not in by_ref  # .md is not scanned
    text = repr([dataclasses.astuple(x) for x in found])
    assert "MODEL-not-a-secret" not in text and "Exchange.asmx" not in text and "Add-Type" not in text


class Stale(MemoryFiles):
    """A listing whose size is older than the file: the read finds more than the walk said."""

    def walk(self, root: str, suffixes: tuple[str, ...]) -> Iterator[FileMeta]:
        for meta in super().walk(root, suffixes):
            yield dataclasses.replace(meta, size=10)


def test_a_script_larger_than_its_listing_is_not_scanned() -> None:
    stale = Stale()
    stale.add("scripts", "a.ps1", b"ExchangeService " * 100)
    (finding,) = scripts(stale, {"R": "scripts"}, max_bytes=1000)
    assert finding.status == "too_large" and finding.evidence == ()
    f = MemoryFiles()
    f.add("scripts", "a.ps1", b"ExchangeService ExchangeService")
    (fine,) = scripts(f, {"R": "scripts"})
    assert fine.evidence == ("ews_service_class",) and fine.lines == (1,)


def test_g_f60_more_ways_to_use_ews_are_found() -> None:
    f = MemoryFiles()
    f.add("scripts", "binding.cs", b"var svc = new ExchangeServiceBinding();")
    f.add("scripts", "discover.ps1", b'$u = "https://mail.example.org/autodiscover/autodiscover.svc"')
    f.add("scripts", "Sync.java", b"import com.independentsoft.exchange.Service;")
    f.add("scripts", "nothing.py", b'model_line = "MODEL-not-a-secret"  # and no EWS at all')
    found = {x.ref: x.evidence for x in scripts(f, {"R": "scripts"})}
    assert found == {
        "R:binding.cs": ("ews_service_class",),
        "R:discover.ps1": ("ews_autodiscover",),
        "R:Sync.java": ("independentsoft",),
    }
    by_id = [
        {"app_id": "f6", "permissions": [{"resource": EXCHANGE_ONLINE, "value": "dc890d15-9560-4a4c-9b7f-a736ec74ec40"}]},
        {"app_id": "g7", "permissions": [{"resource": EXCHANGE_ONLINE, "value": "3b5f3d61-589b-4a3c-a359-5dd4b5ee5bd5"}]},
    ]
    assert [x.ref for x in apps(by_id)] == ["f6", "g7"]  # an export that kept the permission IDs
