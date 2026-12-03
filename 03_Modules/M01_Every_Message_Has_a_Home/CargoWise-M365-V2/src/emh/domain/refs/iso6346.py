"""ISO 6346 container numbers: owner code (3 letters), category (U, J or Z), serial (6 digits), check digit.

Letter values run from 10 and skip multiples of 11 (A=10, B=12, ..., K=21, L=23, ..., U=32, V=34, ..., Z=38).
Each of the ten characters is multiplied by 2**position; the sum modulo 11 gives the check digit, and a
remainder of 10 is written as 0. The edition and authority test vectors are still open (EM08-Q21).
"""

import re
import string

from emh.domain.enums import CheckDigit


def _letter_values() -> dict[str, int]:
    values: dict[str, int] = {}
    v = 10
    for letter in string.ascii_uppercase:
        if v % 11 == 0:
            v += 1
        values[letter] = v
        v += 1
    return values


LETTER_VALUES = _letter_values()
PATTERN = re.compile(r"(?<![A-Z0-9])([A-Z]{3}[UJZ][0-9]{7})(?![A-Z0-9])")
CATEGORIES = frozenset("UJZ")


def check_digit(first_ten: str) -> int:
    """Check digit for the first ten characters (owner, category, serial)."""
    if len(first_ten) != 10 or not first_ten[:4].isalpha() or not first_ten[4:].isdigit():
        raise ValueError("need 4 letters and 6 digits")
    total = 0
    for i, ch in enumerate(first_ten):
        value = LETTER_VALUES[ch] if ch.isalpha() else int(ch)
        total += value * (1 << i)
    return (total % 11) % 10


def validate(code: str) -> CheckDigit:
    if len(code) != 11 or not code.isascii() or not PATTERN.fullmatch(code):
        return CheckDigit.FAILED
    return CheckDigit.PASSED if check_digit(code[:10]) == int(code[10]) else CheckDigit.FAILED


def find(text: str) -> list[str]:
    return [m.group(1) for m in PATTERN.finditer(text)]
