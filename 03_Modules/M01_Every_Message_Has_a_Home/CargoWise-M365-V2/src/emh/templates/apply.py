"""Apply a template (Design 2B.2): a dry run that shows what would be created or renamed, then rows in the outbox.

The provisioner is just-in-time: it reads folders by their property and master categories by name, proposes the
difference, and after the desk lead confirms, records one row per change. It never deletes: renames follow the plan,
empty folders are reported, and a rollback is a drift line. Rows are recorded parent first, so the dispatcher, which
takes due rows by creation time, creates a parent before its children.

A folder has one `folder.rename` key (action.v1 revision 6). A second rename of the same folder is therefore not
recorded again; it stays a drift line for a person until Appendix D gives renames a counter (O15).
"""

import datetime as dt
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from emh.domain.enums import Effect
from emh.domain.keys import ActionKey
from emh.effects.outbox import Admission, record
from emh.ports.layout import Layout
from emh.ports.store import ActionStore
from emh.templates.plan import INBOX, Planned


@dataclass(frozen=True, slots=True)
class Change:
    kind: Literal["create", "rename"]
    planned: Planned
    current: str | None  # the name found today, for a rename


def dry_run(planned: Sequence[Planned], mailbox: str, layout: Layout) -> list[Change]:
    folders = {f.prop: f for f in layout.folders(mailbox) if f.prop is not None}
    categories = {c.name for c in layout.categories(mailbox)}
    out: list[Change] = []
    for p in planned:
        if p.effect is Effect.CATEGORY_ENSURE:
            if p.name not in categories:
                out.append(Change("create", p, None))
            continue
        found = folders.get(p.label(mailbox))
        if found is None:
            out.append(Change("create", p, None))
        elif found.name != p.name:
            out.append(Change("rename", p, found.name))
    return out


def apply(
    changes: Iterable[Change],
    mailbox: str,
    store: ActionStore,
    admission: Admission,
    *,
    template_version: str,
    at: dt.datetime,
) -> list[str]:
    """Record the confirmed changes; return the status each key holds afterwards."""
    statuses: list[str] = []
    for i, change in enumerate(changes):
        p = change.planned
        effect = Effect.FOLDER_RENAME if change.kind == "rename" else p.effect
        key = ActionKey(effect, p.business_id, mailbox, "none")
        created = at + dt.timedelta(microseconds=i)  # parent first: plan order is creation order
        row = {
            "schema_version": "action.v1",
            "key": key.as_dict(),
            "key_hash": key.key_hash(),
            "canonical_tuple_b64": key.tuple_b64(),
            "key_label": key.label(),
            "status": "shadow",
            "fence": 0,
            "calls": 0,
            "rule": {"rule_id": f"template-{effect.value}", "rule_version": template_version},
            "mode": "shadow",
            "created_at": created.isoformat(),
        }
        if p.effect is Effect.CATEGORY_ENSURE:
            payload = {"name": p.name, "color": p.color}
        elif change.kind == "rename":
            payload = {"folder_label": p.label(mailbox), "name": p.name}
        else:
            parent = INBOX if p.parent == INBOX else Planned(Effect.FOLDER_ENSURE, p.parent, "", "").label(mailbox)
            payload = {"parent": parent, "name": p.name}
        statuses.append(record(store, row, payload, admission, at=created))
    return statuses
