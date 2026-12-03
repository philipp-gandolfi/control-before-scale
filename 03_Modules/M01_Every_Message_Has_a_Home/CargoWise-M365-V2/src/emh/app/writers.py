"""The effect writers the app wires (C7; Design 5.10; O18, O19): only the effects named in EMH_WRITERS, each after its
tenant test in `docs/tenant-tests.md` has passed. An effect without a writer has no target, so its rows stay `shadow`
and the dispatcher never claims them.

- **Locator:** a category or a draft acts on the work item's copy in one mailbox. The work item keeps the copy's ID
  only as a hash; the page worker kept the ID itself beside that hash when it read the copy (`locator`, C7). A copy
  that V2 never read has no locator, and the writer refuses the call.
- **Category names** come from the template in force, code to display name, as the master categories were created.
- **The draft's text** is composed again at the time of the call from the template's text, the work item's job and
  the read model in force (O18): the store keeps no text. A text that names a payment field is refused, as at the
  proposal.
"""

from collections.abc import Callable, Mapping
from typing import Any

from emh.adapters.graph import writers
from emh.adapters.sql.store import SqlStore
from emh.app.settings import AppSettings
from emh.domain.enums import Effect
from emh.inbound import draft
from emh.ports.effects import CallRejectedError, EffectTarget

WRITABLE = frozenset({
    Effect.CATEGORY_SET, Effect.CATEGORY_REMOVE, Effect.CATEGORY_ENSURE, Effect.FOLDER_ENSURE, Effect.FOLDER_RENAME,
    Effect.FOLDER_MOVE, Effect.FOLDER_MOVE_REVERSE, Effect.DRAFT_CREATE, Effect.SCORECARD_PUBLISH,
})  # fmt: skip


def locator(store: SqlStore) -> writers.Locate:
    """(mailbox code, work item ID) -> the immutable ID of the work item's copy in that mailbox, or None."""

    def locate(code: str, workitem_id: str) -> str | None:
        doc = store.get_workitem(workitem_id) or {}
        for delivery in doc.get("deliveries") or []:
            if delivery.get("mailbox_code") == code:
                found = store.locate(code, str(delivery["immutable_id_hash"]))
                if found is not None:
                    return found
        return None

    return locate


def category_names(template: Mapping[str, Any]) -> dict[str, str]:
    return {str(c["code"]): str(c["name"]) for c in template.get("categories") or []}


def composer(store: SqlStore, config: Mapping[str, Any], readmodel: Mapping[str, Any], portal: str) -> writers.Compose:
    teams = {str(m["code"]): str(m["team_code"]) for m in config.get("mailboxes") or []}

    def compose(action: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
        workitem = str(action["key"]["business_id"]).split("|")[0].removeprefix("workitem:")
        number = (store.get_workitem(workitem) or {}).get("job")
        job = next((j for j in readmodel.get("jobs") or [] if number is not None and j["job_number"] == number), None)
        team = teams.get(str(action["key"]["target_instance"]))
        if number is None or job is None or team is None:
            raise CallRejectedError("the job or the team of the draft is no longer known")
        text = draft.status_text(str(payload.get("language") or "en"), job_number=str(number), job=job, portal=portal, team=team)
        if draft.PAYMENT_FIELDS.search(text):
            raise CallRejectedError("payment_field")
        return text

    return compose


def targets(
    settings: AppSettings,
    token: Callable[[], str],
    *,
    locate: writers.Locate,
    names: Mapping[str, str],
    compose: writers.Compose | None,
    clock: Callable[[], float],
    transport: Any = None,  # an httpx transport, for the tests only
) -> dict[Effect, EffectTarget]:
    """The writers of the effects in EMH_WRITERS. A draft writer needs a composer: without a read model in force, the
    sweep wires none, and the draft rows wait."""
    if not settings.writers:
        return {}
    graph = writers.Graph(token, transport=transport)
    registry = settings.mailboxes
    folders = writers.FolderWriter(graph, registry, clock)
    category, move = writers.CategoryWriter(graph, registry, locate, names), writers.MoveWriter(graph, registry, folders)
    made: dict[Effect, EffectTarget] = {
        Effect.CATEGORY_SET: category,
        Effect.CATEGORY_REMOVE: category,
        Effect.CATEGORY_ENSURE: writers.MasterCategoryWriter(graph, registry),
        Effect.FOLDER_ENSURE: folders,
        Effect.FOLDER_RENAME: folders,
        Effect.FOLDER_MOVE: move,
        Effect.FOLDER_MOVE_REVERSE: move,
    }
    if compose is not None:
        made[Effect.DRAFT_CREATE] = writers.DraftWriter(graph, registry, locate, compose)
    if settings.scorecard_drive is not None:
        made[Effect.SCORECARD_PUBLISH] = writers.ScorecardFileWriter(graph, settings.scorecard_drive)
    return {effect: target for effect, target in made.items() if effect in settings.writers}
