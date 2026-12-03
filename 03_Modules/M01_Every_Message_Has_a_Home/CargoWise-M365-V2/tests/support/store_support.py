"""Values of their own for each test of the store's conformance suite, which SQL Server runs on one shared database."""

import hashlib
import uuid


def code(prefix: str = "MB") -> str:
    """A mailbox code no other test uses."""
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def wid() -> str:
    """A work item ID no other test uses."""
    return str(uuid.uuid4())


def digest(text: str | None = None) -> str:
    """A SHA-256, of the text or of a value no other test uses."""
    return hashlib.sha256((text or uuid.uuid4().hex).encode()).hexdigest()
