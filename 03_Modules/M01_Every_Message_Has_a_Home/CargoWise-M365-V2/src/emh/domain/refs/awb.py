"""Air waybill numbers: a three-digit airline prefix and eight digits.

The check digit is the seven-digit serial modulo 7, so it is always 0 to 6. A random eight-digit candidate
passes with probability 1/10, a random check digit drawn from 0 to 6 with 1/7: mathematical bounds, not
measured false-link rates (EM08-65). The normalized form is `PPP-SSSSSSSC`.
"""

import re

from emh.domain.enums import CheckDigit

PATTERN = re.compile(r"(?<![0-9])([0-9]{3})[- ]?([0-9]{8})(?![0-9])")


def normalize(prefix: str, rest: str) -> str:
    return f"{prefix}-{rest}"


def check_digit(serial7: str) -> int:
    if len(serial7) != 7 or not serial7.isdigit() or not serial7.isascii():
        raise ValueError("need seven ASCII digits")
    return int(serial7) % 7


def validate(value_norm: str) -> CheckDigit:
    m = re.fullmatch(r"([0-9]{3})-([0-9]{8})", value_norm)
    if not m or not value_norm.isascii():
        return CheckDigit.FAILED
    rest = m.group(2)
    return CheckDigit.PASSED if check_digit(rest[:7]) == int(rest[7]) else CheckDigit.FAILED


def find(text: str) -> list[str]:
    return [normalize(m.group(1), m.group(2)) for m in PATTERN.finditer(text)]
