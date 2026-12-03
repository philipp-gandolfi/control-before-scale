"""The action key (Design 3.3, ADR-002).

An action key has exactly four fields: effect, business ID with fact identity, target instance and window.
The canonical tuple is UTF-8 in NFC with a 4-byte big-endian length before each field, built by this module only.
NFC first, so that one fact written in two Unicode forms is one key, not two (EM09 G-C11).
The SQL primary key is the SHA-256 of the tuple; the tuple is stored beside it. The UUIDv5 is a label.
Never part of the key: rule version, payload, person, attempt, runner, lease generation, Graph ID, subject, body.
"""

import base64
import datetime as dt
import hashlib
import re
import unicodedata
import uuid
from dataclasses import dataclass, fields

from emh.domain.enums import CategoryCode, Effect
from emh.domain.errors import DomainError

KEY_NAMESPACE = uuid.UUID("7f87e27e-a2f5-4bc9-a4b2-bf6d7fa50201")  # MODEL namespace for labels
MAX_FIELD_BYTES = 1024
_VISIBLE_ASCII = re.compile(r"[!-~]{1,256}")  # the business-ID alphabet of action.v1 (C-04)
# Whole-value patterns, always applied with `fullmatch`: `re.match` with `$` let a final line break through (C-04).
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
_QUOTE_NO = re.compile(r"[A-Z0-9-]{1,32}")
_TEMPLATE = re.compile(r"[a-z0-9][a-z0-9-]{2,63}")
_ORG_CODE = re.compile(r"[A-Z0-9-]{2,32}")
_JOB = re.compile(r"[A-Z0-9]{3,32}")
_PURPOSE = re.compile(r"[a-z][a-z0-9-]{1,32}")
_SHA256 = re.compile(r"[0-9a-f]{64}")


def canonical_tuple(parts: tuple[str, ...]) -> bytes:
    """Encode the fields with length prefixes, so that ('ab', 'c') and ('a', 'bc') never collide."""
    out = bytearray()
    for part in parts:
        try:
            raw = unicodedata.normalize("NFC", part).encode("utf-8")
        except UnicodeEncodeError as exc:
            raise DomainError("key.encoding", "a key field is not valid UTF-8") from exc
        if not raw:
            raise DomainError("key.empty_field", "a key field is empty")
        if len(raw) > MAX_FIELD_BYTES:
            raise DomainError("key.field_too_long", f"a key field has {len(raw)} bytes")
        out += len(raw).to_bytes(4, "big") + raw
    return bytes(out)


def decode_tuple(data: bytes) -> tuple[str, ...]:
    """Inverse of canonical_tuple; refuses trailing bytes and short fields."""
    parts: list[str] = []
    i = 0
    while i < len(data):
        if i + 4 > len(data):
            raise DomainError("key.truncated", "length prefix cut off")
        n = int.from_bytes(data[i : i + 4], "big")
        i += 4
        if n == 0 or i + n > len(data):
            raise DomainError("key.truncated", "field cut off or empty")
        try:
            parts.append(data[i : i + n].decode("utf-8"))
        except UnicodeDecodeError as exc:  # a corrupt stored tuple is a domain error, never a crash (EM09 G-C12)
            raise DomainError("key.encoding", "a stored field is not valid UTF-8") from exc
        i += n
    return tuple(parts)


@dataclass(frozen=True, slots=True)
class ActionKey:
    effect: Effect
    business_id: str
    target_instance: str
    window_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.effect, Effect):
            raise DomainError("key.effect", "effect must be an Effect")
        for name in ("business_id", "target_instance", "window_id"):
            value = getattr(self, name)
            if isinstance(value, str):
                object.__setattr__(self, name, unicodedata.normalize("NFC", value))
        self.canonical()  # validates every field

    def parts(self) -> tuple[str, ...]:
        return (self.effect.value, self.business_id, self.target_instance, self.window_id)

    def canonical(self) -> bytes:
        return canonical_tuple(self.parts())

    def key_hash(self) -> str:
        return hashlib.sha256(self.canonical()).hexdigest()

    def tuple_b64(self) -> str:
        return base64.b64encode(self.canonical()).decode("ascii")

    def label(self) -> str:
        return str(uuid.uuid5(KEY_NAMESPACE, self.canonical().hex()))

    def as_dict(self) -> dict[str, str]:
        return {
            "effect": self.effect.value,
            "business_id": self.business_id,
            "target_instance": self.target_instance,
            "window_id": self.window_id,
        }

    @classmethod
    def from_tuple_b64(cls, text: str) -> "ActionKey":
        try:
            raw = base64.b64decode(text, validate=True)
        except ValueError as exc:
            raise DomainError("key.base64", "tuple is not base64") from exc
        parts = decode_tuple(raw)
        if len(parts) != 4:
            raise DomainError("key.arity", f"tuple has {len(parts)} fields, not 4")
        try:
            effect = Effect(parts[0])
        except ValueError as exc:
            raise DomainError("key.effect", "unknown effect in tuple") from exc
        return cls(effect, parts[1], parts[2], parts[3])


KEY_FIELDS = tuple(f.name for f in fields(ActionKey))


def check_stored(key: ActionKey, key_hash: str, tuple_b64: str, label: str) -> list[str]:
    """The domain check for a stored action row: tuple, hash and label must all belong to the key."""
    errors = []
    try:
        if ActionKey.from_tuple_b64(tuple_b64) != key:
            errors.append("tuple does not encode the key")
    except DomainError as exc:
        errors.append(f"tuple unreadable ({exc.code})")
    if key_hash != key.key_hash():
        errors.append("key_hash is not SHA-256 of the tuple")
    if label != key.label():
        errors.append("key_label is not the UUIDv5 of the tuple")
    return errors


# ------------------------------------------------------------ business IDs (Design 3.3)


def _uuid(value: str) -> str:
    if not _UUID.fullmatch(value):
        raise DomainError("bid.workitem", "work item ID must be a lowercase UUID")
    return value


def category_id(workitem_id: str, wait_cycle: int, code: CategoryCode) -> str:
    if not 0 <= wait_cycle <= 999:
        raise DomainError("bid.wait_cycle", "wait cycle out of range")
    return f"workitem:{_uuid(workitem_id)}|wait:{wait_cycle}|cat:{code.value}"


def list_create_id(workitem_id: str) -> str:
    return f"workitem:{_uuid(workitem_id)}"


def list_revision_id(workitem_id: str, revision: int) -> str:
    if not 1 <= revision <= 999_999:
        raise DomainError("bid.revision", "revision out of range")
    return f"workitem:{_uuid(workitem_id)}|rev:{revision}"


def quote_reminder_id(quote_no: str, day: int) -> str:
    if not _QUOTE_NO.fullmatch(quote_no):
        raise DomainError("bid.quote", "quote number not in MODEL format")
    if not 1 <= day <= 364:
        raise DomainError("bid.reminder_day", "reminder day out of range")
    return f"quote:{quote_no}|reminder:{day}"


def quote_reminder_end_id(quote_no: str, valid_until: dt.date) -> str:
    """ENT28: the reminder before the validity end is keyed by that end, so a corrected validity date is a new fact
    and a second run of the same quote is the same key."""
    if not _QUOTE_NO.fullmatch(quote_no):
        raise DomainError("bid.quote", "quote number not in MODEL format")
    return f"quote:{quote_no}|reminder:end:{valid_until.isoformat()}"


def template_folder_id(template: str, *, area: str | None = None, client: str | None = None, purpose: str | None = None) -> str:
    """A folder's identity across template versions: the template name, the area code or the client, and the
    child's stable purpose, never its position or its version (EM11 G-E03). A new version renames through the map
    and keeps the key; a new meaning needs a new purpose. Area 99 belongs to the people (EM11 U10)."""
    if not _TEMPLATE.fullmatch(template):
        raise DomainError("bid.template", "bad template name")
    if (area is None) == (client is None):
        raise DomainError("bid.folder", "name exactly one of area or client")
    if area is not None and not re.fullmatch(r"[1-9][0-9]", area):
        raise DomainError("bid.area", "area code must be 10 to 99")
    if area == "99":
        raise DomainError("bid.area", "the system never touches 99 Personal")
    if client is not None and not _ORG_CODE.fullmatch(client):
        raise DomainError("bid.client", "client code not in CargoWise format")
    if purpose is not None and not _PURPOSE.fullmatch(purpose):
        raise DomainError("bid.purpose", "purpose must be a stable slug")
    head = f"area:{area}" if area is not None else f"client:{client}"
    tail = "" if purpose is None else f"|purpose:{purpose}"
    return f"template:{template}|{head}{tail}"


def template_category_id(template: str, code: CategoryCode) -> str:
    if not _TEMPLATE.fullmatch(template):
        raise DomainError("bid.template", "bad template name")
    return f"template:{template}|category:{code.value}"


def _counter(value: int, upper: int, code: str) -> int:
    if not 1 <= value <= upper:
        raise DomainError(code, f"{code.rsplit('.', maxsplit=1)[-1]} out of range")
    return value


def folder_move_id(workitem_id: str, filing: int) -> str:
    """One move per filing decision of a work item; a new decision has the next number."""
    return f"workitem:{_uuid(workitem_id)}|filing:{_counter(filing, 999, 'bid.filing')}"


def folder_move_reverse_id(workitem_id: str, filing: int) -> str:
    return f"{folder_move_id(workitem_id, filing)}|reverse"


def draft_id(workitem_id: str, draft: int) -> str:
    return f"workitem:{_uuid(workitem_id)}|draft:{_counter(draft, 999, 'bid.draft')}"


def escalation_id(workitem_id: str, stage: int) -> str:
    return f"workitem:{_uuid(workitem_id)}|escalation:{_counter(stage, 9, 'bid.escalation')}"


def edocs_attach_id(job: str, document_sha256: str) -> str:
    """The document's own hash is its identity, so two documents on one job never share a key (EM09 U7)."""
    if not _JOB.fullmatch(job) or not _SHA256.fullmatch(document_sha256):
        raise DomainError("bid.edocs", "need a job number and the document's SHA-256")
    return f"job:{job}|doc:{document_sha256}"


def teams_post_id(workitem_id: str, post: int) -> str:
    """Scoped to one work item like a draft: two items on one job never share a post key (EM11 G-E04, U9)."""
    return f"workitem:{_uuid(workitem_id)}|post:{_counter(post, 999, 'bid.post')}"


def job_fact_id(job: str, fact: str, value: str) -> str:
    """Fact identity for counted notices: a new ETA is a new fact, a repeated row is the same fact."""
    if not re.fullmatch(r"[A-Z0-9]{3,32}", job) or not re.fullmatch(r"[a-z_]{2,32}", fact):
        raise DomainError("bid.job_fact", "bad job number or fact name")
    bid = f"job:{job}|{fact}:{value}"
    if not _VISIBLE_ASCII.fullmatch(value) or not _VISIBLE_ASCII.fullmatch(bid.removeprefix("job:")):  # EM13 G-F15
        raise DomainError("bid.job_fact", "fact value must be visible ASCII and fit the business ID")
    return bid
