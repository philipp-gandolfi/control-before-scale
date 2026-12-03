"""Pydantic models for the core contracts: `action.v1`, `workitem.v1`, `event.v1` (ADR-015, proposal).

The published contracts are the JSON Schemas in `emh/contracts/schemas` (Appendix D, revision 5). These models
mirror them: field names, required fields and enum values must agree with the schemas (a test fails if they
drift), and every conditional of the schema is a model validator here. On top, each model runs the domain
validators a schema cannot express. Input is always JSON text in strict mode: no type coercion.
"""

import datetime as dt
import json
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    model_validator,
)

from emh.domain import timestamps, validators
from emh.domain.enums import (
    HIGH_RISK_CLOSURES,
    HIGH_RISK_REVIEW,
    NOISE_CLASSES,
    SCORECARD_EFFECTS,
    STAGE_OF_EFFECT,
    WAIT_TIERS,
    ActionStatus,
    CheckDigit,
    ClosureMethod,
    DecidedBy,
    Effect,
    EventSource,
    EventType,
    Evidence,
    HighRiskReason,
    IdentityKind,
    JobResolution,
    Location,
    MessageClass,
    Mode,
    QuoteReason,
    QuoteStage,
    RefKind,
    ReviewReason,
    Stage,
    State,
    Tier,
    Trust,
)
from emh.domain.errors import DomainError

UUID_ANY = r"[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
ZONE = r"[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}"
ISO_WEEK = r"[0-9]{4}-W(?:0[1-9]|[1-4][0-9]|5[0-3])"
DATE = r"[0-9]{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])"


def _rfc3339_date_time(value: object, info: ValidationInfo) -> object:
    """`-00:00` takes the zone of the environment the caller names (`parse(..., local_zone=...)`, U16)."""
    zone = (info.context or {}).get("local_zone")
    return timestamps.parse_date_time(value, local_zone=zone) if isinstance(value, str) else value


def _rfc3339_date(value: object) -> object:
    return timestamps.parse_date(value) if isinstance(value, str) else value


# C-04: one RFC 3339 profile for both layers (domain/timestamps.py). The string is parsed here and the parsed value
# goes on to pydantic's strict check, so a number or a naive time is still refused and the output is unchanged.
Rfc3339DateTime = Annotated[AwareDatetime, BeforeValidator(_rfc3339_date_time)]
Rfc3339Date = Annotated[dt.date, BeforeValidator(_rfc3339_date)]

Hex64 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
UuidStr = Annotated[str, StringConstraints(pattern=rf"^{UUID_ANY}$")]
MailboxCode = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{1,31}$")]
JobNo = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{3,32}$")]
CodeStr = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9:._/@-]{0,63}$")]
FactName = Annotated[str, StringConstraints(pattern=r"^[a-z_]{3,48}$")]

# O10: a message the security verdict marks as spam or phishing stays in the inbox and on the review list.
SECURITY_STATES = frozenset({State.NEW, State.ASSIGNED, State.REVIEW, State.DONE})

STRICT = ConfigDict(extra="forbid", strict=True, frozen=True, populate_by_name=False)


class _Contract(BaseModel):
    """Base for contract models. `_absent_not_null` lists fields the schema allows to be absent but not null:
    pydantic would accept null for an Optional, so an explicit null is refused after validation. (A `before`
    validator would switch strict JSON parsing to Python mode, where a datetime string is refused.)"""

    model_config = STRICT
    _absent_not_null: ClassVar[tuple[str, ...]] = ()

    @model_validator(mode="after")
    def _no_explicit_null(self) -> Self:
        for name in self._absent_not_null:
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} may be absent but not null")
        return self

    @classmethod
    def from_json(cls, text: str | bytes) -> Self:
        return cls.model_validate_json(text)

    @classmethod
    def from_obj(cls, obj: Mapping[str, Any], *, local_zone: dt.tzinfo | None = None) -> Self:
        return cls.model_validate_json(json.dumps(obj), context={"local_zone": local_zone})

    def to_obj(self) -> dict[str, Any]:
        out: dict[str, Any] = self.model_dump(mode="json", by_alias=True, exclude_unset=True)
        return out

    def evolve(self, changes: Mapping[str, Any]) -> Self:
        """A validated copy with some fields replaced (JSON names)."""
        data = self.to_obj()
        data.update(changes)
        return type(self).model_validate_json(json.dumps(data))


# ---------------------------------------------------------------- action.v1


class ActionKeyModel(_Contract):
    effect: Effect
    business_id: Annotated[
        str, StringConstraints(max_length=300, pattern=r"^(?:workitem|job|message|template|scorecard|quote):[!-~]{1,256}$")
    ]
    target_instance: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    window_id: Annotated[str, StringConstraints(pattern=rf"^(?:none|{ISO_WEEK}@{ZONE}|{DATE}@{ZONE})$")]


class RuleRef(_Contract):
    rule_id: CodeStr
    rule_version: CodeStr


class Reconcile(_Contract):
    attempts: Annotated[int, Field(ge=0)] | None = None
    last_result: Literal["present", "absent", "unreadable", "several"] | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = ("attempts", "last_result")


BID_PATTERNS: dict[frozenset[Effect], str] = {
    frozenset(
        {Effect.CATEGORY_SET, Effect.CATEGORY_REMOVE}
    ): rf"^workitem:{UUID_ANY}\|wait:[0-9]{{1,3}}\|cat:(?:W1|W2|W4|TW|OD|HR)$",
    frozenset({Effect.LIST_CREATE}): rf"^workitem:{UUID_ANY}$",
    frozenset({Effect.LIST_REVISE}): rf"^workitem:{UUID_ANY}\|rev:[1-9][0-9]{{0,5}}$",
    # Reminder days 1 to 364, the same ceiling as keys.quote_reminder_id (EM11 G-E07); ENT28's reminder before the
    # end carries the validity date (keys.quote_reminder_end_id).
    frozenset({Effect.QUOTE_REMIND}): (
        r"^quote:[A-Z0-9-]{1,32}\|reminder:(?:[1-9]|[1-9][0-9]|[12][0-9]{2}|3[0-5][0-9]|36[0-4]|end:" + DATE + r")$"
    ),
    # Folder and category identity does not carry the template version: a new version keeps every key. A child
    # folder is named by its stable purpose, never by its position (EM11 G-E03); area 99 is never a target (U10).
    frozenset({Effect.FOLDER_ENSURE, Effect.FOLDER_RENAME}): (
        r"^template:[a-z0-9][a-z0-9-]{2,63}\|(?:area:(?!99)[1-9][0-9]|client:[A-Z0-9-]{2,32})"
        r"(?:\|purpose:[a-z][a-z0-9-]{1,32})?$"
    ),
    frozenset({Effect.CATEGORY_ENSURE}): r"^template:[a-z0-9][a-z0-9-]{2,63}\|category:(?:W1|W2|W4|TW|OD|HR)$",
    # Business IDs for the remaining effects (EM09 U7).
    frozenset({Effect.FOLDER_MOVE}): rf"^workitem:{UUID_ANY}\|filing:[1-9][0-9]{{0,2}}$",
    frozenset({Effect.FOLDER_MOVE_REVERSE}): rf"^workitem:{UUID_ANY}\|filing:[1-9][0-9]{{0,2}}\|reverse$",
    frozenset({Effect.DRAFT_CREATE}): rf"^workitem:{UUID_ANY}\|draft:[1-9][0-9]{{0,2}}$",
    frozenset({Effect.ESCALATE}): rf"^workitem:{UUID_ANY}\|escalation:[1-9]$",
    frozenset({Effect.EDOCS_ATTACH}): r"^job:[A-Z0-9]{3,32}\|doc:[0-9a-f]{64}$",
    frozenset({Effect.TEAMS_POST}): rf"^workitem:{UUID_ANY}\|post:[1-9][0-9]{{0,2}}$",
    SCORECARD_EFFECTS: r"^scorecard:(?:branch_manager|operations|it)$",
}


class Action(_Contract):
    schema_version: Literal["action.v1"]
    key: ActionKeyModel
    key_hash: Hex64
    canonical_tuple_b64: Annotated[
        str, StringConstraints(max_length=8192, pattern=r"^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$")
    ]
    key_label: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")]
    status: ActionStatus
    fence: Annotated[int, Field(ge=0)]
    calls: Annotated[int, Field(ge=0, le=2)]
    rule: RuleRef
    mode: Mode
    stage: Stage | None = None
    target_native_id_hash: Hex64 | None = None
    reconcile: Reconcile | None = None
    created_at: Rfc3339DateTime
    updated_at: Rfc3339DateTime | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = ("stage", "reconcile", "updated_at")

    @model_validator(mode="after")
    def _rules(self) -> Self:
        effect = self.key.effect
        if self.mode in (Mode.REPORT, Mode.SHADOW) and effect not in SCORECARD_EFFECTS:
            _need(self.status is ActionStatus.SHADOW and self.calls == 0, "report and shadow rows are shadow with no call")
        if effect is Effect.TEAMS_POST:
            _need(self.status is ActionStatus.SHADOW and self.calls == 0, "Teams posts stay in shadow")
        if effect is Effect.EDOCS_ATTACH and self.mode is not Mode.WRITE:
            _need(self.status is ActionStatus.SHADOW, "eDocs attaches are shadow outside write")
        if self.status is ActionStatus.PUBLISHED:
            _need(self.target_native_id_hash is not None, "a published row names its target")
        if self.status is ActionStatus.SHADOW:
            _need(self.calls == 0, "a shadow row made no call")
        for effects, pattern in BID_PATTERNS.items():
            if effect in effects:
                validators.need_match(pattern, self.key.business_id, "business ID does not fit the effect")
        if effect in SCORECARD_EFFECTS:
            validators.need_match(rf"^{ISO_WEEK}@{ZONE}$", self.key.window_id, "scorecard effects need an ISO week")
        else:
            _need(self.key.window_id == "none", "only scorecard effects carry a window")
        if self.mode is Mode.LIMITED and effect in STAGE_OF_EFFECT:
            _need(self.stage is STAGE_OF_EFFECT[effect], "the stage must match the effect in limited")
        errors = validators.action_domain(
            self.key.model_dump(mode="json"), self.key_hash, self.canonical_tuple_b64, self.key_label
        )
        if errors:
            raise ValueError("; ".join(errors))
        return self


def _need(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


# ---------------------------------------------------------------- workitem.v1


class Identity(_Contract):
    kind: IdentityKind
    value_hash: Hex64
    collision_id: UuidStr | None


class Delivery(_Contract):
    mailbox_code: MailboxCode
    immutable_id_hash: Hex64
    received_at: Rfc3339DateTime
    folder_code: Annotated[str, StringConstraints(pattern=r"^[0-9]{2}(?:/[A-Z0-9-]{2,32})?(?:/[1-9])?$")] | None = None


class Thread(_Contract):
    parent_workitem_id: UuidStr | None = None
    parent_job: JobNo | None = None


class ReferenceModel(_Contract):
    kind: RefKind
    value_norm: Annotated[str, StringConstraints(pattern=r"^[A-Z0-9-]{1,64}$")]
    location: Location
    evidence: Evidence
    folded: bool
    check_digit: CheckDigit
    readmodel_matches: Annotated[int, Field(ge=0)]
    resolved_job: JobNo | None
    matched_jobs: list[JobNo] | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = ("matched_jobs",)

    @model_validator(mode="after")
    def _evidence_follows_location(self) -> Self:
        if self.location in (
            Location.QUOTED,
            Location.SIGNATURE,
            Location.DISCLAIMER,
            Location.ATTACHMENT_NAME,
            Location.ATTACHMENT_TEXT,
        ):
            _need(self.evidence is Evidence.NONE, "quotes, signatures and attachments carry no evidence")
        if self.location is Location.NEW:
            _need(self.evidence in (Evidence.E2, Evidence.NONE), "the new part is E2 or none")
        if self.location is Location.SUBJECT:
            _need(self.evidence in (Evidence.E2, Evidence.E3, Evidence.NONE), "the subject is E2, E3 or none")
        if self.folded or self.check_digit is CheckDigit.FAILED:
            _need(self.evidence is Evidence.NONE, "folded or failed references carry no evidence")
        if self.readmodel_matches != 1:
            _need(self.resolved_job is None, "only a single match resolves")
        if self.readmodel_matches > 1:  # EM11 G-E01
            jobs = self.matched_jobs or []
            _need(
                len(jobs) == self.readmodel_matches and len(set(jobs)) == len(jobs),
                "a token with several matches lists each matched job once",
            )
        else:
            _need(self.matched_jobs is None, "only a token with several matches lists its jobs")
        if self.kind is RefKind.CW_JOB and self.resolved_job is not None:  # EM11 G-E02
            _need(self.resolved_job == self.value_norm, "a job number resolves only to itself")
        return self


class Risk(_Contract):
    high_risk: bool
    reasons: list[HighRiskReason]
    trust: Trust

    @model_validator(mode="after")
    def _reasons(self) -> Self:
        _need(len(set(self.reasons)) == len(self.reasons), "risk reasons are unique")
        _need(bool(self.reasons) == self.high_risk, "high risk has reasons, and only high risk has them")
        return self


class Owner(_Contract):
    team_code: MailboxCode | None = None
    owner_ref: Annotated[str, StringConstraints(pattern=r"^staff:[0-9a-f]{16}$")] | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = ("team_code",)


class Review(_Contract):
    reason: ReviewReason
    due_at: Rfc3339DateTime


class Closure(_Contract):
    method: ClosureMethod
    at: Rfc3339DateTime


class Quote(_Contract):
    stage: QuoteStage
    valid_until: Rfc3339Date
    reason: QuoteReason | None
    decided_by: DecidedBy | None

    @model_validator(mode="after")
    def _stages(self) -> Self:
        if self.stage is QuoteStage.OPEN:
            _need(self.reason is None and self.decided_by is None, "an open quote is undecided")
        elif self.stage is QuoteStage.ACCEPTED:
            _need(
                self.reason is None and self.decided_by in (DecidedBy.PERSON, DecidedBy.CARGOWISE_QUOTE_STATUS),
                "acceptance only by a person or CargoWise",
            )
        elif self.stage is QuoteStage.REJECTED:
            _need(
                self.reason is not None and self.decided_by in (DecidedBy.PERSON, DecidedBy.CARGOWISE_QUOTE_STATUS),
                "a rejection has a reason and a decider",
            )
        else:
            _need(self.reason is None and self.decided_by is DecidedBy.EXPIRY, "expiry is decided by expiry")
        return self


class HistoryEntry(_Contract):
    at: Rfc3339DateTime
    from_: State = Field(alias="from")
    to: State
    fact: FactName


class WorkItem(_Contract):
    schema_version: Literal["workitem.v1"]
    workitem_id: UuidStr
    identity: Identity
    deliveries: Annotated[list[Delivery], Field(min_length=1)]
    thread: Thread | None = None
    references: list[ReferenceModel] | None = None
    job: JobNo | None
    job_suggested: JobNo | None = None
    job_resolution: JobResolution
    class_: MessageClass = Field(alias="class")
    risk: Risk
    owner: Owner | None = None
    state: State
    tier: Tier | None
    not_yet_resets: Annotated[int, Field(ge=0, le=3)]
    due_at: Rfc3339DateTime | None = None
    review: Review | None
    closure: Closure | None
    quote: Quote | None = None
    readmodel_snapshot: Hex64
    history: list[HistoryEntry] | None = None
    created_at: Rfc3339DateTime

    _absent_not_null: ClassVar[tuple[str, ...]] = ("thread", "references", "owner", "history")

    @model_validator(mode="after")
    def _rules(self) -> Self:
        refs = self.references or []
        if self.job_resolution is JobResolution.RESOLVED:
            _need(self.job is not None, "a resolved item names its job")
            _need(not self.risk.high_risk and self.risk.trust is Trust.PASSED, "links need trust and no high risk")
            _need(any(_strict_token(r) for r in refs), "a link needs a job number at E2 with one match")
        else:
            _need(self.job is None, "an unresolved item carries no job")
        if any(r.location is Location.SUBJECT and r.evidence is Evidence.E2 for r in refs):  # revision 7, decision 238
            parent = self.thread
            _need(
                parent is None or (parent.parent_workitem_id is None and parent.parent_job is None),
                "a subject at E2 belongs to a message that starts a thread",
            )
        if self.risk.high_risk:
            _need(self.state in (State.REVIEW, State.DONE), "high risk is in review or done")
            if self.state is State.REVIEW:
                _need(self.review is not None and self.review.reason in HIGH_RISK_REVIEW, "high risk needs a high-risk reason")
            if self.state is State.DONE:
                _need(
                    self.closure is not None and self.closure.method in HIGH_RISK_CLOSURES,
                    "high risk closes only after a callback or the desk lead's verification",
                )
        if self.state is State.REVIEW:
            _need(self.review is not None, "a review item has a reason and a deadline")
        if self.state is State.DONE:
            _need(self.closure is not None, "a done item says how it closed")
        else:
            _need(self.closure is None, "only done items have a closure")
        if self.state is State.NOISE:
            _need(
                self.class_ in NOISE_CLASSES and self.tier is None and not self.risk.high_risk,
                "noise is a noise class, without tier or high risk",
            )
        if self.state in (State.WAITING_ON_US, State.WAITING_ON_THEM, State.ESCALATED):
            _need(self.due_at is not None, "a wait has its deadline")
        if self.state is State.WAITING_ON_US:
            _need(self.tier is Tier.TW, "they wait for us: TW")
        if self.state in (State.WAITING_ON_THEM, State.ESCALATED):
            _need(self.tier in WAIT_TIERS, "we wait: W1, W2 or W4")
        if self.state in (State.DONE, State.NOISE, State.ANSWERED, State.REVIEW, State.NEW):
            _need(self.tier is None, "no tier in this state")
        if self.review is not None and self.review.reason is ReviewReason.SECURITY_VERDICT:  # O10
            _need(self.class_ is MessageClass.NOISE_SPAM_PHISH, "the security verdict reason belongs to spam and phishing")
        if self.class_ is MessageClass.NOISE_SPAM_PHISH:  # EM09 G-C03, O10: inbox and review list, never linked
            _need(self.state in SECURITY_STATES, "spam and phishing stay on the review list")
            _need(self.job_resolution is not JobResolution.RESOLVED, "spam and phishing never link")
            if self.state is State.REVIEW and not self.risk.high_risk:
                _need(
                    self.review is not None and self.review.reason is ReviewReason.SECURITY_VERDICT,
                    "spam and phishing are reviewed for the security verdict",
                )
        errors = validators.workitem_domain(self.to_obj())
        if errors:
            raise ValueError("; ".join(errors))
        return self


def _strict_token(r: ReferenceModel) -> bool:
    return (
        r.kind is RefKind.CW_JOB
        and r.location in (Location.NEW, Location.SUBJECT)
        and r.evidence is Evidence.E2
        and not r.folded
        and r.check_digit is not CheckDigit.FAILED
        and r.readmodel_matches == 1
        and r.resolved_job is not None
    )


# ---------------------------------------------------------------- event.v1

EventId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9:._-]{7,127}$")]


class Event(_Contract):
    schema_version: Literal["event.v1"]
    status: Literal["PROPOSAL"]
    event_id: EventId
    source: EventSource
    occurred_at: Rfc3339DateTime
    job_key: JobNo
    type: EventType
    evidence_ref: Annotated[str, StringConstraints(pattern=r"^(?:export|eadaptor):[A-Za-z0-9:._+-]{1,240}$")] | None = None
    corrects_event_id: EventId | None = None

    @model_validator(mode="after")
    def _rules(self) -> Self:
        errors = validators.event_domain(self.to_obj())
        if errors:
            raise ValueError("; ".join(errors))
        return self


# ---------------------------------------------------------------- readmodel.v1 (O11, Design 3.2)

Str32 = Annotated[str, StringConstraints(max_length=32)]
Str40 = Annotated[str, StringConstraints(max_length=40)]
Str64 = Annotated[str, StringConstraints(max_length=64)]
Str128 = Annotated[str, StringConstraints(max_length=128)]
OrgRole = Literal[
    "customer", "shipper", "consignee", "ocean_carrier", "air_carrier", "road_carrier", "partner_agent",
    "customs_broker", "authority", "supplier", "internal", "system",
]  # fmt: skip
BranchCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}-[0-9]{2}$")]


class Snapshot(_Contract):
    exported_at: Rfc3339DateTime
    row_counts: dict[str, Annotated[int, Field(ge=0)]]
    sha256: Hex64


class Branch(_Contract):
    code: BranchCode
    name: Str64 | None = None
    time_zone: Annotated[str, StringConstraints(pattern=rf"^{ZONE}$")]

    _absent_not_null: ClassVar[tuple[str, ...]] = ("name",)


class Organization(_Contract):
    name: Str128
    role: OrgRole
    domain: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}\.)+[A-Za-z]{2,63}$")]
    verified_phone_ref: Annotated[str, StringConstraints(pattern=r"^phone:[0-9a-f]{16}$")] | None = None


class Milestone(_Contract):
    event: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{2,64}$")]
    at: Str40
    document_type: Str64 | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = ("document_type",)


class DocumentRequest(_Contract):
    request_id: Str64
    job: Str32
    document_type: Str64
    owner_role: Str64 | None = None
    sent_at: Str40
    due_at: Str40 | None = None
    outbound_message_id: Str128 | None = None
    in_reply_to: Str128 | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = ("owner_role", "due_at")


FIXTURE_REQUEST_FIELDS = ("expected_state_at_snapshot", "expected_followup_at_snapshot", "anchor_fixture_id")


class FixtureDocumentRequest(DocumentRequest):
    """A request in a fixture may carry the expected results of the realism corpus (`job_fixture`)."""

    expected_state_at_snapshot: Annotated[str, StringConstraints(max_length=48)] | None = None
    expected_followup_at_snapshot: Annotated[str, StringConstraints(max_length=48)] | None = None
    anchor_fixture_id: Str128 | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = (
        "owner_role", "due_at", "expected_state_at_snapshot", "expected_followup_at_snapshot",
    )  # fmt: skip


class Notice(_Contract):
    notification_id: Str128 | None
    job: Str128 | None
    sent_at: Str128 | None
    channel: Str128 | None
    recipient_role: Str128 | None = None
    recipient_org_code: Str128 | None = None
    trigger_milestone: Str128 | None = None
    topic: Str128 | None = None
    outbound_message_id: Str128 | None = None
    dispatch_result: Str128 | None = None
    recipient_acknowledged_at: Str128 | None = None
    reported_eta: Str128 | None = None


class Job(_Contract):
    job_number: JobNo
    mode: Literal["ocean", "air", "road"]
    status: Literal["open", "closed"]
    branch_code: BranchCode
    customer_org_code: Str32 | None = None
    carrier_org_code: Str32 | None = None
    party_org_codes: list[Str64] | None = None
    house_bill_of_lading: Str128 | None = None
    master_bill_of_lading: Str128 | None = None
    road_reference: Str128 | None = None
    containers: list[Str64] | None = None
    air_waybills: list[Str64] | None = None
    purchase_orders: list[Str64] | None = None
    supplier_invoice_references: list[Str64] | None = None
    eta: Str128 | None = None
    milestones: list[Milestone] | None = None
    missing_documents: list[Str64] | None = None
    document_requests: list[FixtureDocumentRequest] | None = None  # the superset; production is checked below
    recent_proactive_notifications: list[Notice] | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = (
        "customer_org_code", "carrier_org_code", "party_org_codes", "containers", "air_waybills", "purchase_orders",
        "supplier_invoice_references", "milestones", "missing_documents", "document_requests",
        "recent_proactive_notifications",
    )  # fmt: skip


FIXTURE_ONLY = ("evaluation_window", "label", "model_version", "purpose", "synthetic")


class ReadModel(_Contract):
    """The pydantic mirror of `readmodel.v1` (O11). Times in the export stay text here; the snapshot time follows
    U16: `-00:00` is read in the zone the caller names, the branch zone of the export."""

    schema_version: Literal["readmodel.v1"]
    environment: Literal["production", "fixture"]
    snapshot: Snapshot
    branch: Branch
    organizations: dict[str, Organization]
    jobs: list[Job]
    evaluation_window: dict[str, Any] | None = None
    label: str | None = None
    model_version: str | None = None
    purpose: str | None = None
    synthetic: bool | None = None

    _absent_not_null: ClassVar[tuple[str, ...]] = FIXTURE_ONLY

    @model_validator(mode="after")
    def _production_has_no_fixture_fields(self) -> Self:
        if self.environment == "production":
            present = [f for f in FIXTURE_ONLY if f in self.model_fields_set]
            requests = [r for j in self.jobs for r in j.document_requests or []]
            present += [f for r in requests for f in FIXTURE_REQUEST_FIELDS if f in r.model_fields_set]
            _need(not present, "production loads reject the fixture-only fields")
        return self


MODELS: dict[str, type[_Contract]] = {"action.v1": Action, "workitem.v1": WorkItem, "event.v1": Event, "readmodel.v1": ReadModel}


def parse(contract: str, obj: Mapping[str, Any], *, local_zone: dt.tzinfo | None = None) -> _Contract:
    """`local_zone`: the branch zone of the record's environment, for a time written with `-00:00` (U16)."""
    model = MODELS.get(contract)
    if model is None:
        raise DomainError("contract.unknown", f"no model for {contract}")
    return model.from_obj(obj, local_zone=local_zone)
