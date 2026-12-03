"""Normalization before reference recognition (Design 2A.5, 2A.7; ADR-010).

The mixed Unicode profile: Python's `unicodedata` (Unicode 15.1.0 on Python 3.13) for NFKC and general
categories, and the TR39 confusables table for Unicode 18.0.0, loaded from a pinned file.
Normalization only ever *flags*: a reference that needed folding goes to the review list, it is never repaired
into a match. Message-IDs and hashes are never normalized here.

Two profiles (EM11 U6): recognition maps only characters outside ASCII through the table, because the real table
also maps ASCII, `0` to `O` and `1` or `I` to `l` (C-02); the TR39 skeleton maps everything and, case-folded, is for
comparing domains, where `kinward-0nline` and `kinward-online` must meet.
"""

import hashlib
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from emh.domain.errors import DomainError

UCD_VERSION = unicodedata.unidata_version
EXPECTED_UCD = "15.1.0"
# O5: the TR39 file the package ships, data/unicode/18.0.0/confusables.txt (Date: 2026-08-06).
CONFUSABLES_VERSION = "18.0.0"
CONFUSABLES_SHA256 = "6ed3ee967c9dfdf6677d563c9985182fbc50a2efb7d6059cd57b2e2ce18f5b92"


@dataclass(frozen=True, slots=True)
class ConfusableTable:
    """Source character -> prototype string, from a file in the TR39 `confusables.txt` format."""

    mapping: dict[str, str]
    unicode_version: str
    sha256: str

    @classmethod
    def from_lines(cls, lines: Iterable[str], unicode_version: str, sha256: str = "") -> "ConfusableTable":
        mapping: dict[str, str] = {}
        for raw in lines:
            line = raw.split("#", 1)[0].strip().lstrip("\ufeff")
            if not line:
                continue
            cols = [c.strip() for c in line.split(";")]
            if len(cols) < 2:
                raise DomainError("confusables.format", "a line needs source and target")
            try:
                source = "".join(chr(int(cp, 16)) for cp in cols[0].split())
                target = "".join(chr(int(cp, 16)) for cp in cols[1].split())
            except ValueError as exc:
                raise DomainError("confusables.format", "code points must be hexadecimal") from exc
            if len(source) != 1:
                raise DomainError("confusables.format", "a source must be one code point")
            mapping[source] = target
        return cls(mapping, unicode_version, sha256)

    @classmethod
    def from_file(cls, path: Path, expected_sha256: str, unicode_version: str) -> "ConfusableTable":
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != expected_sha256:
            raise DomainError("confusables.pin", "file does not match its pinned SHA-256")
        return cls.from_lines(data.decode("utf-8").splitlines(), unicode_version, digest)

    @classmethod
    def pinned(cls, path: Path) -> "ConfusableTable":
        """The production table: Unicode 18.0.0, refused unless its bytes match the pin (O5)."""
        return cls.from_file(path, CONFUSABLES_SHA256, CONFUSABLES_VERSION)

    def skeleton(self, text: str) -> str:
        """TR39 skeleton: NFD, map each character through the table, NFD again."""
        mapped = "".join(self.mapping.get(ch, ch) for ch in unicodedata.normalize("NFD", text))
        return unicodedata.normalize("NFD", mapped)


@dataclass(frozen=True, slots=True)
class Normalized:
    text: str
    folded: bool  # anything at all changed
    removed_invisible: bool  # a format character (Cf) was removed
    unassigned: bool  # a code point Unicode 15.1.0 leaves unassigned (Cn)
    confusable: bool  # the confusables table changed a character


def has_unassigned(text: str) -> bool:
    return any(unicodedata.category(ch) == "Cn" for ch in text)


def normalize_for_recognition(text: str, confusables: ConfusableTable | None = None) -> Normalized:
    """Fold a text for recognition only. Format characters (Cf) and unassigned code points (Cn) are dropped, so a
    reference broken by one is still found, and found as folded (EM09 G-C08)."""
    unassigned = has_unassigned(text)
    visible = "".join(ch for ch in text if unicodedata.category(ch) not in ("Cf", "Cn"))
    removed = visible != text
    nfkc = unicodedata.normalize("NFKC", visible)
    confusable = False
    result = nfkc
    if confusables is not None:
        # ASCII stays as written: the table would turn S900000417 into S9OOOOO4l7 (C-02).
        mapped = "".join(ch if ch.isascii() else confusables.mapping.get(ch, ch) for ch in nfkc)
        if mapped != nfkc:
            confusable = True
            # A target newer than Python's Unicode data is dropped like any unassigned code point, so a second pass
            # changes nothing (C-02: 53 targets of the 18.0.0 table are unassigned in 15.1.0).
            mapped = "".join(ch for ch in mapped if unicodedata.category(ch) not in ("Cf", "Cn"))
            result = unicodedata.normalize("NFKC", mapped)
    return Normalized(result, result != text, removed, unassigned, confusable)
