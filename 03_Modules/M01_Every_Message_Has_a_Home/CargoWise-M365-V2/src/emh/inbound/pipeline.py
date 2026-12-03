"""The receiving pipeline, IN1 to IN7 (Design 2A.2), for one delivered message.

IN1 security verdict · IN3 identity and forwards · parsing and separation · IN4 references · the high-risk scan, first
and always · trust · the link rule · IN5 intent · IN6 owner, state and deadline, follow-up of the wait it answers ·
IN7 a draft proposal. IN2 (capture) calls `receive` for each new item. IN8 filing (C4, `emh.filing`) takes the
outcome: the work item and the type and SHA-256 of each attachment, never its bytes or its name.

A plain body and its HTML alternative must name the same references and the same intent, or the message goes to a
person (EM12 G-F02). The high-risk scan reads everything the sender wrote: the new part, the signature, the disclaimer,
the HTML alternative and hidden HTML, never the quoted history (EM12 G-F04, G-F05).

What is not unambiguous goes to the review list with a reason, an owner and a deadline. The work item keeps one
reason (the contract's `review.reason`), chosen by priority: high risk, then the security verdict (O10), then the
message itself, then the references; `Outcome.review_reasons` lists every reason found, for the review list.
Spam and phishing never link, never draft, never reach `noise`, and stay in the inbox (no filing proposal).
The state between messages (identities, known deliveries, the thread memory, work items, draft counts, open requests)
lives in mappings: dictionaries in memory, or the tables of the SQL store, which hold no content (C5 v3, O28). No file
is written and nothing is sent.
"""

import dataclasses
import datetime as dt
from collections import Counter
from collections.abc import Callable, Mapping, MutableMapping
from dataclasses import dataclass, field
from typing import Any

from emh.domain import facts, linking, timestamps, window
from emh.domain.branch_calendar import BranchCalendar
from emh.domain.client_tier import assign_tiers
from emh.domain.enums import (
    NOISE_CLASSES,
    ClientTier,
    HighRiskReason,
    JobResolution,
    Location,
    MessageClass,
    ReviewReason,
    State,
    Tier,
    Trust,
)
from emh.domain.facts import Fact, FactKind
from emh.domain.facts import Outcome as FactOutcome
from emh.domain.linking import LinkDecision, Reference
from emh.domain.model import WorkItem
from emh.domain.normalize import ConfusableTable
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs.recognize import Recognizer
from emh.domain.rules import RuleSet
from emh.inbound import deadlines, edge, followup, intent, mime, references, risk, separate, trust
from emh.inbound import draft as drafts
from emh.inbound.edge import EdgeVerdict
from emh.inbound.identity import IdentityRegistry, KnownDeliveries, fingerprint, sha256
from emh.inbound.mime import Caps, Parsed
from emh.inbound.separate import MarkerSet, Parts
from emh.inbound.settings import ReceivingSettings
from emh.inbound.threads import ThreadEntry, ThreadMemory

RISK_REVIEW: Mapping[HighRiskReason, ReviewReason] = {
    HighRiskReason.BANK_CHANGE: ReviewReason.HIGH_RISK_BANK_CHANGE,
    HighRiskReason.PAYMENT_ROUTE_CHANGE: ReviewReason.HIGH_RISK_PAYMENT_ROUTE,
    HighRiskReason.URGENT_RELEASE: ReviewReason.HIGH_RISK_URGENT_RELEASE,
    HighRiskReason.LOOKALIKE_DOMAIN: ReviewReason.LOOKALIKE_DOMAIN,
    HighRiskReason.DELIVERY_ADDRESS_CHANGE: ReviewReason.HIGH_RISK_ADDRESS_CHANGE,
    HighRiskReason.CONSIGNEE_CHANGE: ReviewReason.HIGH_RISK_CONSIGNEE_CHANGE,
    HighRiskReason.REPLY_TO_MISMATCH: ReviewReason.REPLY_TO_MISMATCH,
    HighRiskReason.SENDER_DOMAIN_MISMATCH: ReviewReason.SENDER_DOMAIN_MISMATCH,
}
WAITING = (State.WAITING_ON_THEM, State.ESCALATED, State.ANSWER_TO_REVIEW)


@dataclass(frozen=True, slots=True)
class Outcome:
    workitem: WorkItem
    new_item: bool
    verdict: EdgeVerdict
    review_reasons: tuple[ReviewReason, ...] = ()
    risk_reasons: tuple[HighRiskReason, ...] = ()
    link: LinkDecision | None = None
    draft: drafts.DraftProposal | None = None
    draft_refusal: str | None = None
    followed_up: tuple[str, tuple[FactOutcome, ...]] | None = None  # the wait this message answered
    proposals: tuple[dict[str, Any], ...] = ()
    forward_of: str | None = None  # the work item a forward was linked to by its quote (EM12 G-F06)
    documents: tuple[tuple[str | None, str], ...] = ()  # (document type, SHA-256) per hashed attachment, for IN8 (C4)
    internal: bool = False  # the sender is in one of Kinward Freight's own domains, for the filing matrix (C6 v1)
    delivered: bool = True  # this delivery is new to V2; a message seen again in the same mailbox is not filed again


@dataclass(slots=True)
class Receiver:
    settings: ReceivingSettings
    config: Mapping[str, Any]  # config.v1
    template: Mapping[str, Any]  # template.v1
    ruleset: RuleSet
    markers: MarkerSet
    readmodel: Mapping[str, Any]  # readmodel.v1, already validated
    confusables: ConfusableTable | None
    clock: Callable[[], dt.datetime]
    classifier: intent.Classifier = field(default_factory=intent.ClassifierNone)
    mail: Callable[[str, str], bytes | None] | None = None  # (mailbox code, immutable ID) -> MIME, None when gone (ADR-019)
    registry: IdentityRegistry = field(default_factory=IdentityRegistry)
    known: KnownDeliveries = field(default_factory=KnownDeliveries)
    threads: ThreadMemory = field(default_factory=ThreadMemory)
    items: MutableMapping[str, WorkItem] = field(default_factory=dict)
    draft_counts: MutableMapping[tuple[str, dt.date], int] = field(default_factory=dict)
    requests: MutableMapping[str, str] = field(default_factory=dict)  # work item of our request -> requested document type
    index: ReadModelIndex = field(init=False)
    recognizer: Recognizer = field(init=False)
    calendar: BranchCalendar = field(init=False)
    tiers: dict[str, ClientTier] = field(init=False)
    domains: dict[str, str] = field(init=False)  # registrable domain -> organization code
    own_domains: frozenset[str] = field(init=False)  # Kinward Freight's own registrable domains

    def __post_init__(self) -> None:
        if self.mail is not None and self.threads.texts is None:
            self.threads.texts = self._reread
        self.index = ReadModelIndex.build(self.readmodel)
        self.recognizer = Recognizer(confusables=self.confusables, index=self.index)
        self.calendar = BranchCalendar.from_contract(self.config["calendar"])
        volumes = Counter(str(j["customer_org_code"]) for j in self.readmodel.get("jobs") or [] if j.get("customer_org_code"))
        customers = {c for c, o in (self.readmodel.get("organizations") or {}).items() if o.get("role") == "customer"}
        self.tiers = assign_tiers({c: volumes.get(c, 0) for c in customers}, self.template["client_tier"]["thresholds"])
        orgs = self.readmodel.get("organizations") or {}
        self.domains = {risk.registrable(o["domain"], self.settings.public_suffixes).domain: code for code, o in orgs.items()}
        internal = {
            risk.registrable(o["domain"], self.settings.public_suffixes).domain
            for o in orgs.values()
            if o.get("role") == "internal"
        }
        self.own_domains = frozenset({*self.settings.internal_domains, *internal})

    # ------------------------------------------------------------------ helpers
    def _reread(self, entry: ThreadEntry) -> str | None:
        """An earlier message's text, read again from its mailbox (ADR-019): None when the message is gone or past the
        cap, when its lines no longer fit, or when the text is not the one V2 counted then (its SHA-256 differs). A
        message past the cap was never read, so it has no text to compare with (EM19 G-F71)."""
        if self.mail is None or entry.mailbox is None or entry.immutable_id is None or entry.text_sha256 is None:
            return None
        raw = self.mail(entry.mailbox, entry.immutable_id)
        if raw is None or len(raw) > self.caps.mime_bytes:
            return None
        parsed = mime.parse(raw, self.caps)
        if parsed.cap_exceeded:
            return None
        text = parsed.text if entry.lines is None else separate.select(parsed.text, entry.lines)
        return text if text is not None and sha256(text) == entry.text_sha256 else None

    def prefetch(self, raw: bytes) -> None:
        """Before the item's transaction opens (EM19 G-F73): the thread view the message will ask for, so the receiver's
        mail source reads the earlier texts now and the transaction holds no lock while Graph answers. The view is
        dropped; `receive` asks again inside the transaction and gets the texts read here (`emh.app.worker`)."""
        parsed = mime.parse(raw, self.caps)
        self.threads.view(parsed.in_reply_to, parsed.references)

    @property
    def caps(self) -> Caps:
        return Caps(int(self.config["caps"]["mime_bytes"]), int(self.config["caps"]["parts"]))

    @property
    def rule_version(self) -> str:
        return f"{self.template['template']}@{self.template['version']}"

    def _org_of(self, address: str) -> str | None:
        domain = risk.domain_of(address)
        return None if domain is None else self.domains.get(risk.registrable(domain, self.settings.public_suffixes).domain)

    def _internal(self, address: str) -> bool:
        """Whether the sender writes from one of Kinward Freight's own domains, by its registrable domain: the receiving
        configuration's, and those of the read model's organizations with the role `internal` (C6 v2, decision 239)."""
        domain = risk.domain_of(address)
        return domain is not None and risk.registrable(domain, self.settings.public_suffixes).domain in self.own_domains

    def _job(self, number: str | None) -> Mapping[str, Any] | None:
        if number is None:
            return None
        return next((j for j in self.readmodel.get("jobs") or [] if j["job_number"] == number), None)

    def _job_domains(self, number: str | None) -> frozenset[str] | None:
        facts_ = self.index.jobs.get(number) if number else None
        if facts_ is None:
            return None
        orgs = self.readmodel.get("organizations") or {}
        return frozenset(orgs[c]["domain"] for c in facts_.parties if c in orgs)

    def _known_domains(self) -> frozenset[str]:
        orgs = self.readmodel.get("organizations") or {}
        return frozenset([*(o["domain"] for o in orgs.values()), *self.settings.internal_domains])

    def _verified_phone(self, number: str | None) -> bool:
        job = self.index.jobs.get(number) if number else None
        orgs = self.readmodel.get("organizations") or {}
        return job is not None and any((orgs.get(c) or {}).get("verified_phone_ref") for c in job.parties)

    def _intent(self, parsed: Parsed, text: str, language: str, verdict: EdgeVerdict) -> MessageClass:
        return intent.decide(intent.features(parsed, text, language), self.ruleset, verdict, self.classifier).message_class

    def _new_refs(self, parts: Parts, subject: str) -> frozenset[tuple[str, str]]:
        """The references of a new part, for comparing a plain body with its HTML alternative (EM12 G-F02)."""
        found = references.extract(parts, subject, attachments=(), recognizer=self.recognizer, index=self.index, thread_texts=())
        return frozenset((r.kind.value, r.value_norm) for r in found if r.location is Location.NEW)

    @staticmethod
    def _compared(alternative: Parts | None) -> Parts | None:
        """The HTML alternative as compared with the plain body: an alternative that only a mid-line marker made
        unsplittable is compared up to that marker, so a clean plain reply still links (EM13 G-F08); any other
        unsplittable alternative is a mismatch (None)."""
        if alternative is None or not alternative.unsplittable:
            return alternative
        if alternative.inline_head is None:
            return None
        return dataclasses.replace(alternative, new=alternative.inline_head, unsplittable=False)

    def _stale(self, now: dt.datetime) -> bool:
        exported = timestamps.parse_date_time(  # the export comes from the branch: `-00:00` is branch time (U16)
            str(self.readmodel["snapshot"]["exported_at"]), local_zone=window.zone(self.calendar.zone_name)
        )
        return now - exported > dt.timedelta(minutes=int(self.config["readmodel"]["max_age_minutes"]))

    def _owner(self, workitem_id: str, thread_owner: str | None, org: str | None) -> str:
        o = self.settings.owner
        if thread_owner is not None:
            return thread_owner  # replies in the same thread go to the same owner
        if org is not None and org in o.client_assignment:
            return o.client_assignment[org]
        return o.rotation[int(workitem_id.replace("-", ""), 16) % len(o.rotation)]

    # ------------------------------------------------------------------ the pipeline
    def receive(self, raw: bytes, mailbox_code: str, immutable_id: str, received_at: dt.datetime) -> Outcome:
        now = self.clock()
        parsed = mime.parse(raw, self.caps, hash_attachments=True)  # in memory, within the cap (ADR-014)
        verdict = edge.verdict(parsed.antispam)  # IN1
        mailbox = next(m for m in self.config["mailboxes"] if m["code"] == mailbox_code)
        reg = self.registry.register(  # IN3
            parsed.message_id, fingerprint(parsed), mailbox_code, sha256(immutable_id), received_at.isoformat()
        )
        documents = tuple((followup.document_type_of(a.name), a.sha256) for a in parsed.attachments if a.sha256)
        if not reg.new_item:
            return self._another_delivery(
                reg.entry.workitem_id,
                new_delivery=reg.new_delivery,
                mailbox_code=mailbox_code,
                immutable_id=immutable_id,
                received_at=received_at,
                verdict=verdict,
                filing=(documents, self._internal(parsed.sender)),
            )
        view = self.threads.view(parsed.in_reply_to, parsed.references)
        parts = separate.split(
            parsed.text, self.markers, thread_texts=view.texts, provenance_min_chars=self.settings.provenance_min_chars
        )
        subject, forward_subject = separate.clean_subject(parsed.subject, self.markers)
        language = parts.marker_language or separate.detect_language(parts.new or parsed.text, self.markers)
        forward = parts.kind == "forward" or forward_subject
        fresh = (  # a thread's first message: a plain body, no threading header, no prefix (EM23 G-F93, G-F103)
            parts.kind == "plain"
            and not (forward or parsed.in_reply_to or parsed.references or parsed.headers.get("references", "").strip())
            and subject == parsed.subject.strip()
        )
        refs = references.extract(  # IN4
            parts,
            subject,
            attachments=parsed.attachments,
            recognizer=self.recognizer,
            index=self.index,
            thread_texts=view.texts,
            fresh_subject=fresh,
        )
        sender_org = self._org_of(parsed.sender)
        probe = linking.decide(
            refs, thread_parent_job=view.parent_job, trust=Trust.PASSED, high_risk=False, sender_org=sender_org, index=self.index
        )
        named_job = probe.job or probe.job_suggested
        alternative = (
            None
            if parsed.alternative_text is None
            else separate.split(
                parsed.alternative_text,
                self.markers,
                thread_texts=view.texts,
                provenance_min_chars=self.settings.provenance_min_chars,
            )
        )
        own_text = [parts.new, parts.signature, parts.disclaimer, parsed.hidden_text, separate.unseen(parts.quoted, view.texts)]
        if alternative is not None:
            own_text += [
                alternative.new,
                alternative.signature,
                alternative.disclaimer,
                separate.unseen(alternative.quoted, view.texts),
            ]
        risk_reasons = risk.scan(  # first and always, before intent and drafts; never what the thread already holds (EM13 G-F11)
            risk.RiskInput(
                "\n".join(x for x in own_text if x),
                subject,
                parsed.sender,
                parsed.reply_to,
                self._job_domains(named_job),
                self._known_domains(),
            ),
            self.settings.public_suffixes,
            self.confusables,
        )
        trust_result = trust.evaluate(parsed.auth_results, self.settings.own_authserv_id, verdict)
        decision = linking.decide(
            refs,
            thread_parent_job=view.parent_job,
            trust=trust_result,
            high_risk=bool(risk_reasons),
            sender_org=sender_org,
            index=self.index,
        )
        found = intent.decide(intent.features(parsed, parts.new, language), self.ruleset, verdict, self.classifier)  # IN5
        compared = self._compared(alternative)
        mismatch = alternative is not None and (
            compared is None
            or self._new_refs(compared, subject) != self._new_refs(parts, subject)
            or self._intent(parsed, compared.new, language, verdict) is not found.message_class
        )
        security = edge.is_spam_or_phish(verdict)
        if security and decision.job_resolution is JobResolution.RESOLVED:
            decision = LinkDecision(JobResolution.NONE, None, None, None, None)  # spam and phishing never link
        forward_link = None
        if forward:
            hashes = [a.sha256 for a in parsed.attachments if a.sha256]
            forward_link = self.known.link(parts.forwarded or parts.quoted, hashes, self.settings.forward_min_quote_chars)
        reasons = self._reasons(
            parsed=parsed,
            parts=parts,
            unclear_html=mismatch or (parsed.style_hiding and decision.job_resolution is JobResolution.RESOLVED),
            unknown_ids=view.unknown_ids,
            collision_with=reg.collision_with,
            forward_link=forward_link,
            decision=decision,
            now=now,
            security=security,
        )
        if reasons and decision.job_resolution is JobResolution.RESOLVED:
            # Whatever goes to a person is not linked automatically; the clean job is shown as a suggestion.
            decision = LinkDecision(JobResolution.NONE, None, decision.job, None, None)
        item = self._new_item(
            reg.entry,
            refs=refs,
            decision=decision,
            message_class=found.message_class,
            trust_result=trust_result,
            view=view,
            sender_org=sender_org,
            now=now,
        )
        review_reason: ReviewReason | None = None
        if risk_reasons:
            first = RISK_REVIEW[risk_reasons[0]]
            review_reason = first if self._verified_phone(named_job) else ReviewReason.NO_VERIFIED_PHONE
        elif reasons:
            review_reason = reasons[0]
        item = self._route(
            item,
            review_reason=review_reason,
            risk_reasons=risk_reasons,
            message_class=found.message_class,
            parsed=parsed,
            verdict=verdict,
            sender_org=sender_org,
            now=now,
        )
        self._mark_collisions(reg.collision_with, reg.entry.collision_id, now)
        followed = self._follow_up(view.parent_workitem_id, parsed=parsed, parts=parts, verdict=verdict, refs=refs, now=now)
        proposal: drafts.DraftProposal | None = None
        refusal: str | None = None
        if review_reason is None:
            result = drafts.propose(
                item,
                parsed,
                forward=forward,
                language=language,
                job=self._job(item.job) or {},
                team=str(mailbox["team_code"]),
                mailbox_code=mailbox_code,
                settings=self.settings.draft,
                sent_today=self.draft_counts,
                sender_domain=risk.domain_of(parsed.sender) or "-",
                at=now,
                rule_version=self.rule_version,
                party=self._internal(parsed.sender)
                or (sender_org is not None and item.job is not None and self.index.is_party(item.job, sender_org)),
            )
            proposal, refusal = (result, None) if isinstance(result, drafts.DraftProposal) else (None, result.reason)
        else:
            refusal = "review"
        self.items[item.workitem_id] = item
        if parsed.message_id and not parsed.cap_exceeded:  # a message past the cap has no text V2 read (G-F71)
            owner = item.owner.owner_ref if item.owner else None
            self.threads.add(
                parsed.message_id,
                ThreadEntry(parts.new, None, item.workitem_id, owner, False, mailbox_code, immutable_id, parts.new_lines),
            )
        self.known.add(item.workitem_id, parts.new, [a.sha256 for a in parsed.attachments if a.sha256])
        return Outcome(
            item,
            True,
            verdict,
            tuple(([review_reason] if review_reason and review_reason not in reasons else []) + reasons),
            tuple(risk_reasons),
            decision,
            proposal,
            refusal,
            followed,
            (proposal.row,) if proposal else (),
            forward_link.workitem_id if forward_link is not None else None,
            documents,
            self._internal(parsed.sender),
        )

    def _reasons(
        self,
        *,
        parsed: Parsed,
        parts: Parts,
        unclear_html: bool,
        unknown_ids: tuple[str, ...],
        collision_with: tuple[str, ...],
        forward_link: Any,
        decision: LinkDecision,
        now: dt.datetime,
        security: bool,
    ) -> list[ReviewReason]:
        found: list[ReviewReason] = []
        if security:
            found.append(ReviewReason.SECURITY_VERDICT)
        if collision_with:
            found.append(ReviewReason.IDENTITY_COLLISION)
        if parsed.cap_exceeded:
            found.append(ReviewReason.CAP_EXCEEDED)
        if parsed.hard_formats:
            found.append(ReviewReason.HARD_FORMAT)
        if parsed.parser_defect:
            found.append(ReviewReason.PARSER_DEFECT)
        if parts.unsplittable or unclear_html or (forward_link is not None and forward_link.workitem_id is None):
            # an unlinked forward (U11 in Logbuch v19); alternatives that disagree, or a stylesheet that can hide what
            # would link (EM12 G-F02, G-F05)
            found.append(ReviewReason.UNSPLITTABLE)
        if parsed.dsn_failed:
            found.append(ReviewReason.DELIVERY_FAILURE_REPORT)
        if unknown_ids and parts.quoted:
            found.append(ReviewReason.ARCHIVED_THREAD_REFERENCE)
        if self._stale(now):
            found.append(ReviewReason.STALE_READMODEL)
        if decision.review_reason is not None:
            found.append(decision.review_reason)
        return list(dict.fromkeys(found))

    def _new_item(
        self,
        entry: Any,
        *,
        refs: list[Reference],
        decision: LinkDecision,
        message_class: MessageClass,
        trust_result: Trust,
        view: Any,
        sender_org: str | None,
        now: dt.datetime,
    ) -> WorkItem:
        owner = self._owner(entry.workitem_id, view.owner_ref, sender_org)
        team = next(m["team_code"] for m in self.config["mailboxes"] if m["code"] == entry.deliveries[0][0])
        obj: dict[str, Any] = {
            "schema_version": "workitem.v1",
            "workitem_id": entry.workitem_id,
            "identity": {"kind": entry.kind.value, "value_hash": entry.value_hash, "collision_id": entry.collision_id},
            "deliveries": [
                {"mailbox_code": m, "immutable_id_hash": h, "received_at": r, "folder_code": None} for m, h, r in entry.deliveries
            ],
            "thread": {"parent_workitem_id": view.parent_workitem_id, "parent_job": view.parent_job},
            "references": [r.as_contract() for r in refs],
            "job": decision.job,
            "job_suggested": decision.job_suggested,
            "job_resolution": decision.job_resolution.value,
            "class": message_class.value,
            "risk": {"high_risk": False, "reasons": [], "trust": trust_result.value},
            "owner": {"team_code": team, "owner_ref": owner},
            "state": "new",
            "tier": None,
            "not_yet_resets": 0,
            "due_at": None,
            "review": None,
            "closure": None,
            "quote": None,
            "readmodel_snapshot": self.readmodel["snapshot"]["sha256"],
            "history": [],
            "created_at": now.isoformat(),
        }
        item = WorkItem.from_obj(obj)
        item, _ = facts.apply(item, Fact(FactKind.OWNER_ASSIGNED), now)
        return item

    def _route(
        self,
        item: WorkItem,
        *,
        review_reason: ReviewReason | None,
        risk_reasons: list[HighRiskReason],
        message_class: MessageClass,
        parsed: Parsed,
        verdict: EdgeVerdict,
        sender_org: str | None,
        now: dt.datetime,
    ) -> WorkItem:
        hours = self.settings.review_deadline_business_hours
        if review_reason is not None:
            due = deadlines.review_due(now, hours, self.calendar)
            fact = Fact(FactKind.SENT_TO_REVIEW, review_reason=review_reason, due_at=due, risk_reasons=tuple(risk_reasons))
            return facts.apply(item, fact, now)[0]
        if message_class in NOISE_CLASSES and intent.automation_signal(parsed, verdict):
            return facts.apply(item, Fact(FactKind.NOISE_SIGNAL), now)[0]
        if message_class in self.settings.they_wait_classes:
            tier = self.tiers.get(sender_org) if sender_org else None
            due = deadlines.they_wait_due(now, tier, self.template, self.calendar)
            return facts.apply(item, Fact(FactKind.INBOUND_REQUEST, due_at=due), now)[0]
        return item

    def _mark_collisions(self, others: tuple[str, ...], collision_id: str | None, now: dt.datetime) -> None:
        """The other rows of a collision go to the review list too, when they can. They share one collision ID: the
        registry gave it to every entry of the value."""
        for wid in others:
            other = self.items[wid]
            other = other.evolve({"identity": {**other.identity.to_obj(), "collision_id": collision_id}})
            self.items[wid] = other
            if other.state is State.ASSIGNED and not other.risk.high_risk:
                due = deadlines.review_due(now, self.settings.review_deadline_business_hours, self.calendar)
                fact = Fact(FactKind.SENT_TO_REVIEW, review_reason=ReviewReason.IDENTITY_COLLISION, due_at=due)
                self.items[wid] = facts.apply(other, fact, now)[0]

    def _follow_up(
        self,
        parent_id: str | None,
        *,
        parsed: Parsed,
        parts: Parts,
        verdict: EdgeVerdict,
        refs: list[Reference],
        now: dt.datetime,
    ) -> tuple[str, tuple[FactOutcome, ...]] | None:
        waiting = self.items.get(parent_id) if parent_id else None
        if waiting is None or waiting.state not in WAITING:
            return None
        requested = self._requested_type(waiting)
        named = {r.resolved_job for r in refs if r.kind.value == "cw_job" and r.evidence.value == "E2" and r.resolved_job}
        other_job = waiting.job is not None and bool(named - {waiting.job})  # a mail in the thread about another job
        batch = followup.message_facts(
            parsed, parts, requested_type=requested, other_job=other_job, automation=intent.automation_signal(parsed, verdict)
        )
        if not batch:
            return waiting.workitem_id, ()
        if (
            any(f.kind is FactKind.NOT_YET for f in batch)
            and waiting.tier is not None
            and waiting.tier.value in ("W1", "W2", "W4")
        ):
            due = deadlines.we_wait_due(now, waiting.tier, self.template, self.calendar)
            batch = [Fact(FactKind.NOT_YET, due_at=due) if f.kind is FactKind.NOT_YET else f for f in batch]
        updated, outcomes = facts.apply_message(waiting, batch, now)
        self.items[waiting.workitem_id] = updated
        return waiting.workitem_id, tuple(outcomes)

    def _requested_type(self, waiting: WorkItem) -> str | None:
        return self.requests.get(waiting.workitem_id)

    def _another_delivery(
        self,
        workitem_id: str,
        *,
        new_delivery: bool,
        mailbox_code: str,
        immutable_id: str,
        received_at: dt.datetime,
        verdict: EdgeVerdict,
        filing: tuple[tuple[tuple[str | None, str], ...], bool],
    ) -> Outcome:
        """The same message in another mailbox: one more delivery; decisions belong to the work item. Its attachments and
        whether its sender is internal go with it, so IN8 files this copy as it filed the first (C6 v1)."""
        item = self.items[workitem_id]
        if new_delivery:
            deliveries = [d.to_obj() for d in item.deliveries] + [
                {
                    "mailbox_code": mailbox_code,
                    "immutable_id_hash": sha256(immutable_id),
                    "received_at": received_at.isoformat(),
                    "folder_code": None,
                }
            ]
            item = item.evolve({"deliveries": deliveries})
            self.items[workitem_id] = item
        documents, internal = filing
        return Outcome(item, False, verdict, documents=documents, internal=internal, delivered=new_delivery)

    # ------------------------------------------------------------------ our own sent mail
    def sent(
        self,
        raw: bytes,
        mailbox_code: str,
        immutable_id: str,
        *,
        request_type: str | None = None,
        base_tier: Tier = Tier.W2,
    ) -> tuple[str | None, tuple[FactOutcome, ...]]:
        """A message from sent items. It joins the thread as ours (E1). A reply answers a client wait (rank 5); a
        request for a document opens a wait on them, with its tier and deadline (Design 2A.10, SARA boundary ENT21)."""
        now = self.clock()
        parsed = mime.parse(raw, self.caps, hash_attachments=True)
        view = self.threads.view(parsed.in_reply_to, parsed.references)
        parent = self.items.get(view.parent_workitem_id) if view.parent_workitem_id else None
        if request_type is not None:
            return self._our_request(
                parsed,
                view,
                mailbox_code=mailbox_code,
                immutable_id=immutable_id,
                request_type=request_type,
                base_tier=base_tier,
                now=now,
            )
        if parsed.message_id and not parsed.cap_exceeded:
            owner = parent.owner.owner_ref if parent and parent.owner else None
            linked = parent.job if parent else None
            self.threads.add(
                parsed.message_id,
                ThreadEntry(parsed.text, linked, view.parent_workitem_id, owner, True, mailbox_code, immutable_id),
            )
        if parent is None or parent.state is not State.WAITING_ON_US:
            return None, ()
        updated, outcome = facts.apply(parent, Fact(FactKind.FIRST_SENT_REPLY), now)
        self.items[parent.workitem_id] = updated
        return parent.workitem_id, (outcome,)

    def _our_request(
        self,
        parsed: Parsed,
        view: Any,
        *,
        mailbox_code: str,
        immutable_id: str,
        request_type: str,
        base_tier: Tier,
        now: dt.datetime,
    ) -> tuple[str | None, tuple[FactOutcome, ...]]:
        reg = self.registry.register(parsed.message_id, fingerprint(parsed), mailbox_code, sha256(immutable_id), now.isoformat())
        if not reg.new_item:
            return reg.entry.workitem_id, ()
        parts = separate.split(parsed.text, self.markers)
        subject, _ = separate.clean_subject(parsed.subject, self.markers)
        refs = references.extract(
            parts, subject, attachments=parsed.attachments, recognizer=self.recognizer, index=self.index, thread_texts=()
        )
        decision = linking.decide(  # our own sent item: trusted by where it lies, never by a header
            refs, thread_parent_job=None, trust=Trust.PASSED, high_risk=False, sender_org=None, index=self.index
        )
        item = self._new_item(
            reg.entry,
            refs=refs,
            decision=decision,
            message_class=MessageClass.DOCUMENT_REQUESTED,
            trust_result=Trust.PASSED,
            view=view,
            sender_org=None,
            now=now,
        )
        customer = (self._job(decision.job) or {}).get("customer_org_code")
        tier = deadlines.we_wait_tier(base_tier, self.tiers.get(str(customer)) if customer else None, self.template)
        due = deadlines.we_wait_due(now, tier, self.template, self.calendar)
        item, outcome = facts.apply(item, Fact(FactKind.OUR_REQUEST_SEEN, tier=tier, due_at=due), now)
        self.items[item.workitem_id] = item
        self.requests[item.workitem_id] = request_type
        if parsed.message_id and not parsed.cap_exceeded:
            owner = item.owner.owner_ref if item.owner else None
            self.threads.add(
                parsed.message_id, ThreadEntry(parsed.text, item.job, item.workitem_id, owner, True, mailbox_code, immutable_id)
            )
        return item.workitem_id, (outcome,)
