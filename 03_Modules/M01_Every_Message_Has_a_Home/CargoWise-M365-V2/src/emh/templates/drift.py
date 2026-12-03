"""The drift check (Design 2B.2): what differs between the plan and the mailbox, reported to the desk lead weekly.

Drift is never repaired by the system. This module reads and reports; it imports nothing that writes (a static test
holds it to that, so the report-mode path contains no folder-create call).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from emh.domain.enums import Effect
from emh.ports.layout import Layout
from emh.templates.plan import Planned


@dataclass(frozen=True, slots=True, order=True)
class DriftLine:
    kind: str  # missing, renamed, color, unmanaged
    key: str  # the business ID, or the name of a folder without a key
    detail: str


def drift(planned: Sequence[Planned], mailbox: str, layout: Layout) -> list[DriftLine]:
    folders = list(layout.folders(mailbox))
    by_prop = {f.prop: f for f in folders if f.prop is not None}
    categories = {c.name: c.color for c in layout.categories(mailbox)}
    managed: set[str] = set()
    lines: list[DriftLine] = []
    for p in planned:
        if p.effect is Effect.CATEGORY_ENSURE:
            if p.name not in categories:
                lines.append(DriftLine("missing", p.business_id, p.name))
            elif categories[p.name] != p.color:
                lines.append(DriftLine("color", p.business_id, f"{categories[p.name]} instead of {p.color}"))
            continue
        label = p.label(mailbox)
        managed.add(label)
        found = by_prop.get(label)
        if found is None:
            lines.append(DriftLine("missing", p.business_id, p.name))
        elif found.name != p.name:
            lines.append(DriftLine("renamed", p.business_id, f"{found.name} instead of {p.name}"))
    lines += [
        DriftLine("unmanaged", f.name, "a folder without a key inside a managed folder")
        for f in folders
        if f.prop is None and f.parent in managed
    ]
    return sorted(lines)
