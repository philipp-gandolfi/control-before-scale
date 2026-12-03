"""A read-only file system for the PST and EWS inventories (Design 4.3, 4.4, ENT17).

The port can list, stat and read. It has no way to write, rename, move or delete, so an inventory cannot change what
it counts. Owners are the file system's account names, as IT sees them; they stay in IT's working list.

A change stamp catches what size and modification time miss, such as a modification time set back after a rewrite:
POSIX moves the change time on every change, including that one. Windows reports no such stamp here, so there
equal size and times are no proof of equal content, and the import plan hashes the file again first (EM16 G-F52).
"""

import datetime as dt
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class FileMeta:
    relative: str  # the path below the root, with `/`
    size: int
    modified: dt.datetime  # UTC
    owner: str | None  # None where the platform cannot say
    device: int  # the device as this host mounts it; never part of an identity (EM16 G-F53)
    file_id: int  # the file system's own ID of the file; 0 where the platform has none
    modified_ns: int = 0  # the modification time in nanoseconds, for an exact comparison
    changed_ns: int = 0  # the time of the last change to the file's data or metadata (POSIX ctime); 0 where none


class FileSystem(Protocol):
    def walk(self, root: str, suffixes: tuple[str, ...]) -> Iterator[FileMeta]:
        """Regular files below `root` whose suffix is one of `suffixes` (lower case), in a fixed order; links are
        never followed."""
        ...

    def stat(self, root: str, relative: str) -> FileMeta | None:
        """The file as it is now, or None if it is gone or lies outside `root`."""
        ...

    def chunks(self, root: str, relative: str, size: int) -> Iterator[bytes]:
        """The file's bytes in order, `size` at a time, opened for reading only. Raises OSError if it cannot be read."""
        ...
