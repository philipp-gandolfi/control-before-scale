"""Offline acceptance and booking model for Every Quote Has a Home."""
import sys

if sys.version_info < (3, 11):
    raise SystemExit(
        "Every Quote Has a Home needs Python 3.11 or later; this is Python "
        + ".".join(map(str, sys.version_info[:3])) + "."
    )
