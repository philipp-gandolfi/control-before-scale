"""Console and log file for the setup run. The log is the build record; secrets never reach it (rule S5)."""
from __future__ import annotations

import datetime as dt
import os
import re
from typing import TextIO

# A bearer token, a JWT, an OAuth code or refresh token, the device-code message and anything shaped like a
# CargoWise job number never reach the file. The setup itself never handles a job number; the last pattern
# catches one that arrives inside an error text (rule S5, CT10 finding 6).
# *Assumption:* a CW1 job number is one to three capitals and six to ten digits, such as S00012345. The
# CargoWise Specialist confirms Kinward Freight's numbering; the pattern changes here if it differs.
JOB_NUMBER = re.compile(r"\b[A-Z]{1,3}\d{6,10}\b")
_REDACT = [
    (re.compile(r"Bearer\s+[\w\-.~+/=]+"), "Bearer [redacted]"),
    (re.compile(r"eyJ[\w\-]+\.[\w\-]+\.[\w\-]+"), "[token redacted]"),
    (re.compile(r"((?:code|refresh_token|access_token|device_code|code_verifier)=)[^&\s\"']+"), r"\1[redacted]"),
    (re.compile(r"enter the code \S+"), "enter the code [redacted]"),
    (JOB_NUMBER, "[job redacted]"),
]


def redact(text: str) -> str:
    for pattern, replacement in _REDACT:
        text = pattern.sub(replacement, text)
    return text


class Out:
    def __init__(self, path: str | None) -> None:
        self.path = path
        self._file: TextIO | None = open(path, "w", encoding="utf-8") if path else None
        self.problems: list[str] = []
        self.step = "start"

    def line(self, text: str = "") -> None:
        """Console and log."""
        print(text, flush=True)
        self._write(text)

    def screen_only(self, text: str, log_as: str) -> None:
        """Sign-in instructions: on screen, never in the file."""
        print(text, flush=True)
        self._write(log_as)

    def detail(self, text: str) -> None:
        """Log only: each single action."""
        self._write("    " + text)

    def problem(self, text: str) -> None:
        self.problems.append(text)
        self.line("  ! " + text)

    def _write(self, text: str) -> None:
        if self._file:
            self._file.write(redact(text) + "\n")

    def close(self) -> None:
        if self._file:
            self._file.close()


def new_path(prefix: str, suffix: str = ".txt") -> str:
    """A fresh file name in the working folder; never overwrites."""
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path, n = f"{prefix}_{stamp}{suffix}", 2
    while os.path.exists(path):
        path = f"{prefix}_{stamp}_{n}{suffix}"
        n += 1
    return path
