"""The plan of a default inbox (Design 2B.1, 2B.2): which folders and master categories a template wants in one
registered mailbox, each with the action key that is its identity.

Keys name the template, the area or the client and the child's purpose, never the version (C-01), so a new version
re-keys nothing. Area 99 belongs to the people and is never planned (U10). Client folders live under area 10 and are
named `{tier}{rank} {org_code} {org_name}`, sanitized and capped; a name that collides with an area name is refused,
compared after the same sanitizing and without case (EM14 G-F30).
"""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain.enums import CategoryCode, Effect
from emh.domain.errors import DomainError
from emh.domain.keys import ActionKey, template_category_id, template_folder_id

INBOX = "inbox"
CLIENT_AREA = "10"
_NAME_CHARS = re.compile(r"[^A-Za-z0-9 .,&()'+-]")
# Latin letters that Unicode does not decompose into a base letter and a mark (C-05), written as escapes.
_FOLD = str.maketrans(
    {
        "\u00c6": "AE", "\u00e6": "ae", "\u0152": "OE", "\u0153": "oe", "\u00d8": "O", "\u00f8": "o",
        "\u0141": "L", "\u0142": "l", "\u0110": "D", "\u0111": "d", "\u00d0": "D", "\u00f0": "d",
        "\u00de": "Th", "\u00fe": "th", "\u0126": "H", "\u0127": "h", "\u0131": "i", "\u00df": "ss",
        "\u1e9e": "SS",
    }
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Planned:
    effect: Effect  # folder.ensure or category.ensure
    business_id: str
    name: str
    parent: str  # INBOX, or the business ID of the parent folder
    color: str | None = None

    def label(self, mailbox: str) -> str:
        return ActionKey(self.effect, self.business_id, mailbox, "none").label()


def sanitize(name: str, limit: int) -> str:
    """An allowlist of characters and a length cap (Design 2B.2).

    A Latin letter keeps its base letter and loses only its accent (C-05): NFKC first, then a small table for the
    letters Unicode does not decompose, then NFKD without the combining marks. A letter of another script has no
    Latin base and falls away; the organization code in the name still names the client.
    """
    text = unicodedata.normalize("NFKC", name).translate(_FOLD)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    text = _NAME_CHARS.sub("", text)
    text = re.sub(r" {2,}", " ", text).strip()
    return text[:limit].rstrip()


def plan(template: Mapping[str, Any], clients: Mapping[str, str], prefixes: Mapping[str, str]) -> list[Planned]:
    """`clients`: CargoWise code to display name, the desk's list (W21); `prefixes`: code to `{tier}{rank}` (2B.8)."""
    tid = str(template["template"])
    out = [
        Planned(Effect.CATEGORY_ENSURE, template_category_id(tid, CategoryCode(c["code"])), c["name"], "", c["color"])
        for c in template["categories"]
    ]
    area_names: set[str] = set()
    for area in template["areas"]:
        if area.get("managed") is False:
            continue
        area_id = template_folder_id(tid, area=area["code"])
        out.append(Planned(Effect.FOLDER_ENSURE, area_id, area["name"], INBOX))
        area_names.add(area["name"])
        for child in area.get("children", []):
            child_id = template_folder_id(tid, area=area["code"], purpose=child["purpose"])
            out.append(Planned(Effect.FOLDER_ENSURE, child_id, child["name"], area_id))
            area_names.add(child["name"])
    area_names |= {a["name"] for a in template["areas"]}
    taken = {_folded(n) for n in area_names}
    spec = template["client_folder"]
    parent = template_folder_id(tid, area=CLIENT_AREA)
    if set(prefixes) != set(clients):
        raise DomainError("template.clients", "every client needs its tier prefix, and only clients")
    for code in sorted(clients):
        name = sanitize(
            spec["name"].format(tier=prefixes[code][0], rank=prefixes[code][1:], org_code=code, org_name=clients[code]),
            int(spec["name_max_length"]),
        )
        if _folded(name) in taken:
            raise DomainError("template.name", f"{code}: the folder name collides with an area")
        client_id = template_folder_id(tid, client=code)
        out.append(Planned(Effect.FOLDER_ENSURE, client_id, name, parent))
        out += [
            Planned(Effect.FOLDER_ENSURE, template_folder_id(tid, client=code, purpose=c["purpose"]), c["name"], client_id)
            for c in spec["children"]
        ]
    return out


def _folded(name: str) -> str:
    """A name as a collision sees it: sanitized like a client folder, without case."""
    return sanitize(name, 10_000).casefold()
