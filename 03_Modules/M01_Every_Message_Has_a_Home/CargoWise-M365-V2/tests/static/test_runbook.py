"""C5: the runbook covers every alarm and every procedure of Design 5.9, and its first page names who may change the
firewalls (Engineering Standard 6)."""

import re
from pathlib import Path

from emh.obs import catalog
from emh.obs.alarms import UNKNOWN

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK = (ROOT / "docs" / "runbook.md").read_text(encoding="utf-8")
HEADINGS = re.findall(r"(?m)^## (.+)$", RUNBOOK)


def _slug(heading: str) -> str:
    return re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")


def test_the_first_page_names_who_may_change_the_firewalls() -> None:
    assert HEADINGS[0] == "Who may change what"
    first = RUNBOOK.split("\n## ", 2)[1]
    assert "storage firewall" in first and "SQL Server firewall" in first and "Key Vault" in first


def test_every_procedure_of_design_5_9_has_its_section() -> None:
    for name in ("Start", "Stop", "Mode change", "Freezing a mailbox", "Reversal", "Replay of dead letters", "Cursor reset",
                 "Permission change", "Emergency stop", "folder.ensure has no rollback by deletion"):  # fmt: skip
        assert name in HEADINGS, name


def test_every_alarm_has_its_section() -> None:
    anchors = set(re.findall(r'<a id="(alarm-[a-z0-9-]+)"></a>', RUNBOOK))
    wanted = {a.runbook for a in catalog.load().alarms.values()} | {UNKNOWN.replace(".", "-")}
    assert wanted == anchors, wanted ^ anchors


def test_every_link_inside_the_runbook_lands() -> None:
    targets = set(re.findall(r'<a id="([a-z0-9-]+)"></a>', RUNBOOK)) | {_slug(h) for h in HEADINGS}
    links = set(re.findall(r"\]\(#([a-z0-9-]+)\)", RUNBOOK))
    assert links and links <= targets, links - targets


def test_the_runbook_names_the_switched_off_functions_and_the_open_items() -> None:
    for word in ("AzureWebJobs.delta_page_worker.Disabled", "AzureWebJobs.outbox_sweeper.Disabled", "O16", "O28", "EMH_FROZEN"):
        assert word in RUNBOOK, word


LABELS = ("**Means:**", "**In C5:**", "**Check:**", "**Do:**", "**Escalate:**", "**Closed when:**")


def test_every_alarm_section_says_what_it_means_what_to_do_and_when_it_is_closed() -> None:
    """EM18: the person on call needs the same six answers for every alarm, in the same order."""
    sections = re.split(r'(?m)^<a id="(alarm-[a-z0-9-]+)"></a>\n', RUNBOOK.split("\n## Alarms\n", 1)[1])[1:]
    assert len(sections) == 2 * len({a.runbook for a in catalog.load().alarms.values()} | {"alarm-unknown"})
    for anchor, body in zip(sections[::2], sections[1::2], strict=True):
        positions = [body.find(label) for label in LABELS]
        assert all(p > 0 for p in positions) and positions == sorted(positions), anchor


def test_the_runbook_holds_no_unsafe_shortcut() -> None:
    """EM18-08, 13, 22, 30, 58: phrases that promised too much or asked for a repair by hand."""
    for phrase in ("Nothing is lost", "close the row by hand", "keep one by hand", "remove it by hand", "to NULL",
                   "--value", "is no deployment"):  # fmt: skip
        assert phrase not in RUNBOOK, phrase
    assert "## Before the pilot" in RUNBOOK and "**Not in C5" in RUNBOOK
