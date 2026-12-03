"""IN8 filing proposals (Design 2A.12): the record at the job and the folder in the default inbox, as outbox rows.

- **The record:** a message about a job is proposed to the job in eDocs as one record, whatever the number of its
  deliveries; its key is the job and the hash of the message's identity, and its payload lists every delivery
  (EM03 F01). Each attachment the matrix files is its own record, keyed by its SHA-256, so a renamed copy is the
  same record and a second job is its own (F03). The rows stay `shadow` until ENT2 allows eDocs writes; the outbox
  sees to that. A record whose hash the job already holds is not proposed again; its receipt is journaled.
- **Supplier invoices** go to the AP register, never to eDocs, and AP approves every one; an amendment keeps the
  original (F04).
- **The folder:** each copy in a template mailbox moves to the folder its template routes the class to, in `limited`
  L3 only (the outbox admits it). A second copy in the same mailbox goes to the review folder (Engineering Standard
  1.10). The move payload says where the copy was seen; the adapter moves only from there and reads first, so a
  person who filed it already is not overruled (Design 2A.12).
- **Not filed by a rule:** spam and phishing, until a person with that right clears the verdict (EM16 G-F50); anything
  in review or with high risk, until a person decides (F05); an outgoing message before the evidence of its send (F06);
  an expired quote in review (G-F49). An archived copy is never moved; its verified locator is journaled, and the
  archive stays the source (F09).

Keys: one `folder.move` per filing decision and mailbox (`workitem:…|filing:N`). A duplicate copy's move is its own
decision and takes the next number, so `Plan.next_filing` is the number the work item's next decision must use;
`record` refuses a move whose key holds another move, instead of dropping it (EM16 G-F59).
"""

import datetime as dt
import hashlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from emh.domain.enums import Effect, MessageClass, QuoteStage, RefKind, ReviewReason
from emh.domain.errors import DomainError
from emh.domain.keys import edocs_attach_id, folder_move_id
from emh.domain.model import WorkItem
from emh.effects import outbox
from emh.effects.outbox import Admission
from emh.filing import routing
from emh.filing.matrix import EDOCS_TYPES, DataType, FilingMatrix
from emh.filing.review_folder import FailOpen, ReviewDecision, candidates, held, review_folder
from emh.inbound.proposals import shadow_row
from emh.ports.docs import EdocsReader
from emh.ports.journal import EntryKind, FilingJournal, JournalEntry
from emh.ports.store import ActionStore

INBOX = "inbox"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class Copy:
    """One delivery as capture saw it. The work item keeps only the hash of the immutable ID; a move needs the ID."""

    mailbox_code: str
    immutable_id: str
    folder: str = INBOX  # the inbox, or the key label of the folder it is in
    archived: bool = False  # in the in-place archive, which Graph cannot read (F1; EM03 F09)


@dataclass(frozen=True, slots=True)
class Document:
    document_type: str | None
    sha256: str


@dataclass(frozen=True, slots=True)
class Proposal:
    row: dict[str, Any]  # an action.v1 row in shadow; the outbox admits it
    payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Kept:
    mailbox_code: str
    reason: str  # security_verdict, review, outgoing, archived, no_template, duplicate, already_there, unrouted, …


@dataclass(frozen=True, slots=True)
class Plan:
    workitem_id: str
    filing: int
    next_filing: int
    data_type: DataType | None
    records: tuple[Proposal, ...] = ()
    moves: tuple[Proposal, ...] = ()
    kept: tuple[Kept, ...] = ()
    candidates: tuple[str, ...] = ()
    approvals: tuple[str, ...] = ()
    journal: tuple[JournalEntry, ...] = ()
    reason: str | None = None  # why nothing is filed: security_verdict, review, not_sent, person_decides


@dataclass(frozen=True, slots=True)
class Desk:
    """A template mailbox: its template.v1 and the desk's clients, who have client folders (W21)."""

    template: Mapping[str, Any]
    clients: frozenset[str]


@dataclass(frozen=True, slots=True)
class Context:
    matrix: FilingMatrix
    desks: Mapping[str, Desk]  # template mailboxes by business code; other mailboxes get no moves
    customers: Mapping[str, str]  # job number to its customer's organization code, from the read model
    edocs_target: str  # the CargoWise instance of the branch, the target of `edocs.attach`
    edocs_write: bool = False  # ENT2
    edocs: EdocsReader | None = None  # what a job already holds
    rule_version: str = "filing@1"

    @classmethod
    def build(
        cls,
        matrix: FilingMatrix,
        desks: Mapping[str, Desk],
        readmodel: Mapping[str, Any],
        *,
        edocs_target: str,
        edocs_write: bool = False,
        edocs: EdocsReader | None = None,
        rule_version: str = "filing@1",
    ) -> "Context":
        customers = {str(j["job_number"]): str(j["customer_org_code"]) for j in readmodel["jobs"] if j.get("customer_org_code")}
        return cls(matrix, desks, customers, edocs_target, edocs_write, edocs, rule_version)


@dataclass(slots=True)
class _Build:
    item: WorkItem
    ctx: Context
    at: dt.datetime
    filing: int
    records: list[Proposal] = field(default_factory=list)
    moves: list[Proposal] = field(default_factory=list)
    kept: list[Kept] = field(default_factory=list)
    journal: list[JournalEntry] = field(default_factory=list)
    used: int = 0  # the highest filing number a move used

    def entry(self, kind: EntryKind, code: str, **fields: Any) -> None:
        self.journal.append(JournalEntry(kind, code, self.at, workitem_id=self.item.workitem_id, **fields))

    def keep(self, copy: Copy, reason: str, *, data_type: DataType | None) -> None:
        self.kept.append(Kept(copy.mailbox_code, reason))
        self.entry(EntryKind.KEPT, reason, mailbox_code=copy.mailbox_code, data_type=data_type and data_type.value)

    def row(self, effect: Effect, business_id: str, target: str) -> dict[str, Any]:
        return shadow_row(effect, business_id, target, rule_id="filing", rule_version=self.ctx.rule_version, at=self.at)


def _order(item: WorkItem, copies: Sequence[Copy]) -> list[tuple[Copy, int]]:
    """Each copy with its place among the deliveries of its mailbox (0 for the first); a foreign copy is refused."""
    places: dict[str, tuple[str, int]] = {}
    seen: dict[str, int] = {}
    for d in item.deliveries:
        places[d.immutable_id_hash] = (d.mailbox_code, seen.get(d.mailbox_code, 0))
        seen[d.mailbox_code] = seen.get(d.mailbox_code, 0) + 1
    out: list[tuple[Copy, int]] = []
    for c in copies:
        found = places.get(_sha(c.immutable_id))
        if found is None or found[0] != c.mailbox_code:
            raise DomainError("filing.copy", "a copy that is not a delivery of this work item")
        out.append((c, found[1]))
    return sorted(out, key=lambda pair: (pair[0].mailbox_code, pair[1]))


def _client(jobs: Sequence[str], desk: Desk, ctx: Context, decision: ReviewDecision | None) -> str | None:
    if decision is not None and decision.client is not None:
        chosen: set[str | None] = {decision.client}
    else:
        chosen = {ctx.customers.get(j) for j in jobs}
    client = chosen.pop() if len(chosen) == 1 else None
    return client if client in desk.clients else None


def _records(b: _Build, jobs: Sequence[str], documents: Sequence[Document], data_type: DataType | None, outgoing: bool) -> None:
    item, ctx = b.item, b.ctx
    if data_type is DataType.SUPPLIER_INVOICES:
        for ref in item.references or []:
            if ref.kind is RefKind.INVOICE:
                for job in jobs or (None,):
                    b.entry(
                        EntryKind.APPROVAL, "ap_invoice_key", job=job, data_type=data_type.value, ref_hash=_sha(ref.value_norm)
                    )
        for d in documents:
            for job in jobs or (None,):
                b.entry(EntryKind.APPROVAL, "ap_register", job=job, data_type=data_type.value, ref_hash=d.sha256)
        return
    if data_type not in EDOCS_TYPES:
        return
    deliveries = sorted(d.immutable_id_hash for d in item.deliveries)
    for job in jobs:
        held_here = {f.sha256 for f in ctx.edocs.documents(job)} if ctx.edocs is not None else set()
        message = {
            "hash": item.identity.value_hash,
            "record_type": "sent_correspondence" if outgoing else "correspondence",
            "deliveries": deliveries,
        }
        wanted: list[tuple[str, dict[str, Any], DataType]] = [(item.identity.value_hash, message, data_type)]
        for d in documents:
            kind = ctx.matrix.document_type(d.document_type)
            if kind in EDOCS_TYPES and d.document_type is not None:
                wanted.append((d.sha256, {"hash": d.sha256, "record_type": d.document_type}, kind))
        for digest, payload, kind in wanted:
            if digest in held_here:
                b.entry(EntryKind.RECEIPT, "already_filed", job=job, data_type=kind.value, ref_hash=digest)
                continue
            row = b.row(Effect.EDOCS_ATTACH, edocs_attach_id(job, digest), ctx.edocs_target)
            b.records.append(Proposal(row, payload))
            b.entry(
                EntryKind.PROPOSAL, "edocs_attach", job=job, data_type=kind.value, key_label=row["key_label"], ref_hash=digest
            )


def _move(b: _Build, copy: Copy, dest: routing.Destination, filing: int, data_type: DataType | None) -> None:
    label = dest.label(copy.mailbox_code)
    if copy.folder == label:
        b.keep(copy, "already_there", data_type=data_type)
        return
    row = b.row(Effect.FOLDER_MOVE, folder_move_id(b.item.workitem_id, filing), copy.mailbox_code)
    b.moves.append(Proposal(row, {"message": copy.immutable_id, "source": copy.folder, "folder_label": label}))
    b.used = max(b.used, filing)
    b.entry(
        EntryKind.PROPOSAL,
        "folder_move",
        mailbox_code=copy.mailbox_code,
        data_type=data_type and data_type.value,
        key_label=row["key_label"],
    )


def _moves(
    b: _Build,
    copies: Sequence[tuple[Copy, int]],
    *,
    message_class: MessageClass,
    jobs: Sequence[str],
    documents: Sequence[Document],
    data_type: DataType | None,
    decision: ReviewDecision | None,
) -> None:
    kinds = {d.document_type for d in documents if d.document_type}
    for copy, place in copies:
        desk = b.ctx.desks.get(copy.mailbox_code)
        if copy.archived:
            b.kept.append(Kept(copy.mailbox_code, "archived"))
            for job in jobs or (None,):
                b.entry(
                    EntryKind.LOCATOR,
                    "archive_locator",
                    job=job,
                    mailbox_code=copy.mailbox_code,
                    ref_hash=_sha(copy.immutable_id),
                )
            continue
        if desk is None:
            b.keep(copy, "no_template", data_type=data_type)
            continue
        if place > 0:
            target: routing.Destination | str = review_folder(desk.template) or "duplicate"
        else:
            client = _client(jobs, desk, b.ctx, decision)
            target = routing.destination(desk.template, message_class, client=client, has_job=bool(jobs), documents=kinds)
        if isinstance(target, str):
            b.keep(copy, target, data_type=data_type)
        else:
            _move(b, copy, target, b.filing + place, data_type)


def _early(item: WorkItem, decision: ReviewDecision | None) -> str | None:
    """Why no rule files this item: the security verdict, unless a person cleared it, or a person must decide."""
    security = item.class_ is MessageClass.NOISE_SPAM_PHISH or (
        item.review is not None and item.review.reason is ReviewReason.SECURITY_VERDICT
    )
    if security and not (decision is not None and decision.security_cleared):
        return "security_verdict"
    return "review" if held(item) and decision is None else None


def propose(
    item: WorkItem,
    copies: Sequence[Copy],
    documents: Sequence[Document],
    ctx: Context,
    *,
    at: dt.datetime,
    filing: int = 1,
    decision: ReviewDecision | None = None,
    internal: bool = False,
    outgoing: bool = False,
    sent: bool = False,
) -> Plan:
    """The filing plan of one work item for its filing decision number `filing`."""
    ordered = _order(item, copies)
    b = _Build(item, ctx, at, filing)
    early = _early(item, decision)
    if early is None and outgoing and not sent:
        early = "not_sent"  # EM03 F06: a sent message is filed after the evidence of its send
    if early is not None:
        for c, _ in ordered:
            b.keep(c, early, data_type=None)
        found = candidates(item) if early == "review" else ()
        if early == "review":  # EM03 F05: the candidates, the message hash and the reason, for the person
            code = item.review.reason.value if item.review is not None else "high_risk"
            for job in found or (None,):
                b.entry(EntryKind.REVIEW, code, job=job, ref_hash=item.identity.value_hash)
        return Plan(
            item.workitem_id, filing, filing, None, kept=tuple(b.kept), candidates=found, journal=tuple(b.journal), reason=early
        )
    if decision is not None:
        unknown = [j for j in decision.jobs if j not in ctx.customers]
        if unknown:
            raise DomainError("filing.job", f"jobs not in the read model: {unknown}")
        for job in decision.jobs or (None,):
            b.entry(EntryKind.DECISION, "person", job=job, ref_hash=item.identity.value_hash)
    message_class = decision.message_class if decision is not None else item.class_
    jobs: tuple[str, ...] = decision.jobs if decision is not None else ((item.job,) if item.job else ())
    data_type = ctx.matrix.data_type(message_class, has_job=bool(jobs), internal=internal)
    _records(b, jobs, documents, data_type, outgoing)
    if outgoing:
        for c, _ in ordered:
            b.keep(c, "outgoing", data_type=data_type)  # a sent copy stays in Sent Items
    else:
        _moves(
            b,
            ordered,
            message_class=message_class,
            jobs=jobs,
            documents=documents,
            data_type=data_type,
            decision=decision,
        )
    approvals = ("ap",) if data_type is DataType.SUPPLIER_INVOICES else ()
    return Plan(
        item.workitem_id,
        filing,
        max(b.used, filing) + 1 if b.moves else filing,
        data_type,
        records=tuple(b.records),
        moves=tuple(b.moves),
        kept=tuple(b.kept),
        approvals=approvals,
        journal=tuple(b.journal),
        reason="person_decides" if data_type is None else None,
    )


def expire(item: WorkItem, copies: Sequence[Copy], ctx: Context, *, at: dt.datetime, filing: int) -> Plan:
    """The move of an expired quote to its template's expiry folder (Design 2B.5); reversible like every move."""
    if item.quote is None or item.quote.stage is not QuoteStage.EXPIRED:
        raise DomainError("filing.expiry", "only an expired quote moves to the expiry folder")
    b = _Build(item, ctx, at, filing)
    early = _early(item, None)  # a quote in review or with high risk waits for a person, expired or not (EM16 G-F49)
    if early is not None:
        for copy, _ in _order(item, copies):
            b.keep(copy, early, data_type=DataType.QUOTES)
        return Plan(item.workitem_id, filing, filing, DataType.QUOTES, kept=tuple(b.kept), journal=tuple(b.journal), reason=early)
    for copy, place in _order(item, copies):
        desk = ctx.desks.get(copy.mailbox_code)
        if copy.archived or desk is None or place > 0:
            reason = "archived" if copy.archived else ("no_template" if desk is None else "duplicate")
            b.keep(copy, reason, data_type=DataType.QUOTES)
            continue
        target = routing.expiry(desk.template)
        if isinstance(target, str):
            b.keep(copy, target, data_type=DataType.QUOTES)
        else:
            _move(b, copy, target, filing, DataType.QUOTES)
    return Plan(
        item.workitem_id,
        filing,
        filing + 1 if b.moves else filing,
        DataType.QUOTES,
        moves=tuple(b.moves),
        kept=tuple(b.kept),
        journal=tuple(b.journal),
    )


def reverse(move: Proposal, *, at: dt.datetime, rule_version: str = "filing@1") -> Proposal:
    """The reversal of a move: its own key; it moves the copy back only from where the move put it (EM07 G-M07)."""
    if move.row["key"]["effect"] != Effect.FOLDER_MOVE.value:
        raise DomainError("filing.reverse", "only a move has a reversal")
    p = move.payload
    row = shadow_row(
        Effect.FOLDER_MOVE_REVERSE,
        f"{move.row['key']['business_id']}|reverse",
        move.row["key"]["target_instance"],
        rule_id="filing-reverse",
        rule_version=rule_version,
        at=at,
    )
    return Proposal(row, {"message": p["message"], "folder_label": p["folder_label"], "back_to": p["source"]})


def record(
    plan: Plan,
    store: ActionStore,
    admission: Admission,
    *,
    at: dt.datetime,
    journal: FilingJournal | None = None,
    gate: FailOpen | None = None,
    items: Iterable[WorkItem] = (),
) -> dict[str, str]:
    """Record the plan's rows and journal lines; returns each row's key label with the status it holds afterwards.

    Call it inside the decision's transaction. A move of new mail is admitted through the fail-open gate of its
    mailbox, which `items`, the open work items, decide.
    """
    out: dict[str, str] = {}
    for p in plan.moves:  # a filing number already taken by another move of the item is refused, never dropped (EM16 G-F59)
        stored = store.get(p.row["key_hash"])
        if stored is not None and dict(stored.payload) != p.payload:
            raise DomainError("filing.number", f"filing {p.row['key']['business_id']} holds another move; use Plan.next_filing")
    for p in plan.records:
        out[p.row["key_label"]] = outbox.record(store, p.row, p.payload, admission, at=at)
    for p in plan.moves:
        mailbox = p.row["key"]["target_instance"]
        allowed = admission if gate is None else gate.admission(admission, mailbox, items, at)
        out[p.row["key_label"]] = outbox.record(store, p.row, p.payload, allowed, at=at)
    if journal is not None:
        for e in plan.journal:
            journal.append(e)
    return out
