"""python -m control_tower.kit gen | check | verify [--root FOLDER]

gen     writes BK01, BK02, the seed CSVs, the contract and the samples from the model.
check   regenerates into a temporary folder, reports every difference and checks the code
        blocks of BK02 to BK05 against the list contract. Exit 0 clean, 1 problems.
verify  checks every file of the unpacked kit against RELEASE_<version>.md: size and SHA-256.
        Exit 0 when all match, 1 otherwise. Files the record does not list are named, not failed.
"""
from __future__ import annotations

import argparse
import os
import sys

from control_tower import __version__
from control_tower.kit import check, gen, verify

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m control_tower.kit", description=(__doc__ or "").split("\n\n")[0])
    p.add_argument("command", choices=["gen", "check", "verify"])
    p.add_argument("--root", default=KIT_ROOT, help="Kit folder. Default: the folder that holds control_tower")
    args = p.parse_args(argv)
    if args.command == "gen":
        for rel in gen.generate(args.root):
            print(f"wrote {rel}")
        return 0
    if args.command == "verify":
        problems, extra, count = verify.verify(args.root)
        for line in problems:
            print(f"! {line}")
        for rel in extra:
            print(f"  not in the release record: {rel}")
        if problems:
            print(f"Result: {len(problems)} problem(s). This is not release {__version__} as shipped.")
            return 1
        print(f"Result: all {count} files match release {__version__}.")
        return 0
    problems = check.check(args.root)
    for line in problems:
        print(f"! {line}")
    print(f"Result: {len(problems)} problem(s)." if problems else "Result: kit consistent, 0 problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
