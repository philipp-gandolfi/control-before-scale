"""C6 outbox: every message is queued once and sent at most once.

A message is queued in the same transaction as the event that causes it. A
quote email is queued only after C2 has confirmed the archive and released
the edition. The worker marks a message SENDING before it hands it to the
mail system and SENT afterwards. If the process stops in between, nobody can
know whether the email left, so the message moves to SEND_UNKNOWN for a
person to check. It is never sent a second time on its own.
"""

from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.utils import format_datetime
from hashlib import sha256
from pathlib import Path
import smtplib
import sqlite3
from typing import Callable, Protocol

from .folder_archive import write_atomic
from .store import PortalStore


class MailNotSent(RuntimeError):
    """The sink knows for certain that nothing left, so the message may wait for a retry."""


@dataclass(frozen=True)
class Message:
    key: str
    kind: str
    recipient: str
    subject: str
    body: str
    reference: str | None = None
    organization: str | None = None
    business_area: str | None = None


@dataclass(frozen=True)
class Attachment:
    filename: str
    content: bytes


class Sink(Protocol):
    def send(self, message: EmailMessage, key: str) -> None: ...


def message_id(key: str) -> str:
    return f"<{sha256(key.encode('utf-8')).hexdigest()[:32]}@every-quote.model>"


def enqueue(db: sqlite3.Connection, message: Message, now: datetime) -> bool:
    inserted = db.execute(
        """
        INSERT OR IGNORE INTO portal_outbox (id, kind, recipient, subject, body, reference, organization,
            business_area, created_at, state, message_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
        """,
        (message.key, message.kind, message.recipient, message.subject, message.body, message.reference,
         message.organization, message.business_area, now.isoformat(), message_id(message.key)),
    )
    return inserted.rowcount == 1


class FileSink:
    """Writes each email as an .eml file, one file per message key."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)

    def send(self, message: EmailMessage, key: str) -> None:
        name = "".join(char if char.isalnum() or char in "-_" else "_" for char in key)
        write_atomic(self.folder / f"{name}.eml", bytes(message))


class SmtpSink:
    """Plain SMTP for a local mail catcher in the prototype. Production uses Microsoft Graph."""

    def __init__(self, host: str, port: int, timeout: float = 10):
        self.host, self.port, self.timeout = host, port, timeout

    def send(self, message: EmailMessage, key: str) -> None:
        try:
            connection = smtplib.SMTP(self.host, self.port, timeout=self.timeout)
        except OSError as exc:
            raise MailNotSent(f"Mail server not reachable: {exc}") from exc
        with connection:
            connection.send_message(message)


class Outbox:
    def __init__(
        self, store: PortalStore, sink: Sink, sender: str, clock: Callable[[], datetime],
        attachment: Callable[[sqlite3.Row], Attachment | None],
    ):
        self.store, self.sink, self.sender, self.clock = store, sink, sender, clock
        self.attachment = attachment

    def recover(self) -> int:
        """After a restart, a message caught between SENDING and SENT needs a person."""
        with self.store.transaction() as db:
            return db.execute("UPDATE portal_outbox SET state = 'SEND_UNKNOWN' WHERE state = 'SENDING'").rowcount

    def state(self, key: str) -> str | None:
        with self.store.transaction() as db:
            row = db.execute("SELECT state FROM portal_outbox WHERE id = ?", (key,)).fetchone()
        return None if row is None else row["state"]

    def deliver(self, limit: int = 20) -> int:
        now = self.clock()
        with self.store.transaction() as db:
            rows = db.execute(
                "SELECT * FROM portal_outbox WHERE state = 'PENDING' ORDER BY created_at, id LIMIT ?", (limit,),
            ).fetchall()
            for row in rows:
                db.execute("UPDATE portal_outbox SET state = 'SENDING', claimed_at = ? WHERE id = ?",
                           (now.isoformat(), row["id"]))
        sent = 0
        for row in rows:
            outcome = self._send(row)
            with self.store.transaction() as db:
                db.execute(
                    "UPDATE portal_outbox SET state = ?, sent_at = ? WHERE id = ? AND state = 'SENDING'",
                    (outcome, self.clock().isoformat() if outcome == "SENT" else None, row["id"]),
                )
            sent += outcome == "SENT"
        return sent

    def _send(self, row: sqlite3.Row) -> str:
        email = EmailMessage()
        email["From"] = self.sender
        email["To"] = row["recipient"]
        email["Subject"] = row["subject"]
        email["Date"] = format_datetime(self.clock())
        email["Message-ID"] = row["message_id"]
        email.set_content(row["body"])
        if row["kind"] == "QUOTE":
            attachment = self.attachment(row)
            if attachment is None:
                return "HELD"
            email.add_attachment(attachment.content, maintype="application", subtype="pdf",
                                 filename=attachment.filename)
        try:
            self.sink.send(email, row["id"])
        except MailNotSent:
            return "PENDING"
        except Exception:  # noqa: BLE001 - any other failure leaves the outcome unknown
            return "SEND_UNKNOWN"
        return "SENT"
