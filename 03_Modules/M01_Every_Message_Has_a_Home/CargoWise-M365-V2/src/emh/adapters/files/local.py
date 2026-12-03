"""The local file system, read only (Design 4.3, 4.4): `stat` and `open` in mode `rb`, nothing else.

No method writes, renames, moves or deletes, and a static test keeps every file open in this package read-only.
Links are never followed, and a path that leaves its root is refused. On a platform without file owners (Windows
before a resolver of C5) the owner is None.
"""

import datetime as dt
import sys
from collections.abc import Iterator
from pathlib import Path

from emh.ports.files import FileMeta


class LocalFiles:
    def walk(self, root: str, suffixes: tuple[str, ...]) -> Iterator[FileMeta]:
        base = Path(root)
        for path in sorted(base.rglob("*")):
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in suffixes:
                continue
            yield self._meta(base, path)

    def stat(self, root: str, relative: str) -> FileMeta | None:
        base = Path(root)
        path = base / relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(base.resolve()):
            return None
        return self._meta(base, path)

    def chunks(self, root: str, relative: str, size: int) -> Iterator[bytes]:
        if self.stat(root, relative) is None:
            raise OSError("not a file below the root")
        with (Path(root) / relative).open("rb") as handle:
            while block := handle.read(size):
                yield block

    @staticmethod
    def _meta(base: Path, path: Path) -> FileMeta:
        st = path.stat()
        try:
            owner: str | None = path.owner()
        except (NotImplementedError, KeyError, OSError):  # no owner on this platform, or an unknown account
            owner = None
        modified = dt.datetime.fromtimestamp(st.st_mtime, dt.UTC)
        changed = 0 if sys.platform == "win32" else st.st_ctime_ns  # Windows: st_ctime is the creation time
        return FileMeta(
            path.relative_to(base).as_posix(), st.st_size, modified, owner, st.st_dev, st.st_ino, st.st_mtime_ns, changed
        )
