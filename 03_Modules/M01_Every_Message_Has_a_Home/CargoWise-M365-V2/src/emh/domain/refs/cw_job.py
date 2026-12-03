"""CargoWise job numbers. The Houston format is open (W6); the MODEL format is `S9` plus eight digits.

The format is data, so W6 changes a pattern, not code. A job number has no check digit.
"""

import re
from dataclasses import dataclass

MODEL_PATTERN = r"S9[0-9]{8}"


@dataclass(frozen=True, slots=True)
class JobNumberFormat:
    pattern: str = MODEL_PATTERN

    def compiled(self) -> re.Pattern[str]:
        return re.compile(rf"(?<![A-Z0-9])({self.pattern})(?![A-Z0-9])")

    def find(self, text: str) -> list[str]:
        return [m.group(1) for m in self.compiled().finditer(text)]

    def matches(self, value: str) -> bool:
        return value.isascii() and re.fullmatch(self.pattern, value) is not None
