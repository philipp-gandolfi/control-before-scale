"""Closed vocabularies of the contracts (Appendix D, revision 5). One place, so code and schemas cannot drift."""

from enum import StrEnum


class Effect(StrEnum):
    CATEGORY_SET = "category.set"
    CATEGORY_REMOVE = "category.remove"
    CATEGORY_ENSURE = "category.ensure"
    FOLDER_ENSURE = "folder.ensure"
    FOLDER_RENAME = "folder.rename"
    FOLDER_MOVE = "folder.move"
    FOLDER_MOVE_REVERSE = "folder.move.reverse"
    DRAFT_CREATE = "draft.create"
    LIST_CREATE = "list.create"
    LIST_REVISE = "list.revise"
    QUOTE_REMIND = "quote.remind"
    SCORECARD_PUBLISH = "scorecard.publish"
    SCORECARD_MAIL_DRAFT = "scorecard.mail.draft"
    SCORECARD_MAIL_SEND = "scorecard.mail.send"
    ESCALATE = "escalate"
    EDOCS_ATTACH = "edocs.attach"
    TEAMS_POST = "teams.post"


SCORECARD_EFFECTS = frozenset({Effect.SCORECARD_PUBLISH, Effect.SCORECARD_MAIL_DRAFT, Effect.SCORECARD_MAIL_SEND})


class ActionStatus(StrEnum):
    SHADOW = "shadow"
    INTENDED = "intended"
    CALLING = "calling"
    PUBLISHED = "published"
    OUTCOME_UNKNOWN = "outcome_unknown"
    REVERSED = "reversed"


class Mode(StrEnum):
    REPORT = "report"
    SHADOW = "shadow"
    LIMITED = "limited"
    WRITE = "write"


class Stage(StrEnum):
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"


STAGE_OF_EFFECT: dict[Effect, Stage] = {
    Effect.CATEGORY_SET: Stage.L1,
    Effect.CATEGORY_REMOVE: Stage.L1,
    Effect.DRAFT_CREATE: Stage.L2,
    Effect.FOLDER_ENSURE: Stage.L3,
    Effect.FOLDER_RENAME: Stage.L3,
    Effect.FOLDER_MOVE: Stage.L3,
    Effect.FOLDER_MOVE_REVERSE: Stage.L3,
}


class State(StrEnum):
    NEW = "new"
    ASSIGNED = "assigned"
    WAITING_ON_US = "waiting_on_us"
    ANSWERED = "answered"
    WAITING_ON_THEM = "waiting_on_them"
    ANSWER_TO_REVIEW = "answer_to_review"
    ESCALATED = "escalated"
    REVIEW = "review"
    NOISE = "noise"
    DONE = "done"


class Tier(StrEnum):
    W1 = "W1"
    W2 = "W2"
    W4 = "W4"
    TW = "TW"


WAIT_TIERS = frozenset({Tier.W1, Tier.W2, Tier.W4})


class CategoryCode(StrEnum):
    W1 = "W1"
    W2 = "W2"
    W4 = "W4"
    TW = "TW"
    OD = "OD"
    HR = "HR"


class RefKind(StrEnum):
    CW_JOB = "cw_job"
    HBL = "hbl"
    MBL = "mbl"
    CONTAINER = "container"
    AWB = "awb"
    PO = "po"
    INVOICE = "invoice"


class Location(StrEnum):
    NEW = "new"
    SUBJECT = "subject"
    QUOTED = "quoted"
    SIGNATURE = "signature"
    DISCLAIMER = "disclaimer"
    ATTACHMENT_NAME = "attachment_name"
    ATTACHMENT_TEXT = "attachment_text"


class Evidence(StrEnum):
    E2 = "E2"
    E3 = "E3"
    NONE = "none"


class CheckDigit(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    NOT_APPLICABLE = "not_applicable"


class JobResolution(StrEnum):
    RESOLVED = "resolved"
    NONE = "none"
    AMBIGUOUS = "ambiguous"


class Trust(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    NONE = "none"
    NOT_EVALUATED = "not_evaluated"


class MessageClass(StrEnum):
    STATUS_INQUIRY = "status_inquiry"
    DOCUMENT_RECEIVED = "document_received"
    DOCUMENT_REQUESTED = "document_requested"
    CHANGE_REQUEST = "change_request"
    APPROVAL_OR_RELEASE = "approval_or_release"
    EXCEPTION_DELAY = "exception_delay"
    EXCEPTION_DAMAGE = "exception_damage"
    EXCEPTION_CUSTOMS_HOLD = "exception_customs_hold"
    EXCEPTION_DEMURRAGE_DETENTION = "exception_demurrage_detention"
    SUPPLIER_INVOICE = "supplier_invoice"
    PAYMENT_OR_REMITTANCE = "payment_or_remittance"
    BANK_DETAIL_CHANGE = "bank_detail_change"
    QUOTE_OR_RATE_REQUEST = "quote_or_rate_request"
    BOOKING_OR_ORDER = "booking_or_order"
    CARRIER_NOTICE = "carrier_notice"
    NOISE_AUTO_REPLY = "noise_auto_reply"
    NOISE_NDR = "noise_ndr"
    NOISE_NEWSLETTER = "noise_newsletter"
    NOISE_SPAM_PHISH = "noise_spam_phish"
    UNCLEAR = "unclear"


NOISE_CLASSES = frozenset({MessageClass.NOISE_AUTO_REPLY, MessageClass.NOISE_NDR, MessageClass.NOISE_NEWSLETTER})


class HighRiskReason(StrEnum):
    BANK_CHANGE = "bank_change"
    PAYMENT_ROUTE_CHANGE = "payment_route_change"
    URGENT_RELEASE = "urgent_release"
    LOOKALIKE_DOMAIN = "lookalike_domain"
    DELIVERY_ADDRESS_CHANGE = "delivery_address_change"
    CONSIGNEE_CHANGE = "consignee_change"
    REPLY_TO_MISMATCH = "reply_to_mismatch"
    SENDER_DOMAIN_MISMATCH = "sender_domain_mismatch"


class ReviewReason(StrEnum):
    HIGH_RISK_BANK_CHANGE = "high_risk_bank_change"
    HIGH_RISK_PAYMENT_ROUTE = "high_risk_payment_route"
    HIGH_RISK_URGENT_RELEASE = "high_risk_urgent_release"
    LOOKALIKE_DOMAIN = "lookalike_domain"
    HIGH_RISK_ADDRESS_CHANGE = "high_risk_address_change"
    HIGH_RISK_CONSIGNEE_CHANGE = "high_risk_consignee_change"
    REPLY_TO_MISMATCH = "reply_to_mismatch"
    SENDER_DOMAIN_MISMATCH = "sender_domain_mismatch"
    NO_VERIFIED_PHONE = "no_verified_phone"
    FOLDED_REFERENCE = "folded_reference"
    UNASSIGNED_CODE_POINT = "unassigned_code_point"
    QUOTE_ONLY_REFERENCE = "quote_only_reference"
    ATTACHMENT_ONLY_REFERENCE = "attachment_only_reference"
    CORROBORATING_REFERENCE_ONLY = "corroborating_reference_only"
    PARTY_PROFILE_SUGGESTION = "party_profile_suggestion"
    ARCHIVED_THREAD_REFERENCE = "archived_thread_reference"
    TRUST_FAILED = "trust_failed"
    HARD_FORMAT = "hard_format"
    CAP_EXCEEDED = "cap_exceeded"
    PARSER_DEFECT = "parser_defect"
    IDENTITY_COLLISION = "identity_collision"
    THREAD_JOB_CONFLICT = "thread_job_conflict"
    NO_MATCH = "no_match"
    SEVERAL_MATCHES = "several_matches"
    UNSPLITTABLE = "unsplittable"
    DELIVERY_FAILURE_REPORT = "delivery_failure_report"
    STALE_READMODEL = "stale_readmodel"
    QUOTE_VALIDITY_MISSING = "quote_validity_missing"  # ENT27: a quote without a readable date
    SECURITY_VERDICT = "security_verdict"  # O10: spam or phishing by the security verdict at the door (IN1)


HIGH_RISK_REVIEW = frozenset(
    {
        ReviewReason.HIGH_RISK_BANK_CHANGE,
        ReviewReason.HIGH_RISK_PAYMENT_ROUTE,
        ReviewReason.HIGH_RISK_URGENT_RELEASE,
        ReviewReason.LOOKALIKE_DOMAIN,
        ReviewReason.HIGH_RISK_ADDRESS_CHANGE,
        ReviewReason.HIGH_RISK_CONSIGNEE_CHANGE,
        ReviewReason.REPLY_TO_MISMATCH,
        ReviewReason.SENDER_DOMAIN_MISMATCH,
        ReviewReason.NO_VERIFIED_PHONE,
    }
)


class ClosureMethod(StrEnum):
    READMODEL_CLEARED = "readmodel_cleared"
    PERSON_CONFIRMED = "person_confirmed"
    PERSON_MARKED_ANSWERED = "person_marked_answered"
    CALLBACK_VERIFIED_NUMBER = "callback_verified_number"
    DESK_LEAD_ALTERNATIVE_VERIFICATION = "desk_lead_alternative_verification"
    PERSON_ANSWERED_BY_PHONE = "person_answered_by_phone"  # ENT25: a client wait answered on the phone


HIGH_RISK_CLOSURES = frozenset({ClosureMethod.CALLBACK_VERIFIED_NUMBER, ClosureMethod.DESK_LEAD_ALTERNATIVE_VERIFICATION})


class QuoteStage(StrEnum):
    OPEN = "open"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"


class QuoteReason(StrEnum):
    PRICE = "PRICE"
    TRANSIT = "TRANSIT"
    SERVICE = "SERVICE"
    COMPETITOR = "COMPETITOR"
    CANCELLED = "CANCELLED"
    OTHER = "OTHER"


class DecidedBy(StrEnum):
    PERSON = "person"
    CARGOWISE_QUOTE_STATUS = "cargowise_quote_status"
    EXPIRY = "expiry"


class IdentityKind(StrEnum):
    INTERNET_MESSAGE_ID = "internet_message_id"
    FINGERPRINT = "fingerprint"


class EventSource(StrEnum):
    CARGOWISE_EXPORT = "cargowise.export"
    CARGOWISE_EADAPTOR_NEXT = "cargowise.eadaptor_next"


class EventType(StrEnum):
    MILESTONE = "milestone"
    ETA_CHANGED = "eta_changed"
    DOCUMENT_RECEIVED = "document_received"
    DOCUMENT_MISSING = "document_missing"
    EXCEPTION = "exception"
    CUSTOMS_HOLD = "customs_hold"
    DELIVERED = "delivered"


class ClientTier(StrEnum):
    """Client ranks A to E by Pareto share (ENT26); the template's `{tier}` placeholder."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
