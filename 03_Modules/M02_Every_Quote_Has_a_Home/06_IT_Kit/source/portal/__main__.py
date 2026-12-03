"""Start the prototype customer door: API, web form and worker in one process.

    python -m portal                     # http://127.0.0.1:8000, model day 2026-11-29
    python -m portal --as-of today       # move the synthetic catalog to today's date
    python -m portal --openapi FILE      # write the API contract and stop
"""

import argparse
from datetime import date
import json
from pathlib import Path

from .api import create_app, openapi_document
from .service import QuotePortal, Settings


def as_of(value: str) -> date:
    return date.today() if value == "today" else date.fromisoformat(value)


def main() -> None:
    parser = argparse.ArgumentParser(description="Every Quote Has a Home · prototype customer door")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data", type=Path, default=Path("portal-data"),
                        help="Folder for the database, archive, mail and secret; created if missing")
    parser.add_argument("--as-of", type=as_of, default=date(2026, 11, 29),
                        help="Model day, YYYY-MM-DD or today; the synthetic catalog moves with it")
    parser.add_argument("--smtp", help="host:port of a local mail catcher; default writes .eml files")
    parser.add_argument("--allow-origin", action="append", default=[],
                        help="Website that may embed the form from another origin; repeatable")
    parser.add_argument("--openapi", type=Path, help="Write the OpenAPI contract to this file and stop")
    args = parser.parse_args()

    settings = Settings(data_dir=args.data, as_of=args.as_of, smtp=args.smtp,
                        allowed_origins=tuple(args.allow_origin))
    if args.openapi:
        with __import__("tempfile").TemporaryDirectory() as scratch:
            document = openapi_document(QuotePortal(Settings(data_dir=Path(scratch))))
        args.openapi.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    import uvicorn

    portal = QuotePortal(settings)
    print(f"Every Quote Has a Home prototype · model day {settings.as_of} · data in {settings.data_dir.resolve()}")
    print(f"Form: http://{args.host}:{args.port}/  ·  Mail: {(settings.data_dir / 'mail').resolve()}")
    uvicorn.run(create_app(portal), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
