"""Record classes, labels and the archive rule (Design 2B.6, 4.1, 4.2; M30, ADR-012).

- **Retention** comes from the filing matrix: a record class and a label per data type. Compliance sets the length;
  V2 applies none, and the move to the archive is independent of how long a record is kept.
- **The archive rule:** while eDocs writes are off (ENT2), no archive tag shorter than 730 days goes on a pilot
  mailbox, because the mailbox copy is the only copy of the record and Graph cannot read the archive (F1, EM07
  G-B06). The default age is checked by the template contract; this check adds the personal-tag exceptions on the
  folders the template manages. A tag the person chooses may be shorter, so it is refused there too (EM16 G-F46).
  Area 99 belongs to its person.
- **An exception names a folder of the template.** template.v1 revision 6 keys exceptions by the template's folder
  name; the check resolves each name to the folder's identity, the business ID of its `folder.ensure` row, and refuses
  a name that names no folder or two. Exchange applies the tag to the folder that carries that identity, never to a
  display name a clerk may have changed (C5, O22).
- **The 365-day age** follows only as a counted migration in a new MRM policy per approved mailbox (EM08-48): the
  number of items it will move on its first run is shown before it is applied.
"""

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain.keys import template_folder_id
from emh.filing.matrix import Basis, DataType, FilingMatrix

UNTIL_EDOCS_MIN_DAYS = 730
EXCEPTION_DAYS: Mapping[str, int | None] = {  # the age a personal-tag exception moves at; None: never, or the person's
    "personal_tag_user_choice": None,
    "personal_1_year_move": 365,
    "personal_5_year_move": 1825,
    "personal_never_move": None,
}


@dataclass(frozen=True, slots=True)
class Retention:
    data_type: DataType
    record_class: str
    basis: Basis
    label: str | None
    legal_hold: str
    proposed_years: int | None  # a proposal for compliance to sign, never applied


def retention(matrix: FilingMatrix, data_type: DataType) -> Retention:
    r = matrix.row(data_type)
    return Retention(data_type, r.retention.record_class, r.retention.basis, r.label, r.legal_hold, r.retention.proposed_years)


def folders(template: Mapping[str, Any]) -> dict[str, list[tuple[str, bool]]]:
    """Every folder name of the template, with each folder it names: its identity and whether the template manages it."""
    tid = str(template["template"])
    out: dict[str, list[tuple[str, bool]]] = {}
    for area in template["areas"]:
        managed = bool(area.get("managed", True))
        identity = template_folder_id(tid, area=area["code"]) if managed else f"unmanaged:{area['code']}"
        out.setdefault(area["name"], []).append((identity, managed))
        for c in area.get("children", []):
            child = template_folder_id(tid, area=area["code"], purpose=c["purpose"]) if managed else f"unmanaged:{area['code']}"
            out.setdefault(c["name"], []).append((child, managed))
    for c in template["client_folder"]["children"]:  # one per client; the identity names the purpose, any client
        out.setdefault(c["name"], []).append((f"template:{tid}|client:*|purpose:{c['purpose']}", True))
    return out


def archive_errors(config: Mapping[str, Any], template: Mapping[str, Any]) -> list[str]:
    """What breaks the archive rule for this configuration and template (config.v1, template.v1)."""
    days = template["archive"]["move_to_archive_after_days"]
    errors: list[str] = []
    if days["until_edocs"] < UNTIL_EDOCS_MIN_DAYS:
        errors.append(f"default archive age {days['until_edocs']} days is below {UNTIL_EDOCS_MIN_DAYS}")
    known = folders(template)
    for name, kind in sorted(template["archive"].get("exceptions", {}).items()):
        found = known.get(name, [])
        if len(found) != 1:
            errors.append(f"{name}: an exception names {'no folder' if not found else 'two folders'} of the template")
            continue
        (_identity, managed) = found[0]
        if config["edocs_write"] or not managed:
            continue
        age = EXCEPTION_DAYS[kind]
        if kind == "personal_tag_user_choice":
            errors.append(f"{name}: a tag the person chooses may be shorter than 730 days while eDocs writes are off")
        elif age is not None and age < UNTIL_EDOCS_MIN_DAYS:
            errors.append(f"{name}: a {age}-day archive tag while eDocs writes are off")
    return errors


def migration_count(received: Iterable[dt.datetime], *, after_days: int, today: dt.date) -> int:
    """How many items in the primary mailbox a shorter archive age would move on its first run (Design 4.2)."""
    limit = today - dt.timedelta(days=after_days)
    return sum(1 for at in received if at.date() < limit)
