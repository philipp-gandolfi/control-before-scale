"""The template folder a message belongs in (Design 2B.1, IN8), from the routing table of its template.

A route names a client child (`client/2 Shipments`), an area (`30 Carriers and agents`) or an area's child
(`20 Quotes/21 Open`). A folder's identity is the action key of its `folder.ensure` row, which names the template, the
area or the client, and the child's purpose, never a name or a position (EM11 G-E03), so a renamed folder is still
found. The answer is a destination, or the reason there is none:

- `review`: the route is `inbox_and_review`; the message stays in the inbox for a person
- `unrouted`: the template has no route for the class, or for this branch of it
- `no_client_folder`: the route needs a client folder, and the job's customer is not one of the desk's clients
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain.enums import Effect, MessageClass
from emh.domain.keys import ActionKey, template_folder_id

REVIEW = "inbox_and_review"
SHORT = {"proof_of_delivery": "pod"}  # the template's short branch names for document types (Blueprint v5)


@dataclass(frozen=True, slots=True)
class Destination:
    business_id: str  # the folder's `folder.ensure` business ID
    name: str  # the route as the template writes it, for the plan a person reads

    def label(self, mailbox: str) -> str:
        """The folder's identity in one mailbox: the key label its extended property carries (Design 2B.2)."""
        return ActionKey(Effect.FOLDER_ENSURE, self.business_id, mailbox, "none").label()


def _branch(route: Mapping[str, str], *, has_job: bool, documents: Collection[str]) -> str | None:
    if "with_job" in route or "without_job" in route:
        return route.get("with_job" if has_job else "without_job")
    for document in sorted(documents):
        found = route.get(SHORT.get(document, document))
        if found is not None:
            return found
    return route.get("default")


def folder(template: Mapping[str, Any], target: str, *, client: str | None) -> Destination | str:
    """The destination a route's target names, or `review`, `unrouted` or `no_client_folder`."""
    if target == REVIEW:
        return "review"
    tid = str(template["template"])
    if target.startswith("client/"):
        child = target.removeprefix("client/")
        purposes = {c["name"]: c["purpose"] for c in template["client_folder"]["children"]}
        if child not in purposes:
            return "unrouted"
        if client is None:
            return "no_client_folder"
        return Destination(template_folder_id(tid, client=client, purpose=purposes[child]), target)
    head, _, child = target.partition("/")
    for area in template["areas"]:
        if area["name"] != head or area.get("managed") is False:
            continue
        if not child:
            return Destination(template_folder_id(tid, area=area["code"]), target)
        for c in area.get("children", []):
            if c["name"] == child:
                return Destination(template_folder_id(tid, area=area["code"], purpose=c["purpose"]), target)
    return "unrouted"


def destination(
    template: Mapping[str, Any],
    message_class: MessageClass,
    *,
    client: str | None,
    has_job: bool,
    documents: Collection[str] = (),
) -> Destination | str:
    """Where the template files a message of this class; `client` is the job's customer, if it is the desk's."""
    route = template["routing"].get(message_class.value)
    if route is None:
        return "unrouted"
    target = route if isinstance(route, str) else _branch(route, has_job=has_job, documents=documents)
    if target is None:
        return "unrouted"
    return folder(template, target, client=client)


def expiry(template: Mapping[str, Any]) -> Destination | str:
    """The folder an expired quote moves to (`quotes.on_expiry.move_to`, a child's name or a route)."""
    target = str(template["quotes"]["on_expiry"]["move_to"])
    for area in template["areas"]:
        if any(c["name"] == target for c in area.get("children", [])):
            return folder(template, f"{area['name']}/{target}", client=None)
    return folder(template, target, client=None)


def child_folder(template: Mapping[str, Any], purpose: str) -> Destination | None:
    """The one managed area child with this purpose, such as the folder for duplicates and noise."""
    tid = str(template["template"])
    found = [
        Destination(template_folder_id(tid, area=a["code"], purpose=c["purpose"]), f"{a['name']}/{c['name']}")
        for a in template["areas"]
        if a.get("managed", True)
        for c in a.get("children", [])
        if c["purpose"] == purpose
    ]
    return found[0] if len(found) == 1 else None
