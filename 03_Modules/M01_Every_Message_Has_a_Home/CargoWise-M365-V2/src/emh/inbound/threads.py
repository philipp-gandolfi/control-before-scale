"""Earlier messages of a thread: what we sent and what we received, with the job a sent message was linked to
(evidence level E1) and the work item's owner.

Provenance (Design 2A.5) compares a new part with these texts. An `In-Reply-To` or `References` entry that points to a
message V2 never saw may point to the archive, out of Graph's reach (F1): such a reply never links automatically.

In memory an entry keeps its text. The SQL store keeps no text at all (Design 5.7, ADR-019): an entry holds where the
message lies, which lines of it V2 counted and the SHA-256 of that text, and `texts` reads it again from the mailbox
when a reply needs it. A text that cannot be read any more, because the message was deleted, moved out of reach,
changed or is past the byte cap, counts like a message V2 never saw: it gives no text, no parent job, no work item and
no owner, and its ID is unknown (EM19 G-F76). Entries are keyed by the SHA-256 of the normalized Message-ID, so no
Message-ID is kept in clear. An entry is written once: the first message with a Message-ID keeps it (EM19 G-F74).
"""

from collections.abc import Callable, MutableMapping, Sequence
from dataclasses import dataclass, field

from emh.inbound.identity import normalize_message_id, sha256


@dataclass(frozen=True, slots=True)
class ThreadEntry:
    text: str | None  # in memory; the SQL store keeps none and reads it again through `ThreadMemory.texts`
    job: str | None  # the job our sent message was linked to (E1), None for a received one
    workitem_id: str | None
    owner_ref: str | None
    ours: bool  # our own sent message: its whole text counts; a received one counts with its new part
    mailbox: str | None = None  # the business code of the mailbox the message lies in
    immutable_id: str | None = None  # its immutable ID there
    lines: tuple[int, ...] | None = None  # the lines of the new part (`separate.split`); None: the whole text (ours)
    text_sha256: str | None = None  # the SHA-256 of the text V2 counted, so a text read again must be the same


@dataclass(frozen=True, slots=True)
class ThreadView:
    texts: tuple[str, ...]
    parent_job: str | None
    parent_workitem_id: str | None
    owner_ref: str | None
    unknown_ids: tuple[str, ...]  # referenced, never seen: possibly in the archive


@dataclass(slots=True)
class ThreadMemory:
    entries: MutableMapping[str, ThreadEntry] = field(default_factory=dict)  # SHA-256 of the Message-ID -> entry
    texts: Callable[[ThreadEntry], str | None] | None = None  # reads a text again, for entries without one

    def add(self, message_id: str, entry: ThreadEntry) -> None:
        norm = normalize_message_id(message_id)
        if norm is not None:
            self.entries.setdefault(sha256(norm), entry)  # the first message with the ID keeps it (G-F74)

    def view(self, in_reply_to: str | None, references: Sequence[str]) -> ThreadView:
        ids: list[str] = []
        for raw in [*references, *([in_reply_to] if in_reply_to else [])]:
            norm = normalize_message_id(raw)
            if norm is not None and norm not in ids:
                ids.append(norm)
        found = {i: e for i in ids if (e := self.entries.get(sha256(i))) is not None}
        text_of = {i: e.text if e.text is not None else (self.texts(e) if self.texts else None) for i, e in found.items()}
        known = [(i, found[i]) for i in ids if text_of.get(i) is not None]  # a text out of reach is unknown (G-F76)
        unknown = tuple(i for i in ids if text_of.get(i) is None)
        parent = normalize_message_id(in_reply_to) if in_reply_to else None
        direct = found[parent] if parent is not None and text_of.get(parent) is not None else None
        ours = [e for _, e in known if e.ours and e.job is not None]
        parent_job = direct.job if direct is not None and direct.ours else (ours[-1].job if ours else None)
        anchor = direct or (known[-1][1] if known else None)
        return ThreadView(
            texts=tuple(t for i, _ in known if (t := text_of[i]) is not None),
            parent_job=parent_job,
            parent_workitem_id=anchor.workitem_id if anchor else None,
            owner_ref=anchor.owner_ref if anchor else None,
            unknown_ids=unknown,
        )
