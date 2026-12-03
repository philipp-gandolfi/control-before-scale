"""Check the delivered file paths and SHA-256 hashes. Runs on Python 3.9 or later."""

from argparse import ArgumentParser
import hashlib
from pathlib import Path, PurePosixPath
import re
import sys


def verify(root, *, complete=False):
    root = root.resolve()
    manifest = root / "SHA256SUMS.txt"
    seen = set()
    for number, entry in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        match = re.fullmatch(r"([a-f0-9]{64})  (.+)", entry)
        if match is None:
            raise ValueError(f"Invalid manifest entry at line {number}")
        expected, relative = match.groups()
        name = PurePosixPath(relative)
        if name.is_absolute() or ".." in name.parts or "\\" in relative or relative in seen:
            raise ValueError(f"Invalid or duplicate path at line {number}")
        seen.add(relative)
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"Path is outside the delivery: {relative}")
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1 << 20), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise ValueError(f"Checksum mismatch: {relative}")
    if not seen:
        raise ValueError("The delivery manifest is empty")
    if complete:
        actual = {
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path != manifest and (path.is_file() or path.is_symlink())
        }
        extras = sorted(actual - seen)
        if extras:
            raise ValueError("Unexpected files in the fresh delivery: " + ", ".join(extras))
    return len(seen)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--complete", action="store_true", help="check for unlisted files in the fresh delivery")
    args = parser.parse_args()
    try:
        count = verify(Path(__file__).resolve().parents[1], complete=args.complete)
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    print(f"Verified {count} delivered files.")
