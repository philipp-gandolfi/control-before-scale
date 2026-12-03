"""IN3 Identity (Design 2A.4, ADR-014, EM07 G-N03): one work item per message, however many deliveries.

- The Internet-Message-ID, normalized (angle brackets, whitespace, case of the domain part only), never NFKC.
- A fallback fingerprint when it is missing: normalized sender, recipients, date, subject, body bytes and attachment
  hashes. Transport headers are not part of it, so the same message delivered twice with other `Received` lines is
  one work item (V1 risk «MIME equality»).
- The same Message-ID with a different fingerprint is a collision: two rows joined by one collision ID, both on the
  review list, never a silent merge and never a lost delivery.
- Work item IDs are UUIDv5 over the identity, so a replay after a crash finds the same item.
- A forward links to its original only when the hash of its normalized quoted text and its attachment hashes match a
  known delivery and the quote is longer than the configured minimum; otherwise it goes to the review list.
The registry and the known deliveries keep their state in mappings: plain dictionaries in memory, or the tables of
the SQL store (`emh.adapters.sql.state`, C5 v3, O28), which hold hashes and identifiers, never content. Every change
is written back to the mapping, so a store that hands out copies sees it.
"""

import email.utils
import hashlib
import json
import re
import unicodedata
import uuid
from collections.abc import Iterable, MutableMapping
from dataclasses import dataclass, field

from emh.domain.enums import IdentityKind
from emh.inbound.mime import Parsed

ITEM_NAMESPACE = uuid.UUID("3c9a1f52-7a1e-4d43-9b6f-1d2e0c5a8b71")  # MODEL namespace for work item IDs
COLLISION_NAMESPACE = uuid.UUID("5e2b7d10-4c3a-4f8e-a1b9-6d0f2c7e9a34")


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_message_id(raw: str | None) -> str | None:
    """`<Local@Domain.EXAMPLE>` -> `<Local@domain.example>`; anything without an `@` counts as missing."""
    if raw is None:
        return None
    value = "".join(raw.split()).removeprefix("<").removesuffix(">")
    local, at, domain = value.rpartition("@")
    if not at or not local or not domain:
        return None
    return f"<{local}@{domain.lower()}>"


def _date(text: str) -> str:
    try:
        parsed = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return " ".join(text.split())
    return parsed.isoformat() if parsed.tzinfo is not None else " ".join(text.split())


def fingerprint(p: Parsed) -> str:
    """ADR-014's fallback identity. Attachment hashes must have been computed (`hash_attachments=True`)."""
    fields = [
        p.sender.lower(),
        sorted(r.lower() for r in p.recipients),
        _date(p.date),
        unicodedata.normalize("NFC", " ".join(p.subject.split())),
        hashlib.sha256(p.body_bytes).hexdigest(),
        sorted(a.sha256 or f"unhashed:{a.name}:{a.size}" for a in p.attachments),
    ]
    return sha256(json.dumps(fields, ensure_ascii=False, separators=(",", ":")))


@dataclass(slots=True)
class Entry:
    workitem_id: str
    kind: IdentityKind
    value_hash: str
    fingerprint: str
    collision_id: str | None = None
    deliveries: list[tuple[str, str, str]] = field(default_factory=list)  # (mailbox, immutable ID hash, received)


@dataclass(frozen=True, slots=True)
class Registration:
    entry: Entry
    new_item: bool
    new_delivery: bool
    collision_with: tuple[str, ...]  # work items that share the Message-ID with another fingerprint


@dataclass(slots=True)
class IdentityRegistry:
    by_value: MutableMapping[str, list[Entry]] = field(default_factory=dict)

    def register(self, message_id: str | None, fp: str, mailbox: str, immutable_id_hash: str, received_at: str) -> Registration:
        norm = normalize_message_id(message_id)
        kind = IdentityKind.INTERNET_MESSAGE_ID if norm is not None else IdentityKind.FINGERPRINT
        value = sha256(norm) if norm is not None else fp
        entries = list(self.by_value.get(value, []))
        delivery = (mailbox, immutable_id_hash, received_at)
        for entry in entries:
            if entry.fingerprint == fp:
                fresh = all((d[0], d[1]) != (mailbox, immutable_id_hash) for d in entry.deliveries)
                if fresh:
                    entry.deliveries.append(delivery)
                    self.by_value[value] = entries
                return Registration(entry, False, fresh, ())
        workitem_id = str(uuid.uuid5(ITEM_NAMESPACE, f"{kind.value}|{value}|{fp}"))
        entry = Entry(workitem_id, kind, value, fp, None, [delivery])
        others = tuple(e.workitem_id for e in entries)
        if entries:
            collision = entries[0].collision_id or str(uuid.uuid5(COLLISION_NAMESPACE, value))
            for e in entries:
                e.collision_id = collision
            entry.collision_id = collision
        entries.append(entry)
        self.by_value[value] = entries
        return Registration(entry, True, True, others)


_QUOTE_PREFIX = re.compile(r"^(?:\s*>)+\s?", re.MULTILINE)


def normalize_quote(text: str) -> str:
    """The form both sides compare: no quote prefixes, NFC, case-folded, whitespace collapsed."""
    return " ".join(unicodedata.normalize("NFC", _QUOTE_PREFIX.sub("", text)).casefold().split())


@dataclass(frozen=True, slots=True)
class ForwardLink:
    workitem_id: str | None
    reason: str  # "linked", "quote_too_short", "no_known_delivery"


@dataclass(slots=True)
class KnownDeliveries:
    """Normalized new parts of messages we hold, by hash and attachment hashes, for linking forwards."""

    index: MutableMapping[str, str] = field(default_factory=dict)  # key() -> the work item; the first one stays

    @staticmethod
    def key(normalized_text: str, attachment_hashes: Iterable[str]) -> str:
        """One hash over the text's hash and the set of attachment hashes, so the key has a fixed length."""
        return sha256(sha256(normalized_text) + "|" + ",".join(sorted(set(attachment_hashes))))

    def add(self, workitem_id: str, new_part: str, attachment_hashes: Iterable[str]) -> None:
        self.index.setdefault(self.key(normalize_quote(new_part), attachment_hashes), workitem_id)

    def link(self, forwarded_text: str, attachment_hashes: Iterable[str], min_chars: int) -> ForwardLink:
        norm = normalize_quote(forwarded_text)
        if len(norm) < min_chars:
            return ForwardLink(None, "quote_too_short")
        found = self.index.get(self.key(norm, attachment_hashes))
        return ForwardLink(found, "linked") if found else ForwardLink(None, "no_known_delivery")
