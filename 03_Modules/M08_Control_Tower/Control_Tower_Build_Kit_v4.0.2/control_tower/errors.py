"""The two ways a run stops, shared by every command of the kit."""
from __future__ import annotations


class InputProblem(Exception):
    """A file, a value or the command line is wrong. Nothing was written. Exit code 2."""


class Stop(Exception):
    """SharePoint, the sign-in or the disk refused. Fix the cause and run again. Exit code 3."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status
