"""IN4 References (Design 2A.7): recognize tokens in every part of a message, compare them with the thread, and
resolve them against the read model. The link rule itself is the domain's (`emh.domain.linking`).

A token in the new part that appears in an earlier message of the thread is quoted, whatever its length. Numbers in
a signature or disclaimer are recorded but never count. Attachment names are recorded with no evidence; V2.0 never
reads attachment contents.
"""

from collections.abc import Sequence

from emh.domain.enums import Location
from emh.domain.linking import Reference, resolve
from emh.domain.readmodel import ReadModelIndex
from emh.domain.refs.recognize import Recognizer
from emh.inbound.mime import Attachment
from emh.inbound.separate import Parts


def extract(
    parts: Parts,
    subject: str,
    *,
    attachments: Sequence[Attachment],
    recognizer: Recognizer,
    index: ReadModelIndex,
    thread_texts: Sequence[str],
    fresh_subject: bool = False,
) -> list[Reference]:
    """`fresh_subject`: the message starts a thread, so a job number in its subject is the sender's own (E2)."""
    thread = " ".join(thread_texts).upper()
    sources = [
        (Location.NEW, parts.new),
        (Location.SUBJECT, subject),
        (Location.QUOTED, parts.quoted),
        (Location.SIGNATURE, parts.signature),
        (Location.DISCLAIMER, parts.disclaimer),
        *[(Location.ATTACHMENT_NAME, a.name) for a in attachments],
    ]
    out: dict[tuple[str, str, Location], Reference] = {}
    for location, text in sources:
        if not text:
            continue
        for candidate in recognizer.recognize(text, location):
            seen = location is Location.NEW and candidate.value_norm in thread
            ref = resolve(candidate, index, seen_in_thread=seen, fresh_subject=fresh_subject and location is Location.SUBJECT)
            out.setdefault((ref.kind.value, ref.value_norm, ref.location), ref)
    return list(out.values())
