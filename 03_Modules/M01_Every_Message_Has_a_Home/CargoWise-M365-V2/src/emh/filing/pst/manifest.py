"""The source listing of a PST volume, for its import plan (Design 4.3; EM03 F10).

V2 parses no PST. An IT-approved tool lists each item's folder, Internet-Message-ID and size; the listing is read
through a port that says whether it is MODEL or a confirmed tool, and every Message-ID is hashed on the way in with
the normalization of the receiving end (IN3), so a PST item and a work item compare equal and no ID is kept in clear.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Protocol

from emh.filing.pst.inventory import Volume
from emh.inbound.identity import normalize_message_id, sha256


@dataclass(frozen=True, slots=True)
class SourceItem:
    folder: str  # the folder path inside the PST, with `/`
    message_id_hash: str | None  # None for an item without a Message-ID
    size: int


@dataclass(frozen=True, slots=True)
class Manifest:
    volume_id: str
    source_sha256: str  # the digest of the inventory's second step
    items: tuple[SourceItem, ...]
    lister: str  # MODEL, or the name of the tool IT approved


class PstLister(Protocol):
    simulation: str  # MODEL or SIMULATION until IT approves a tool

    def items(self, volume: Volume) -> Iterator[tuple[str, str | None, int]]:
        """(folder, Internet-Message-ID, size) per item, read only; the ID stays in memory."""
        ...


def item(folder: str, message_id: str | None, size: int) -> SourceItem:
    normalized = normalize_message_id(message_id)
    return SourceItem(folder.strip("/"), None if normalized is None else sha256(normalized), size)


def manifest(volume: Volume, source_sha256: str, rows: Iterable[tuple[str, str | None, int]], *, lister: str) -> Manifest:
    return Manifest(volume.volume_id, source_sha256, tuple(item(f, m, s) for f, m, s in rows), lister)


def listed(lister: PstLister, volume: Volume, source_sha256: str) -> Manifest:
    return manifest(volume, source_sha256, lister.items(volume), lister=lister.simulation)
