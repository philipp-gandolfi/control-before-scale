"""The PST inventory in two steps (Design 4.3, ENT17, EM08-80).

1. **Metadata only:** path, size, last modified and owner of every `.pst` below the configured roots. No byte of a
   file is read.
2. **A bounded hash scan that only reads:** each file's bytes once, to hash it, within a byte budget per run. No
   message is parsed and nothing but the digest is kept. A file that changed since step 1, or while it was read, gets
   no digest; one larger than what is left of the budget waits for the next run, whole; one larger than a whole run's
   budget is reported, so IT can raise the budget for it. A file Outlook holds open is `unreadable`, not an error.

A volume's identity is the file system's own ID of the file under a stable root name, not its hash: a PST that grows
is the same volume (EM07 G-M04). The device number is not part of it, because it is the host's mount, which a remount
changes (EM16 G-F53). A file ID counts only for a root whose IDs IT confirmed as persistent, such as NTFS seen from
Windows or SMB with the server's inode numbers; elsewhere, and for two files with one ID in one root, the path below
the root is the identity, and the volume says so.

Unchanged means the same size, modification time and change stamp before and after the read. Where the platform has
no change stamp, a rewrite that keeps size and time is not seen; the import plan therefore hashes the file again
before its dry run (EM16 G-F52).
"""

import datetime as dt
import hashlib
import uuid
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from emh.ports.files import FileMeta, FileSystem

VOLUME_NAMESPACE = uuid.UUID("909d0253-a90a-4f34-beea-2ea9864af03d")  # MODEL namespace for volume IDs
SUFFIXES = (".pst",)
Status = Literal["hashed", "deferred", "too_large", "changed", "missing", "unreadable"]


@dataclass(frozen=True, slots=True)
class Volume:
    volume_id: str
    identity: Literal["file_id", "path"]
    root_id: str  # the stable name of the root, such as a share's name, never a drive letter
    relative: str
    size: int
    modified: dt.datetime
    owner: str | None
    modified_ns: int = 0
    changed_ns: int = 0


@dataclass(frozen=True, slots=True)
class Digest:
    volume_id: str
    status: Status
    sha256: str | None = None
    bytes_read: int = 0


def volume_id(root_id: str, meta: FileMeta, *, persistent: bool) -> tuple[str, Literal["file_id", "path"]]:
    """The volume's ID: the root's name and the file ID where IT vouches for it, else the root's name and the path."""
    if persistent and meta.file_id > 0:
        return str(uuid.uuid5(VOLUME_NAMESPACE, f"{root_id}|{meta.file_id}")), "file_id"
    return str(uuid.uuid5(VOLUME_NAMESPACE, f"{root_id}|path|{meta.relative.casefold()}")), "path"


def metadata(files: FileSystem, roots: Mapping[str, str], *, persistent: Collection[str] = ()) -> list[Volume]:
    """Step 1: every PST below the roots, by root name in order; nothing is opened. `persistent`: the root names whose
    file IDs IT confirmed as persistent."""
    out: list[Volume] = []
    for root_id in sorted(roots):
        metas = list(files.walk(roots[root_id], SUFFIXES))
        ids = Counter(m.file_id for m in metas)
        for meta in metas:
            vid, kind = volume_id(root_id, meta, persistent=root_id in persistent and ids[meta.file_id] == 1)
            out.append(
                Volume(vid, kind, root_id, meta.relative, meta.size, meta.modified, meta.owner, meta.modified_ns, meta.changed_ns)
            )
    return out


def _same(meta: FileMeta | None, v: Volume) -> bool:
    return meta is not None and (meta.size, meta.modified, meta.modified_ns, meta.changed_ns) == (
        v.size,
        v.modified,
        v.modified_ns,
        v.changed_ns,
    )


def _one(files: FileSystem, root: str, v: Volume, chunk_bytes: int) -> Digest:
    before = files.stat(root, v.relative)
    if before is None:
        return Digest(v.volume_id, "missing")
    if not _same(before, v):
        return Digest(v.volume_id, "changed")
    h, read = hashlib.sha256(), 0
    try:
        for block in files.chunks(root, v.relative, chunk_bytes):
            read += len(block)
            if read > v.size:
                return Digest(v.volume_id, "changed", bytes_read=read)
            h.update(block)
    except OSError:
        return Digest(v.volume_id, "unreadable", bytes_read=read)
    if read != v.size or not _same(files.stat(root, v.relative), v):
        return Digest(v.volume_id, "changed", bytes_read=read)
    return Digest(v.volume_id, "hashed", h.hexdigest(), read)


def hash_scan(
    files: FileSystem, roots: Mapping[str, str], volumes: Sequence[Volume], *, budget_bytes: int, chunk_bytes: int = 1 << 20
) -> list[Digest]:
    """Step 2: hash what fits into this run's budget, in the order of the inventory."""
    if budget_bytes < 1 or chunk_bytes < 1:
        raise ValueError("a scan needs a budget and a chunk of at least one byte")
    left, out = budget_bytes, []
    for v in volumes:
        if v.size > budget_bytes:
            out.append(Digest(v.volume_id, "too_large"))
        elif v.size > left:
            out.append(Digest(v.volume_id, "deferred"))
        else:
            out.append(_one(files, roots[v.root_id], v, chunk_bytes))
            left -= out[-1].bytes_read
    return out
