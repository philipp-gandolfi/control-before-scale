"""Synthetic MODEL messages for the receiving tests. Domains only from RFC 2606 (example.com, .net, .org); no real
mailbox, no recording. Shapes follow the public MIME standards and Microsoft's public header documentation."""

import datetime as dt
from email.message import EmailMessage
from email.utils import format_datetime

DESK = "ocean-import-hou01@kinward-model.example.org"
OWN_AUTH = "mx.kinward-model.example.org"
PASS = (
    f"{OWN_AUTH}; spf=pass smtp.mailfrom=kelmora.example.net; dkim=pass header.d=kelmora.example.net;"
    " dmarc=pass header.from=kelmora.example.net"
)
SENT = dt.datetime(2026, 11, 30, 14, 1, tzinfo=dt.timezone(dt.timedelta(hours=-6)))


def mail(
    text: str | None = "Hello, where is S900000010? Thanks",
    *,
    subject: str = "Status S900000010",
    sender: str = "nella@kelmora.example.net",
    reply_to: str | None = None,
    message_id: str | None = "<m-0001@kelmora.example.net>",
    in_reply_to: str | None = None,
    references: str | None = None,
    html: str | None = None,
    auth: str | None = PASS,
    antispam: str | None = "CIP:192.0.2.1;CTRY:;LANG:en;SCL:1;SRV:;IPV:NLI;SFV:NSPM;CAT:NONE;",
    headers: dict[str, str] | None = None,
    attachments: list[tuple[str, str, bytes]] | None = None,
    date: dt.datetime = SENT,
    received: str | None = None,
) -> EmailMessage:
    m = EmailMessage()
    if received:
        m["Received"] = received
    if auth:
        m["Authentication-Results"] = auth
    if antispam:
        m["X-Forefront-Antispam-Report"] = antispam
    m["From"] = f"Nella Vesper (MODEL) <{sender}>"
    m["To"] = DESK
    if reply_to:
        m["Reply-To"] = reply_to
    m["Subject"] = subject
    m["Date"] = format_datetime(date)
    if message_id:
        m["Message-ID"] = message_id
    if in_reply_to:
        m["In-Reply-To"] = in_reply_to
    if references:
        m["References"] = references
    for k, v in (headers or {}).items():
        m[k] = v
    if text is None:  # an HTML-only body (EM12 G-F01, G-F05)
        m.set_content(html or "", subtype="html")
    else:
        m.set_content(text)
        if html is not None:
            m.add_alternative(html, subtype="html")
    for name, ctype, data in attachments or []:
        maintype, subtype = ctype.split("/")
        m.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return m


def raw(**kwargs: object) -> bytes:
    return mail(**kwargs).as_bytes()  # type: ignore[arg-type]
