"""The Monday Scorecard as outbox rows (Design 6.4; ENT19; EM07 G-B01; C6 v1).

Per ISO week and audience, two rows with the window `<week>@<zone>`:
- `scorecard.publish`: the page at its own path, `<site>/<week>/<audience>.html`, with its SHA-256; the payload also
  holds the document, so next week's comparisons read what was published, and the forward-only "latest" pointer,
  which a target moves only to a newer week, never back to an older one that was caught up.
- `scorecard.mail.draft`: a draft with the link in the service mailbox. A person sends it: V2 proposes no
  `scorecard.mail.send` until the lost-response test passes on that mailbox (config.v1 `scorecard.send_mail`).

The action key is the guarantee of "at most one report per week and audience": a second run of the same week finds
the row and records nothing new, a late run catches the week up under the same key, and a week whose data is stale
is not recorded at all, so a later run with fresh data can still publish it. The rows are admitted like any other:
in `report` and `shadow` they are intended only when their target is dispatchable (Design 5.10); until the
SharePoint writer exists (O18, O19) they stay `shadow`, with the page in the payload. Once the writer is accepted,
`promote` offers a shadow row to the outbox again with the payload it was recorded with, so the page that is
published is the one counted on its Monday, never a count made again (EM22 G-F82).
"""

import datetime as dt
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from emh.domain.enums import Effect
from emh.domain.keys import ActionKey
from emh.domain.model import Action
from emh.effects import outbox
from emh.effects.outbox import Admission
from emh.measure.charter import Charter
from emh.ports.store import ActionStore


def path(site: str, week: str, audience: str) -> str:
    return f"{site}/{week}/{audience}.html"


def latest(site: str, audience: str) -> str:
    return f"{site}/latest/{audience}.html"


def _key(effect: Effect, audience: str, target: str, window_id: str) -> ActionKey:
    return ActionKey(effect, f"scorecard:{audience}", target, window_id)


def publish_key(charter: Charter, week: str, audience: str, zone_name: str) -> ActionKey:
    return _key(Effect.SCORECARD_PUBLISH, audience, charter.site, f"{week}@{zone_name}")


def draft_key(charter: Charter, week: str, audience: str, zone_name: str) -> ActionKey:
    return _key(Effect.SCORECARD_MAIL_DRAFT, audience, charter.service_mailbox, f"{week}@{zone_name}")


def keys(charter: Charter, week: str, audience: str, zone_name: str) -> tuple[ActionKey, ActionKey]:
    """The page's key and the draft's key of one week and audience."""
    return publish_key(charter, week, audience, zone_name), draft_key(charter, week, audience, zone_name)


def _row(key: ActionKey, rule_version: str, at: dt.datetime) -> dict[str, Any]:
    row = {
        "schema_version": "action.v1",
        "key": key.as_dict(),
        "key_hash": key.key_hash(),
        "canonical_tuple_b64": key.tuple_b64(),
        "key_label": key.label(),
        "status": "shadow",
        "fence": 0,
        "calls": 0,
        "rule": {"rule_id": "scorecard", "rule_version": rule_version},
        "mode": "shadow",
        "created_at": at.isoformat(),
    }
    return Action.from_obj(row).to_obj()


@dataclass(frozen=True, slots=True)
class Publication:
    week: str
    audience: str
    rows: tuple[tuple[dict[str, Any], dict[str, Any]], ...]  # (row, payload): the page, then the draft


def plan(doc: Mapping[str, Any], page: str, charter: Charter, *, at: dt.datetime) -> Publication:
    week, audience = str(doc["week"]), str(doc["audience"])
    if doc["quality"]["stale"]:
        raise ValueError("a stale scorecard is never published: an alarm replaces it (Design 6.4)")
    zone_name = str(doc["window_id"]).split("@", 1)[1]
    where = path(charter.site, week, audience)
    page_row = _row(publish_key(charter, week, audience, zone_name), charter.charter_version, at)
    page_payload = {
        "path": where,
        "digest": hashlib.sha256(page.encode("utf-8")).hexdigest(),
        "latest": latest(charter.site, audience),
        "week": week,
        "html": page,
        "document": dict(doc),
    }
    draft = draft_key(charter, week, audience, zone_name)
    draft_payload = {"path": where, "week": week, "audience": audience}
    return Publication(week, audience, ((page_row, page_payload), (_row(draft, charter.charter_version, at), draft_payload)))


def mail_admission(page_status: str | None, admission: Admission) -> Admission:
    """The mail follows its page: while the page stays shadow, so does the draft with its link (C6 v2)."""
    if page_status is not None and page_status != "shadow":
        return admission
    return Admission(admission.mode, admission.stages, admission.dispatchable - {Effect.SCORECARD_MAIL_DRAFT})


def record(publication: Publication, store: ActionStore, admission: Admission, *, at: dt.datetime) -> dict[str, str]:
    """Record both rows; returns each effect with the status its key holds afterwards. Call it in one transaction."""
    (page_row, page_payload), (draft_row, draft_payload) = publication.rows
    page = outbox.record(store, page_row, page_payload, admission, at=at)
    draft = outbox.record(store, draft_row, draft_payload, mail_admission(page, admission), at=at)
    return {Effect.SCORECARD_PUBLISH.value: page, Effect.SCORECARD_MAIL_DRAFT.value: draft}


def promotable(status: str | None, effect: Effect, admission: Admission) -> bool:
    """Whether a row in this status would be intended now: recorded in shadow, and its effect admitted."""
    return status == "shadow" and admission.decide(effect)[0] == "intended"


def promote(store: ActionStore, key: ActionKey, admission: Admission, *, at: dt.datetime) -> str:
    """A shadow row offered to the outbox again with the row and the payload it was recorded with; the status it holds
    afterwards. A key without a row is the caller's error."""
    stored = store.get(key.key_hash())
    if stored is None:
        raise LookupError("no scorecard row under this key")
    return outbox.record(store, stored.row, stored.payload, admission, at=at)


def published(store: ActionStore, charter: Charter, week: str, audience: str, zone_name: str) -> Mapping[str, Any] | None:
    """The scorecard document recorded for a week and audience, or None when the week has none."""
    stored = store.get(publish_key(charter, week, audience, zone_name).key_hash())
    return None if stored is None else stored.payload["document"]
