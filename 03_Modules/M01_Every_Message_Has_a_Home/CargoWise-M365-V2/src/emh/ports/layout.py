"""The layout port (Design 2B.2): what the template provisioner and the drift check read from a mailbox.

Folders are known by the extended property that holds their key label (F39), never by name; master categories by
their unique name (F38). The reader never writes.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ObservedFolder:
    prop: str | None  # the key label in the extended property; None for a folder V2 did not create
    name: str
    parent: str  # "inbox", or the property of the parent folder


@dataclass(frozen=True, slots=True)
class ObservedCategory:
    name: str
    color: str


class Layout(Protocol):
    def folders(self, mailbox: str) -> Sequence[ObservedFolder]: ...

    def categories(self, mailbox: str) -> Sequence[ObservedCategory]: ...
