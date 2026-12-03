"""Parsing a received message (Design 2A.5, 2A.6; ADR-014): MIME with `email` and `policy.default`, HTML to text
with the standard library's `html.parser`, which fetches nothing. A plain body keeps its HTML alternative beside it, and
what an HTML part hides from a reader is kept apart from what it shows (EM12 G-F02, G-F05).

Hard formats go to the review list with a reason code; nothing is unpacked or executed. Attachments are metadata:
name, size, declared type, and a SHA-256 of the bytes only when identity needs it (a missing Message-ID, a forward
to link), computed in memory within the byte cap, never parsed and never stored. Caps are counted on the bytes, not
on what the message declares. The parsed message lives in memory only; it is never written anywhere (R3).
"""

import email
import email.message
import email.parser
import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from email import policy
from email.utils import getaddresses, parseaddr
from enum import StrEnum
from html.parser import HTMLParser


class HardFormat(StrEnum):
    TNEF = "tnef"
    CALENDAR = "calendar"
    SMIME = "smime_encrypted"
    ENCRYPTED = "password_protected"
    IMAGE_ONLY = "image_only"
    BROKEN_CHARSET = "broken_charset"


SMIME_TYPES = frozenset(
    {"application/pkcs7-mime", "application/x-pkcs7-mime", "application/pkcs7-signature", "application/x-pkcs7-signature"}
)
ENCRYPTED_TYPES = frozenset({"multipart/encrypted", "application/pgp-encrypted"})
HEADER_NAMES = (
    "auto-submitted",
    "precedence",
    "list-id",
    "list-unsubscribe",
    "x-auto-response-suppress",
    "references",  # present at all, even without a bracketed ID, a message is no thread's first (EM23 G-F103)
)


@dataclass(frozen=True, slots=True)
class Caps:
    mime_bytes: int
    parts: int


@dataclass(frozen=True, slots=True)
class Attachment:
    name: str
    size: int
    declared_type: str
    sha256: str | None  # only when identity needs it (ADR-014)


@dataclass(frozen=True, slots=True)
class Parsed:
    message_id: str | None
    in_reply_to: str | None
    references: tuple[str, ...]
    sender: str  # in memory only, never stored (R3)
    reply_to: str | None
    recipients: tuple[str, ...]
    date: str
    subject: str
    content_type: str
    report_type: str | None
    dsn_failed: bool
    headers: dict[str, str]  # the closed names of HEADER_NAMES, lower case
    auth_results: tuple[str, ...]  # every Authentication-Results header, topmost first
    antispam: tuple[str, ...]  # every X-Forefront-Antispam-Report header, topmost first
    text: str
    body_bytes: bytes
    attachments: tuple[Attachment, ...]
    hard_formats: frozenset[HardFormat] = field(default_factory=frozenset)
    cap_exceeded: bool = False
    parser_defect: bool = False
    html_body: bool = False  # `text` comes from an HTML part
    alternative_text: str | None = None  # the HTML alternative of a plain body, as a reader sees it (EM12 G-F02)
    hidden_text: str = ""  # what the HTML parts hide from a reader; scanned for high risk, never linked (EM12 G-F05)
    style_hiding: bool = False  # an HTML stylesheet can hide content by selector (EM12 G-F05)


_ZERO = r"(?:0+(?:\.0*)?|\.0+)"
_ZERO_LENGTH = re.compile(_ZERO + r"(?:[a-z]{1,4}|%)?")
# A stylesheet that can hide content: V2 does not evaluate CSS selectors, so such a body never links on its own.
_CSS_HIDING = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse)|mso-hide\s*:\s*all"
    rf"|(?:opacity|font-size|max-height|max-width)\s*:\s*{_ZERO}(?:[a-z]{{1,4}}|%)?\s*(?:[;}}!]|$)",
    re.IGNORECASE,
)
VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})
P_CLOSERS = frozenset(
    {"address", "article", "aside", "blockquote", "div", "dl", "fieldset", "footer", "form", "h1", "h2", "h3", "h4",
     "h5", "h6", "header", "hr", "main", "nav", "ol", "p", "pre", "section", "table", "ul"}
)  # fmt: skip


_CSS_ESCAPE = re.compile(r"\\([0-9a-fA-F]{1,6})\s?|\\(.)", re.DOTALL)
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_BLOCK = re.compile(r"\{([^{}]*)\}")


def _code_point(hex_digits: str) -> str:
    n = int(hex_digits, 16)
    return chr(n) if 0 < n <= 0x10FFFF and not 0xD800 <= n <= 0xDFFF else "\ufffd"


def css_text(css: str) -> str:
    """CSS as a browser reads it: comments removed, escapes decoded, so `d\\isplay` is `display` (EM13 G-F12)."""
    return _CSS_ESCAPE.sub(lambda m: _code_point(m[1]) if m[1] else m[2], _CSS_COMMENT.sub("", css))


def declarations_hide(css: str) -> bool:
    """Declarations that hide an element: `display: none`, `visibility: hidden`, `mso-hide: all`, a zero opacity, font
    size, maximum height or width, or a zero height or width with the overflow hidden (EM13 G-F12)."""
    props: dict[str, str] = {}
    for declaration in css_text(css).split(";"):
        prop, _, raw = declaration.partition(":")
        props[prop.strip().lower()] = raw.lower().replace("!important", "").strip()
    if any(props.get(k) in v for k, v in (("display", {"none"}), ("visibility", {"hidden", "collapse"}), ("mso-hide", {"all"}))):
        return True
    if any(_ZERO_LENGTH.fullmatch(props.get(k, "-")) for k in ("opacity", "font-size", "max-height", "max-width")):
        return True
    clipped = props.get("overflow", "").split()[:1] in (["hidden"], ["clip"])
    return clipped and any(_ZERO_LENGTH.fullmatch(props.get(k, "-")) for k in ("height", "width"))


def stylesheet_hides(css: str) -> bool:
    """A stylesheet that can hide content by selector; V2 does not evaluate selectors (U14)."""
    text = css_text(css)
    return _CSS_HIDING.search(text) is not None or any(declarations_hide(body) for body in _CSS_BLOCK.findall(text))


def hides(attrs: Sequence[tuple[str, str | None]]) -> bool:
    """An element a reader does not see (EM12 G-F05): `hidden`, `aria-hidden="true"`, or an inline style that hides."""
    for raw_name, value in attrs:
        name = raw_name.lower()
        if name == "hidden" or (name == "aria-hidden" and (value or "").strip().lower() == "true"):
            return True
        if name == "style" and value and declarations_hide(value):
            return True
    return False


SHOWN_ATTRIBUTES = frozenset({"alt", "title", "aria-label"})  # text a reader can be shown; scanned, never linked (EM13 G-F13)


@dataclass(frozen=True, slots=True)
class HtmlText:
    text: str  # what a reader sees, one line per block or line break
    hidden: str  # text in elements the reader does not see
    style_hiding: bool  # a stylesheet that can hide content by selector


class _HtmlText(HTMLParser):
    """Text of an HTML body. Scripts, styles, templates and the head are dropped; blockquotes become `>` lines, so the
    quote separation sees them; a line break in the text stays a line (EM12 G-F01); hidden elements are kept apart
    (EM12 G-F05). Nothing is fetched (no image, no link, no stylesheet)."""

    BLOCKS = frozenset({"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table", "blockquote", "hr"})
    HIDDEN = frozenset({"script", "style", "head", "title", "template"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self.hidden: list[str] = []
        self.style_hiding = False
        self._line: list[str] = []
        self._depth = 0
        self._line_depth = 0
        self._open: list[tuple[str, str]] = []  # (tag, "" | "tag" | "attr"): what is open and whether it hides

    def _flush(self) -> None:
        text = " ".join("".join(self._line).split())
        if text:
            self.lines.append("> " * self._line_depth + text)
        self._line = []
        self._line_depth = self._depth

    def _close(self, tag: str) -> None:
        if tag == "blockquote":
            self._depth = max(0, self._depth - 1)
            self._line_depth = self._depth

    def _pop_to(self, tag: str) -> None:
        names = [t for t, _ in self._open]
        if tag not in names:
            return  # an end tag that closes nothing
        at = len(names) - 1 - names[::-1].index(tag)
        for name, _ in self._open[at:][::-1]:
            self._close(name)
        del self._open[at:]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:  # attribute values are never followed
        if tag in P_CLOSERS and self._open and self._open[-1][0] == "p":
            self._pop_to("p")  # a block start tag closes an open paragraph, as HTML parsing does
        if tag in ("li", "tr", "td", "th") and self._open and self._open[-1][0] == tag:
            self._pop_to(tag)
        if tag in self.BLOCKS:
            self._flush()
        if tag == "blockquote":
            self._depth += 1
            self._line_depth = self._depth
        self.hidden += [v for k, v in attrs if k.lower() in SHOWN_ATTRIBUTES and v]
        if tag not in VOID:
            self._open.append((tag, "tag" if tag in self.HIDDEN else "attr" if hides(attrs) else ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in self.BLOCKS:
            self._flush()
        self._pop_to(tag)

    def handle_data(self, data: str) -> None:
        kinds = {k for _, k in self._open}
        if "tag" in kinds:
            if any(t == "style" for t, _ in self._open) and stylesheet_hides(data):
                self.style_hiding = True
            return
        if "attr" in kinds:
            self.hidden.append(data)
            return
        first, *rest = data.split("\n")
        self._line.append(first)
        for segment in rest:  # a line break in the text is a line, so a `wrote:` line stays one (EM12 G-F01)
            self._flush()
            self._line.append(segment)

    def result(self) -> HtmlText:
        self._flush()
        return HtmlText("\n".join(self.lines), " ".join(" ".join(self.hidden).split()), self.style_hiding)


def html_parts(html: str) -> HtmlText:
    parser = _HtmlText()
    parser.feed(html)
    parser.close()
    return parser.result()


def html_to_text(html: str) -> str:
    return html_parts(html).text


def _all(msg: email.message.Message, name: str) -> tuple[str, ...]:
    return tuple(str(v) for v in msg.get_all(name, []))


def _first(msg: email.message.Message, name: str) -> str | None:
    value = msg.get(name)
    return None if value is None else str(value)


def _addresses(msg: email.message.Message, *names: str) -> tuple[str, ...]:
    values = [str(v) for n in names for v in msg.get_all(n, [])]
    return tuple(a.lower() for _, a in getaddresses(values) if a)


def _decoded(part: email.message.Message) -> tuple[str | None, bool]:
    """The text of a part, and whether its character set was broken."""
    try:
        content = part.get_content()  # type: ignore[attr-defined]
    except (LookupError, UnicodeDecodeError):
        return None, True
    text = content if isinstance(content, str) else None
    broken = text is not None and "�" in text
    return text, broken


def _dsn_failed(msg: email.message.Message) -> bool:
    for part in msg.walk():
        if part.get_content_type() == "message/delivery-status":
            for block in part.get_payload() or []:
                if isinstance(block, email.message.Message) and str(block.get("Action", "")).strip().lower() == "failed":
                    return True
    return False


def _formats(parts: Sequence[email.message.Message]) -> set[HardFormat]:
    found: set[HardFormat] = set()
    has_text = False
    images = 0
    for part in parts:
        ctype = part.get_content_type()
        name = (part.get_filename() or "").lower()
        if ctype == "application/ms-tnef" or name == "winmail.dat":
            found.add(HardFormat.TNEF)
        if ctype == "text/calendar" or name.endswith(".ics"):
            found.add(HardFormat.CALENDAR)
        if ctype in SMIME_TYPES or name.endswith((".p7m", ".p7s")):
            found.add(HardFormat.SMIME)
        if ctype in ENCRYPTED_TYPES or name.endswith((".pgp", ".gpg")):
            found.add(HardFormat.ENCRYPTED)
        if ctype == "multipart/signed" and "pkcs7" in str(part.get_param("protocol") or "").lower():
            found.add(HardFormat.SMIME)
        if ctype.startswith("image/") and part.get_content_disposition() in ("attachment", "inline"):
            images += 1
        if ctype in ("text/plain", "text/html") and part.get_content_disposition() != "attachment":
            text, broken = _decoded(part)
            if broken:
                found.add(HardFormat.BROKEN_CHARSET)
            if text and text.strip():
                has_text = True
    if images and not has_text:
        found.add(HardFormat.IMAGE_ONLY)
    return found


# A message past the byte cap is read no further than its headers. Its fingerprint (ADR-014) is then its sender,
# recipients, date and subject with this fixed body: the bytes read, transport headers and all, differ from one
# delivery to the next (EM19 G-F72). It reaches the review list with `cap_exceeded` in any case.
BODY_NOT_READ = b"emh:body-not-read"


def _headers_only(raw: bytes) -> Parsed:
    msg = email.parser.BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
    return Parsed(
        message_id=_first(msg, "Message-ID"),
        in_reply_to=_first(msg, "In-Reply-To"),
        references=(),
        sender=parseaddr(str(msg.get("From", "")))[1].lower(),
        reply_to=None,
        recipients=_addresses(msg, "To", "Cc"),
        date=_first(msg, "Date") or "",
        subject=_first(msg, "Subject") or "",
        content_type=msg.get_content_type(),
        report_type=None,
        dsn_failed=False,
        headers={},
        auth_results=_all(msg, "Authentication-Results"),
        antispam=_all(msg, "X-Forefront-Antispam-Report"),
        text="",
        body_bytes=BODY_NOT_READ,  # the same for every delivery of the message: no transport header in it (G-F72)
        attachments=(),
        cap_exceeded=True,
    )


def parse(raw: bytes, caps: Caps, *, hash_attachments: bool = False) -> Parsed:
    """Parse one message. Never raises for a bad message: defects become review signals. A message above the byte
    cap is not parsed past its headers: the cap is counted on the bytes, before anything else is read."""
    if len(raw) > caps.mime_bytes:
        return _headers_only(raw)
    msg = email.message_from_bytes(raw, policy=policy.default)
    parts = list(msg.walk())
    cap_exceeded = len(raw) > caps.mime_bytes or len(parts) > caps.parts
    defect = bool(msg.defects) or any(p.defects for p in parts)
    body_part = msg.get_body(preferencelist=("plain", "html"))
    html_part = msg.get_body(preferencelist=("html",))
    text = ""
    body_bytes = b""
    html_body = False
    alternative: str | None = None
    hidden: list[str] = []
    style_hiding = False
    if body_part is not None:
        decoded, _ = _decoded(body_part)
        payload = body_part.get_payload(decode=True)
        body_bytes = payload if isinstance(payload, bytes) else b""
        if decoded is not None:
            if body_part.get_content_type() == "text/html":
                html = html_parts(decoded)
                text, html_body, style_hiding = html.text, True, html.style_hiding
                hidden.append(html.hidden)
            else:
                text = decoded
    if html_part is not None and html_part is not body_part:  # a plain body with an HTML alternative (EM12 G-F02)
        decoded, _ = _decoded(html_part)
        if decoded is not None:
            html = html_parts(decoded)
            alternative, style_hiding = html.text, style_hiding or html.style_hiding
            hidden.append(html.hidden)
    attachments: list[Attachment] = []
    for part in parts:
        if part.get_content_disposition() == "attachment" or (part.get_filename() and not part.is_multipart()):
            payload = part.get_payload(decode=True)
            data = payload if isinstance(payload, bytes) else b""
            digest = hashlib.sha256(data).hexdigest() if hash_attachments and not cap_exceeded else None
            attachments.append(Attachment(part.get_filename() or "", len(data), part.get_content_type(), digest))
    report_type = None
    if msg.get_content_type() == "multipart/report":
        report_type = str(msg.get_param("report-type") or "").lower() or None
    sender = parseaddr(str(msg.get("From", "")))[1].lower()
    reply = parseaddr(str(msg.get("Reply-To", "")))[1].lower() or None
    references = tuple(re.findall(r"<[^<>\s]+>", " ".join(_all(msg, "References"))))
    return Parsed(
        message_id=_first(msg, "Message-ID"),
        in_reply_to=_first(msg, "In-Reply-To"),
        references=references,
        sender=sender,
        reply_to=reply,
        recipients=_addresses(msg, "To", "Cc"),
        date=_first(msg, "Date") or "",
        subject=_first(msg, "Subject") or "",
        content_type=msg.get_content_type(),
        report_type=report_type,
        dsn_failed=report_type == "delivery-status" and _dsn_failed(msg),
        headers={n: str(msg[n]) for n in HEADER_NAMES if msg[n] is not None},
        auth_results=_all(msg, "Authentication-Results"),
        antispam=_all(msg, "X-Forefront-Antispam-Report"),
        text=text,
        body_bytes=body_bytes,
        attachments=tuple(attachments),
        hard_formats=frozenset(_formats(parts)),
        cap_exceeded=cap_exceeded,
        parser_defect=defect,
        html_body=html_body,
        alternative_text=alternative,
        hidden_text=" ".join(h for h in hidden if h),
        style_hiding=style_hiding,
    )
