"""FAKES for filing (Design 5.6): a file system in memory, a controlled-document library and a PST lister, MODEL only.

The file system behaves like `LocalFiles`: it lists by suffix in a fixed order, reads in chunks, and can be told to
refuse a read (a PST Outlook holds open) or to change a file while it is read. Nothing here touches a disk.
"""

import datetime as dt
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from emh.filing.pst.inventory import Volume
from emh.ports.docs import LibraryDocument
from emh.ports.files import FileMeta

MODEL_TIME = dt.datetime(2026, 11, 2, 9, 0, tzinfo=dt.UTC)


@dataclass(slots=True)
class _File:
    data: bytes
    modified: dt.datetime
    owner: str | None
    file_id: int
    changed: int = 1  # a POSIX change stamp: every write moves it, even one that sets the modification time back


@dataclass(slots=True)
class MemoryFiles:
    roots: dict[str, dict[str, _File]] = field(default_factory=dict)
    locked: set[tuple[str, str]] = field(default_factory=set)  # reads of these fail, like a file Outlook holds open
    on_read: dict[tuple[str, str], Callable[[], None]] = field(default_factory=dict)  # runs after the first chunk
    reads: int = 0  # chunks handed out, so a test sees that a step read nothing
    device: int = 7  # the mount as this host sees it; a remount gives another (EM16 G-F53)
    _next_id: int = 100

    def add(
        self,
        root: str,
        relative: str,
        data: bytes,
        *,
        owner: str | None = "MODEL\\john.doe",
        modified: dt.datetime = MODEL_TIME,
        file_id: int | None = None,
    ) -> None:
        self._next_id += 1
        self.roots.setdefault(root, {})[relative] = _File(data, modified, owner, self._next_id if file_id is None else file_id)

    def grow(self, root: str, relative: str, more: bytes, *, modified: dt.datetime) -> None:
        f = self.roots[root][relative]
        f.data, f.modified, f.changed = f.data + more, modified, f.changed + 1

    def rewrite(self, root: str, relative: str, data: bytes, *, stamp: bool = True) -> None:
        """Other bytes of the same length, with the modification time set back; `stamp=False` is a platform without a
        change stamp (EM16 G-F52)."""
        f = self.roots[root][relative]
        f.data, f.changed = data, f.changed + (1 if stamp else 0)

    def _meta(self, relative: str, f: _File) -> FileMeta:
        stamp = int(f.modified.timestamp()) * 10**9
        return FileMeta(relative, len(f.data), f.modified, f.owner, self.device, f.file_id, stamp, f.changed)

    def walk(self, root: str, suffixes: tuple[str, ...]) -> Iterator[FileMeta]:
        for relative in sorted(self.roots.get(root, {})):
            if any(relative.lower().endswith(s) for s in suffixes):
                yield self._meta(relative, self.roots[root][relative])

    def stat(self, root: str, relative: str) -> FileMeta | None:
        f = self.roots.get(root, {}).get(relative)
        return None if f is None else self._meta(relative, f)

    def chunks(self, root: str, relative: str, size: int) -> Iterator[bytes]:
        if (root, relative) in self.locked or relative not in self.roots.get(root, {}):
            raise OSError("the file cannot be opened for reading")
        data = self.roots[root][relative].data
        for start in range(0, len(data), size):
            self.reads += 1
            yield data[start : start + size]
            hook = self.on_read.pop((root, relative), None)
            if hook is not None:
                hook()  # a change while the file is read shows in the next stat


@dataclass(slots=True)
class FakeLibrary:
    documents: dict[str, LibraryDocument] = field(default_factory=dict)

    def find(self, key: str) -> LibraryDocument | None:
        return self.documents.get(key)


@dataclass(slots=True)
class ModelPstLister:
    """A PST's items as an approved tool would list them; MODEL rows per volume ID."""

    rows: dict[str, list[tuple[str, str | None, int]]] = field(default_factory=dict)
    simulation: str = "MODEL"

    def items(self, volume: Volume) -> Iterator[tuple[str, str | None, int]]:
        yield from self.rows.get(volume.volume_id, [])
