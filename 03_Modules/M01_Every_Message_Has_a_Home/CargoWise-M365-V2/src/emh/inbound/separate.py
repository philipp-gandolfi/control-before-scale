"""Separating the new part from quote, signature and disclaimer (Design 2A.5), in this order:

1. structural markers per language, as data (`quote-markers.yaml`): reply headers, forward and original-message
   separators, Outlook header blocks; EN, ES and FR active, DE and PT prepared and switched off
2. quote prefixes such as `>`
3. provenance: a prose line of `provenance_min_chars` or more that appears in an earlier message of the thread is
   quoted (64 by default, longer than every reference grammar); reference tokens are compared with the thread in IN4
4. signature and disclaimer blocks: after a closing line or a `--` separator, and per-language disclaimer patterns;
   a closing still counts with other punctuation or symbols after it, `Best regards.` or `Thanks!` (EM12 G-F03), and
   with a name on the same line, `Best regards, Nella Vesper` (EM13 G-F09)

A reply header wrapped over two or three lines is a reply header (EM13 G-F07). A prepared language's marker, closing
or disclaimer, a separator of a kind no active profile knows, or a structural marker in the middle of a line of the
new part (EM12 G-F01), also across a line break (EM13 G-F07), makes the message unsplittable: it goes to the review
list and never links. Inside a line, a reply header counts only with a year or a clock time in it, as every client
writes one, so prose like `the shipper wrote:` stays prose (EM13 G-F08). Subject prefixes are removed repeatedly
(`Re:`, `RE[2]:`, `Fwd:`, `AW:`, ...).
"""

import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

STRICT = ConfigDict(extra="forbid", strict=True, frozen=True)
Pattern = Annotated[str, StringConstraints(min_length=2, max_length=300)]
Prefix = Annotated[str, StringConstraints(pattern=r"^[A-ZÀ-Ý]{1,4}$")]
Word = Annotated[str, StringConstraints(min_length=1, max_length=24)]


class LanguageMarkers(BaseModel):
    model_config = STRICT
    active: bool
    reply_header: list[Pattern]
    forward_separator: list[Pattern]
    original_separator: list[Pattern]
    header_from: list[Pattern]
    header_lines: Annotated[list[Pattern], Field(min_length=3)]
    closing: list[Pattern]
    disclaimer: list[Pattern]
    subject_prefixes: list[Prefix]
    stopwords: Annotated[list[Word], Field(min_length=5)]


class Generic(BaseModel):
    model_config = STRICT
    quote_prefix: Pattern
    signature_separator: Pattern
    unknown_separator: Pattern
    subject_prefixes: list[Prefix]


class MarkerSet(BaseModel):
    model_config = STRICT
    schema_version: Literal["quote-markers.v1"]
    generic: Generic
    languages: dict[Literal["en", "es", "fr", "de", "pt"], LanguageMarkers]

    @classmethod
    def load(cls, path: Path) -> "MarkerSet":
        return cls.model_validate_json(json.dumps(yaml.safe_load(path.read_text(encoding="utf-8"))))

    def active(self) -> dict[str, LanguageMarkers]:
        return {k: v for k, v in self.languages.items() if v.active}

    def prepared(self) -> dict[str, LanguageMarkers]:
        return {k: v for k, v in self.languages.items() if not v.active}


@dataclass(frozen=True, slots=True)
class Parts:
    new: str
    quoted: str
    signature: str
    disclaimer: str
    kind: Literal["plain", "reply", "forward"]
    forwarded: str  # the forwarded body, after the forward header block (forwards only)
    unsplittable: bool
    marker_language: str | None
    inline_head: str | None = None  # the new part before a mid-line marker, when that marker alone made it unsplittable
    new_lines: tuple[int, ...] = ()  # the lines of `text.splitlines()` the new part is made of, before its outer strip


def _any(patterns: Sequence[str], line: str) -> bool:
    return any(re.search(p, line, re.IGNORECASE) for p in patterns)


_TRAILING = re.compile(r"[\W_]+$")  # punctuation and symbols after a closing


_NAME_PARTICLES = frozenset({"van", "von", "der", "den", "de", "del", "della", "da", "di", "du", "dos", "das", "le", "la", "y"})
_NAME_TOKEN = re.compile(r"\(?[^\W\d_](?:[^\W\d_]|['’.\-])*\)?,?")
_NAME_MAX = 80


def _name(tokens: Sequence[str]) -> bool:
    """One to six tokens that read as a person's name: letters only, each capitalized or a particle (EM13 G-F09)."""
    return (
        1 <= len(tokens) <= 6
        and len(" ".join(tokens)) <= _NAME_MAX
        and all(_NAME_TOKEN.fullmatch(t) and (t.lstrip("(")[0].isupper() or t in _NAME_PARTICLES) for t in tokens)
    )


def _closing(line: str, m: LanguageMarkers) -> bool:
    s = line.strip()
    bare = _TRAILING.sub("", s)
    if _any(m.closing, s) or (bool(bare) and _any(m.closing, bare)):
        return True
    tokens = bare.split()
    for k in range(1, len(tokens)):  # a closing followed by a name on the same line (EM13 G-F09)
        head = _TRAILING.sub("", " ".join(tokens[:k]))
        if head and _any(m.closing, head) and _name(tokens[k:]):
            return True
    return False


def _inline(pattern: str) -> str:
    """A line pattern that may also start inside a line, at a word boundary."""
    return r"(?<!\w)" + pattern.removeprefix("^").removesuffix("$")


_DATED = re.compile(r"(?<!\d)(?:1[89]|20)\d{2}(?!\d)|(?<!\d)\d{1,2}[:h.]\d{2}(?!\d)")  # a year or a clock time


def _marker_at(line: str, markers: MarkerSet) -> int | None:
    """Where a reply header with a date, a forward or original separator, or three header labels start inside one
    line (EM12 G-F01, EM13 G-F08); None if there is none."""
    s = line.strip()
    starts: list[int] = []
    for m in markers.languages.values():
        for p in m.reply_header:
            starts += [x.start() for x in re.finditer(_inline(p), s, re.IGNORECASE) if _DATED.search(x.group())]
        for p in (*m.forward_separator, *m.original_separator):
            starts += [x.start() for x in re.finditer(_inline(p), s, re.IGNORECASE)]
        labels = [x.start() for p in m.header_lines for x in [re.search(_inline(p), s, re.IGNORECASE)] if x]
        if len(labels) >= 3:  # as the block rule
            starts.append(min(labels))
    return min(starts) if starts else None


def _marker_inside(line: str, markers: MarkerSet) -> bool:
    return _marker_at(line, markers) is not None


def _joined(lines: Sequence[str], i: int, n: int) -> str:
    return " ".join(x.strip() for x in lines[i : i + n])


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _header_block_at(lines: Sequence[str], i: int, m: LanguageMarkers) -> bool:
    """An Outlook header block: a From line and at least two more header lines within the next four lines."""
    if not _any(m.header_from, lines[i].strip()):
        return False
    window = [x.strip() for x in lines[i + 1 : i + 5]]
    return sum(1 for x in window if _any(m.header_lines, x)) >= 2


def _wrapped_header(lines: Sequence[str], i: int, markers: MarkerSet) -> tuple[str, bool] | None:
    """A reply header wrapped over two or three lines, starting at line i: (language, prepared) (EM13 G-F07).
    A header that a later line already holds on its own is left to that line."""
    languages = [(k, m, False) for k, m in markers.active().items()] + [(k, m, True) for k, m in markers.prepared().items()]
    for n in (2, 3):
        if i + n > len(lines) or any(_any(m.reply_header, x.strip()) for x in lines[i + 1 : i + n] for _, m, _ in languages):
            continue
        joined = _joined(lines, i, n)
        for lang, m, prepared in languages:
            if _any(m.reply_header, joined):
                return lang, prepared
    return None


def _cut(lines: Sequence[str], markers: MarkerSet) -> tuple[int | None, str, str | None, bool]:
    """(first quoted line, kind, marker language, unsplittable)."""
    for i, raw in enumerate(lines):
        line = raw.strip()
        for lang, m in markers.active().items():
            if _any(m.reply_header, line) or _any(m.original_separator, line) or _header_block_at(lines, i, m):
                return i, "reply", lang, False
            if _any(m.forward_separator, line):
                return i, "forward", lang, False
        for lang, m in markers.prepared().items():
            if (
                _any(m.reply_header, line)
                or _any(m.original_separator, line)
                or _any(m.forward_separator, line)
                or _header_block_at(lines, i, m)
            ):
                return i, "reply", lang, True
        if re.search(markers.generic.unknown_separator, line):
            return i, "reply", None, True
        wrapped = _wrapped_header(lines, i, markers)
        if wrapped is not None:
            return i, "reply", wrapped[0], wrapped[1]
    return None, "plain", None, False


def _forwarded(quoted: Sequence[str], m: LanguageMarkers) -> str:
    body = list(quoted[1:])  # after the forward separator
    while body and (not body[0].strip() or _any(m.header_lines, body[0].strip())):
        body.pop(0)
    return "\n".join(body)


def split(
    text: str,
    markers: MarkerSet,
    *,
    thread_texts: Sequence[str] = (),
    provenance_min_chars: int = 64,
) -> Parts:
    lines = text.splitlines()
    cut, kind, lang, unsplittable = _cut(lines, markers)
    head = lines if cut is None else lines[:cut]
    quoted = [] if cut is None else lines[cut:]
    forwarded = _forwarded(quoted, markers.active()[lang or ""]) if kind == "forward" else ""  # a forward has an active marker
    new: list[int] = []  # line numbers, so the new part can be found again in the same text (ADR-019)
    inline_quotes: list[str] = []
    for n, line in enumerate(head):
        if re.search(markers.generic.quote_prefix, line):
            inline_quotes.append(line)
        else:
            new.append(n)
    signature: list[str] = []
    disclaimer: list[str] = []
    tail_patterns = list(markers.active().values())
    for i, n in enumerate(new):
        s = lines[n].strip()
        if any(_any(m.disclaimer, s) for m in tail_patterns):
            disclaimer = [lines[k] for k in new[i:]]
            new = new[:i]
            break
    for i, n in enumerate(new):
        line = lines[n]
        if re.search(markers.generic.signature_separator, line) or any(_closing(line, m) for m in tail_patterns):
            signature = [lines[k] for k in new[i:]]
            new = new[:i]
            break
    for lang_code, m in markers.prepared().items():  # a prepared closing or disclaimer is not ours to cut (EM12 G-F03)
        own = [line for line in head if not re.search(markers.generic.quote_prefix, line)]
        if any(_closing(line, m) or _any(m.disclaimer, line.strip()) for line in own):
            unsplittable, lang = True, lang or lang_code
            break
    folded_thread = [_fold(t) for t in thread_texts]
    kept_lines: list[int] = []
    for n in new:
        folded = _fold(lines[n])
        if len(folded) >= provenance_min_chars and any(folded in t for t in folded_thread):
            inline_quotes.append(lines[n])  # provenance: this prose came from the thread
        else:
            kept_lines.append(n)
    kept = [lines[n] for n in kept_lines]
    inline_head: str | None = None
    at = next(((i, x) for i, line in enumerate(kept) if (x := _marker_at(line, markers)) is not None), None)
    if at is not None:  # a quote or forward that starts inside a line cannot be cut safely (EM12 G-F01)
        if not unsplittable:
            inline_head = "\n".join([*kept[: at[0]], kept[at[0]].strip()[: at[1]]]).strip()
        unsplittable = True
    elif any(
        _marker_inside(_joined(kept, i, n), markers) for n in (2, 3) for i in range(len(kept) - n + 1)
    ):  # a mid-line marker wrapped over a line break (EM13 G-F07)
        unsplittable = True
    return Parts(
        new="\n".join(kept).strip(),
        quoted="\n".join(inline_quotes + quoted).strip(),
        signature="\n".join(signature).strip(),
        disclaimer="\n".join(disclaimer).strip(),
        kind="forward" if kind == "forward" else ("reply" if cut is not None or inline_quotes else "plain"),
        forwarded=forwarded.strip(),
        unsplittable=unsplittable,
        marker_language=lang,
        inline_head=inline_head,
        new_lines=tuple(kept_lines),
    )


def select(text: str, lines: Sequence[int]) -> str | None:
    """The new part again from the same text and the line numbers `split` gave (ADR-019); None when they do not fit."""
    rows = text.splitlines()
    if any(n < 0 or n >= len(rows) for n in lines):
        return None
    return "\n".join(rows[n] for n in lines).strip()


_QUOTE_PREFIXES = re.compile(r"^\s*(?:>\s*)+")


def unseen(text: str, thread_texts: Sequence[str]) -> str:
    """The lines of quoted text that no earlier message of the thread holds, without their `>` prefix: what a sender
    may have written under a quote marker of their own. The high-risk scan reads them (EM13 G-F11)."""
    folded_thread = [_fold(t) for t in thread_texts]
    out: list[str] = []
    for line in text.splitlines():
        bare = _QUOTE_PREFIXES.sub("", line).strip()
        folded = _fold(bare)
        if folded and not any(folded in t for t in folded_thread):
            out.append(bare)
    return "\n".join(out)


def clean_subject(subject: str, markers: MarkerSet) -> tuple[str, bool]:
    """Remove reply and forward prefixes repeatedly; True if a forward prefix was among them."""
    prefixes = {p for m in markers.languages.values() for p in m.subject_prefixes} | set(markers.generic.subject_prefixes)
    rx = re.compile(r"^\s*(" + "|".join(sorted(map(re.escape, prefixes), key=len, reverse=True)) + r")(?:\[\d+\])?\s*:\s*", re.I)
    forward = False
    current = subject
    for _ in range(50):
        m = rx.match(current)
        if m is None:
            break
        forward = forward or m.group(1).upper() in {"FW", "FWD", "TR", "RV", "WG", "ENC"}
        current = current[m.end() :]
    return current.strip(), forward


def detect_language(text: str, markers: MarkerSet, default: str = "en") -> str:
    """The active language with the most stopwords in the text; ties and no hits give the default."""
    words = re.findall(r"\w+", _fold(text))
    scores: Mapping[str, int] = {k: sum(1 for w in words if w in set(m.stopwords)) for k, m in markers.active().items()}
    best = max(scores.values(), default=0)
    winners = [k for k, v in scores.items() if v == best]
    return winners[0] if best > 0 and len(winners) == 1 else default
