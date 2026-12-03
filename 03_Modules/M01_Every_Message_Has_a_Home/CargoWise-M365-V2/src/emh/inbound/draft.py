"""IN7 draft proposals (Design 2A.11, Engineering Standard 4a): a draft a person sends, only after a strict link.

The proposal is built from the read model and fixed texts per language (EN, ES, FR), never from the inbound mail:
nothing a sender writes can reach a draft, so an instruction in a body, a signature or an attachment name has no
effect (R10, prompt injection). It carries its correlation token, the label of its `draft.create` action key, and
never a payment field: a deny-list checks the finished text. Creating the draft in Graph is an effect (C3).

Never a draft for: high risk, failed trust, no strict link, a class other than `status_inquiry`, a forward,
`Auto-Submitted` other than `no`, delivery and read reports, `Precedence: bulk`, `list` or `junk`, `List-*` headers.
On top: a rate limit per sender domain and day, and a global stop.
"""

import datetime as dt
import hashlib
import re
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from typing import Any

from emh.domain import keys
from emh.domain.enums import Effect, JobResolution, MessageClass, Trust
from emh.domain.keys import ActionKey
from emh.domain.model import WorkItem
from emh.inbound.mime import Parsed
from emh.inbound.proposals import shadow_row
from emh.inbound.settings import DraftSettings

PAYMENT_FIELDS = re.compile(
    r"\b(?:iban|swift|bic|aba|routing|sort code|account (?:no|number)|bank|banco|cuenta|clabe|compte|rib|banque)\b", re.I
)
TEXTS: Mapping[str, str] = {
    "en": "Hello,\n\nThank you for your message about job {job}. Latest milestone: {milestone} on {when}. ETA: {eta}.\n"
    "You can follow the shipment at {portal}.\n\nKind regards\n{team}",
    "es": "Hola:\n\nGracias por su mensaje sobre el embarque {job}. Último hito: {milestone}, el {when}. ETA: {eta}.\n"
    "Puede seguir el envío en {portal}.\n\nSaludos cordiales\n{team}",
    "fr": "Bonjour,\n\nMerci pour votre message concernant le dossier {job}. Dernière étape : {milestone}, le {when}. "
    "ETA : {eta}.\nVous pouvez suivre l'envoi sur {portal}.\n\nCordialement\n{team}",
}


@dataclass(frozen=True, slots=True)
class DraftProposal:
    language: str
    text: str
    token: str  # the correlation token: the action key's label, written in the creating call (C3)
    row: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Refusal:
    reason: str


def refusal(item: WorkItem, parsed: Parsed, *, forward: bool, settings: DraftSettings, party: bool = False) -> str | None:
    """Why no draft is proposed, or None. `party`: the sender is an organization of the job or a colleague; a status
    goes to nobody else (C6 v2, decision 237)."""
    h = parsed.headers
    if settings.global_stop:
        return "global_stop"
    if item.job_resolution is not JobResolution.RESOLVED or item.job is None:
        return "no_strict_link"
    if item.risk.high_risk:
        return "high_risk"
    if item.risk.trust is not Trust.PASSED:
        return "trust"
    if item.class_ is not MessageClass.STATUS_INQUIRY:
        return "not_a_status_inquiry"
    if not party:
        return "not_a_party"
    if forward:
        return "forward"
    automated = (
        h.get("auto-submitted", "no").strip().lower() != "no"
        or parsed.report_type is not None
        or h.get("precedence", "").strip().lower() in ("bulk", "list", "junk")
        or "list-id" in h
        or "list-unsubscribe" in h
    )
    return "automation" if automated else None


def status_text(language: str, *, job_number: str | None, job: Mapping[str, Any], portal: str, team: str) -> str:
    """The status reply of `status.v1` in its language: the proposal shows it, the draft writer writes it again from
    the same read model at the time of the call, since the store keeps no text (O18; C7)."""
    milestones = job.get("milestones") or []
    last = milestones[-1] if milestones else {"event": "booking_received", "at": "-"}
    return TEXTS.get(language, TEXTS["en"]).format(
        job=job_number,
        milestone=str(last["event"]).replace("_", " "),
        when=str(last["at"])[:10],
        eta=str(job.get("eta") or "-")[:10],
        portal=portal,
        team=team,
    )


def propose(
    item: WorkItem,
    parsed: Parsed,
    *,
    forward: bool,
    language: str,
    job: Mapping[str, Any],
    team: str,
    mailbox_code: str,
    settings: DraftSettings,
    sent_today: MutableMapping[tuple[str, dt.date], int],
    sender_domain: str,
    at: dt.datetime,
    rule_version: str,
    party: bool,
) -> DraftProposal | Refusal:
    why = refusal(item, parsed, forward=forward, settings=settings, party=party)
    if why is not None:
        return Refusal(why)
    day = (hashlib.sha256(sender_domain.lower().encode("utf-8")).hexdigest(), at.date())  # the store keeps no domain
    if sent_today.get(day, 0) >= settings.per_sender_per_day:
        return Refusal("rate_limited")
    text = status_text(language, job_number=item.job, job=job, portal=settings.portal_hint_url, team=team)
    if PAYMENT_FIELDS.search(text):
        return Refusal("payment_field")
    business_id = keys.draft_id(item.workitem_id, 1)
    token = ActionKey(Effect.DRAFT_CREATE, business_id, mailbox_code, "none").label()
    row = shadow_row(
        Effect.DRAFT_CREATE, business_id, mailbox_code, rule_id="draft-status-inquiry", rule_version=rule_version, at=at
    )
    sent_today[day] = sent_today.get(day, 0) + 1
    return DraftProposal(language, text, token, row)
