"""A test corpus as the evaluation reads it (Design 6.6, steps 1 and 3; C6 v2).

- `load`: the JSON Lines of `corpus-message.v1`, each checked against its contract; a message that breaks it stops
  the run, so no result rests on a message the contract refuses.
- `verify_seal`: the corpus file's SHA-256 against its seal, a line `<sha256>  <file name>`. A mismatch stops the run
  before anything is read (step 1). The holdout's seal is Reviewer B's; the realism corpus's seal is in the package.
- `stream`: the messages in the order they were sent, the corpus ID breaking ties, so state builds up as it would in
  the mailbox (step 3).
- `mime`: one message as the MIME the receiving end reads. Two things come from the tenant, not from the corpus: the
  boundary that writes `Authentication-Results` (T28) puts its own name first, and an attachment has bytes. The corpus
  keeps an attachment's name, type and hash only, so its bytes are a MODEL stand-in named after it; V2 hashes them in
  memory and never compares them with the corpus's hash. Nothing in a message's `expected` reaches its MIME.
- `dsn`: a delivery report keeps its form (EM23 G-F96). A message whose `content_type` names
  `report-type=delivery-status` becomes `multipart/report` with a `message/delivery-status` part; its Action is `failed`
  for the first enhanced status in the body of class 5, `delayed` for class 4. The policy reads the same fact.
"""

import datetime as dt
import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from email.message import EmailMessage, Message
from email.utils import format_datetime, formataddr
from pathlib import Path
from typing import Any

from emh import contracts

STATUS = re.compile(r"(?<![\d.])([245])\.\d{1,3}\.\d{1,3}(?!\d|\.\d)")


def dsn(message: Mapping[str, Any]) -> str | None:
    """`failed` or `delayed` for a delivery report, by the first enhanced status code in its body; None otherwise."""
    content_type = str((message.get("headers") or {}).get("content_type") or "")
    if "report-type=delivery-status" not in "".join(content_type.lower().split()).replace('"', ""):  # quoted too (G-F109)
        return None
    code = _status(message)
    if code is None:
        return None
    return "failed" if code.startswith("5") else "delayed"


def _status(message: Mapping[str, Any]) -> str | None:
    """The code the report is about: its first failure, else its first delay; a relay's 2.x.x before it is no status
    (EM24 G-F109)."""
    codes = [m.group(0) for m in STATUS.finditer(str(message.get("body_text") or message.get("body_html") or ""))]
    return next((c for c in codes if c.startswith("5")), None) or next((c for c in codes if c.startswith("4")), None)


class CorpusError(ValueError):
    """A corpus that breaks its seal or its contract; nothing is measured from it."""


def verify_seal(corpus: Path, seal: Path) -> str:
    """The corpus's SHA-256 when it matches the seal's line for the file; anything else is a `CorpusError`."""
    digest = hashlib.sha256(corpus.read_bytes()).hexdigest()
    lines = [line.split() for line in seal.read_text(encoding="utf-8").splitlines() if line.strip()]
    sealed = {name: value for value, name in (pair for pair in lines if len(pair) == 2)}
    if sealed.get(corpus.name) != digest:
        raise CorpusError(f"{corpus.name} does not match its seal")
    return digest


def load(corpus: Path) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for number, line in enumerate(corpus.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        message = json.loads(line)
        errors = contracts.check("corpus-message.v1", message)
        if errors:
            raise CorpusError(f"line {number} breaks corpus-message.v1: {errors[0]}")
        messages.append(message)
    return messages


def sent(message: Mapping[str, Any]) -> dt.datetime:
    return dt.datetime.fromisoformat(str(message["headers"]["date"])).astimezone(dt.UTC)


def stream(messages: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return sorted(messages, key=lambda m: (sent(m), str(m["id"])))


def _people(entries: Sequence[Mapping[str, Any]]) -> str:
    return ", ".join(formataddr((str(e.get("name") or ""), str(e["address"]))) for e in entries)


def _report(m: EmailMessage, message: Mapping[str, Any], action: str, code: str) -> None:
    """The delivery report as RFC 3464 has it: a human part and a `message/delivery-status` part per recipient."""
    m.set_content(str(message.get("body_text") or message.get("body_html") or ""))
    m.make_mixed()
    m.set_type("multipart/report")
    m.set_param("report-type", "delivery-status")
    per_message, recipient = Message(), Message()
    per_message["Reporting-MTA"] = "dns; mx.kinward-model.example.org"
    to = (message.get("headers") or {}).get("to") or []
    recipient["Final-Recipient"] = f"rfc822; {to[0]['address'] if to else 'unknown@example.net'}"  # an empty list is valid
    recipient["Action"] = action
    recipient["Status"] = code
    part = EmailMessage()
    part.set_type("message/delivery-status")
    part.set_payload([per_message, recipient])
    m.attach(part)


def mime(message: Mapping[str, Any], *, authserv_id: str) -> bytes:
    h = message["headers"]
    m = EmailMessage()
    if h.get("authentication_results"):
        m["Authentication-Results"] = f"{authserv_id}; {h['authentication_results']}"
    m["From"] = _people([h["from"]])
    m["To"] = _people(h["to"])
    if h.get("cc"):
        m["Cc"] = _people(h["cc"])
    m["Subject"] = str(h["subject"])
    m["Date"] = format_datetime(dt.datetime.fromisoformat(str(h["date"])))
    m["Message-ID"] = str(h["message_id"])
    if h.get("in_reply_to"):
        m["In-Reply-To"] = str(h["in_reply_to"])
    if h.get("references"):
        m["References"] = " ".join(h["references"])
    for header, key in (
        ("Auto-Submitted", "auto_submitted"),
        ("Precedence", "precedence"),
        ("List-Unsubscribe", "list_unsubscribe"),
    ):
        if h.get(key):
            m[header] = str(h[key])
    text, html = message.get("body_text"), message.get("body_html")
    report = dsn(message)
    if report is not None:
        _report(m, message, report, str(_status(message)))
        return m.as_bytes()
    if text is None:
        m.set_content(str(html or ""), subtype="html")
    else:
        m.set_content(str(text))
        if html is not None:
            m.add_alternative(str(html), subtype="html")
    for a in message.get("attachments") or []:
        maintype, _, subtype = str(a["content_type"]).partition("/")
        stand_in = f"MODEL attachment {a['name']} {a.get('sha256') or ''}".encode()
        m.add_attachment(stand_in, maintype=maintype, subtype=subtype or "octet-stream", filename=str(a["name"]))
    return m.as_bytes()
