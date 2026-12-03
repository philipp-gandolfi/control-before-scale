"""C1 model of the Kinward Freight quotation project."""
import sys

if sys.version_info < (3, 11):
    raise SystemExit(
        "Every Quote Has a Home needs Python 3.11 or later; this is Python "
        + ".".join(map(str, sys.version_info[:3])) + "."
    )
