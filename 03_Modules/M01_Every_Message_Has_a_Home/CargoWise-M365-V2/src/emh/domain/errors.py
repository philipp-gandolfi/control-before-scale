"""Domain errors carry a stable code, so callers and tests never match on message text."""


class DomainError(ValueError):
    """A rule of the domain was violated. `code` is stable; the message is for people."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
