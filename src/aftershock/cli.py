"""Command-line entry point: `aftershock <command>`."""

from __future__ import annotations

import argparse
import json
import sys

from aftershock import __version__
from aftershock.data import DatasetError, load_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aftershock", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    summary = sub.add_parser("summary", help="validate the dataset and print row counts")
    summary.add_argument("--dataset", help="path to the PS-04 workbook")

    serve = sub.add_parser("serve", help="run the HTTP API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)

    if args.command == "summary":
        try:
            print(json.dumps(load_dataset(args.dataset).summary(), indent=2))
        except DatasetError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run("aftershock.api:app", host=args.host, port=args.port)
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
