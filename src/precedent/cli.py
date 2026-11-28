"""Command-line entry point: `precedent <command>`."""

from __future__ import annotations

import argparse
import json
import sys
import time

from precedent import __version__
from precedent.answer import ask
from precedent.benchmark import evaluate_suite, load_queries, run, synthesize_suite, write_outputs
from precedent.corpus import Corpus, UnknownRoleError
from precedent.data import DatasetError, load_dataset
from precedent.ledger import Ledger
from precedent.serialize import answer_dict


def _build(dataset: str | None) -> tuple[Corpus, Ledger]:
    corpus = Corpus.from_dataset(load_dataset(dataset))
    return corpus, Ledger(corpus)


def _cmd_summary(args: argparse.Namespace) -> int:
    print(json.dumps(load_dataset(args.dataset).summary(), indent=2))
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    corpus, ledger = _build(args.dataset)
    a = ask(args.question, corpus, ledger, args.role, args.as_of, args.project)
    if args.json:
        print(json.dumps(answer_dict(a), indent=2))
    else:
        print(a.text)
        if a.state:
            print(
                f"\n[{a.status}] confidence {a.state.confidence:.2f}: "
                f"{'; '.join(a.state.confidence_reasons)}"
            )
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    corpus, ledger = _build(args.dataset)
    queries = load_queries(args.queries or args.dataset or "data/raw/PS01_Missing_Context.xlsx")
    start = time.perf_counter()
    results = run(corpus, ledger, queries)
    ms = (time.perf_counter() - start) * 1000
    paths = write_outputs(results, args.out)
    statuses: dict[str, int] = {}
    for r in results:
        key = r.answer.status if r.answer else "error"
        statuses[key] = statuses.get(key, 0) + 1
    print(f"Queries run:   {len(results)}   {statuses}")
    print(f"Time:          {ms:.1f} ms total")
    print(f"Answers:       {paths['csv']}  |  {paths['json']}")
    for r in results:
        if r.error:
            print(f"  error {r.query.query_id}: {r.error}")
    if args.self_check:
        rep = evaluate_suite(corpus, ledger, synthesize_suite(corpus))
        print(f"\nMetadata self-check: {rep.passed}/{rep.total} ({rep.accuracy:.1%})")
        for f in rep.failures[:20]:
            print("  FAIL", f)
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("precedent.api:app", host=args.host, port=args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="precedent", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("summary", help="validate the dataset and print row counts")
    p.add_argument("--dataset")
    p.set_defaults(func=_cmd_summary)

    p = sub.add_parser("ask", help="ask a question as a given role, at a given time")
    p.add_argument("question")
    p.add_argument("--role", required=True, help="viewer role, e.g. Staff, Manager, External")
    p.add_argument("--as-of", help="ISO timestamp; default: now")
    p.add_argument("--project", help="project ID, if not named in the question")
    p.add_argument("--dataset")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_cmd_ask)

    p = sub.add_parser("benchmark", help="answer a query sheet (practice or jury)")
    p.add_argument("--queries", help="xlsx/csv with query_id, viewer_role, question, as_of")
    p.add_argument("--dataset")
    p.add_argument("--out", default="runs/benchmark")
    p.add_argument(
        "--self-check", action="store_true", help="also run the metadata-derived evaluation suite"
    )
    p.set_defaults(func=_cmd_benchmark)

    p = sub.add_parser("serve", help="run the HTTP API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=_cmd_serve)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (DatasetError, UnknownRoleError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
