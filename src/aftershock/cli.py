"""Command-line entry point: `aftershock <command>`."""

from __future__ import annotations

import argparse
import json
import sys
import time

from aftershock import __version__
from aftershock.benchmark import load_changes, load_key, run, score, write_outputs
from aftershock.data import DatasetError, load_dataset
from aftershock.engine import analyze
from aftershock.graph import DependencyGraph
from aftershock.model import ChangeTypeError, Risk, RuleConfig, UnknownComponentError

RISK_MARK = {Risk.HIGH: "HIGH     ", Risk.DEGRADED: "DEGRADED ", Risk.UNCERTAIN: "UNCERTAIN"}


def _add_rule_flags(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("rule interpretation (docs/rules.md, open questions)")
    g.add_argument(
        "--schema-contract",
        default="Data",
        choices=["API", "Data", "Event", "Auth", "none"],
        help="contract type hit by 'Schema incompatible' (Q1; default: Data)",
    )
    g.add_argument(
        "--uncertain-above-degraded",
        action="store_true",
        help="order risks High > Uncertain > Degraded instead of High > Degraded > Uncertain (Q2)",
    )
    g.add_argument(
        "--include-root",
        action="store_true",
        help="report the changed component itself as High (Q3)",
    )


def _config(args: argparse.Namespace) -> RuleConfig:
    order = (
        (Risk.DEGRADED, Risk.UNCERTAIN, Risk.HIGH)
        if args.uncertain_above_degraded
        else (Risk.UNCERTAIN, Risk.DEGRADED, Risk.HIGH)
    )
    schema = None if args.schema_contract == "none" else args.schema_contract
    return RuleConfig(schema_contract=schema, risk_order=order, include_root=args.include_root)


def _cmd_summary(args: argparse.Namespace) -> int:
    print(json.dumps(load_dataset(args.dataset).summary(), indent=2))
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    ds = load_dataset(args.dataset)
    graph = DependencyGraph.from_dataset(ds)
    result = analyze(graph, args.component, args.change_type, _config(args))
    if args.json:
        from aftershock.benchmark import ChangeRequest, ChangeResult, to_json

        req = ChangeRequest("adhoc", args.component, args.change_type)
        print(json.dumps(to_json([ChangeResult(req, result)])[0], indent=2))
        return 0

    root = graph.components[args.component]
    print(f"Change: {root.component_id} {root.name} -> {args.change_type}")
    print(f"First-hop contracts: {', '.join(sorted(result.first_hop_contracts)) or 'none'}")
    if not result.impacts:
        print("No components exposed.")
        return 0
    print(f"{len(result.impacts)} component(s) exposed:\n")
    for imp in result.impacts:
        comp = graph.components[imp.component_id]
        kind = "root" if not imp.hops else ("direct" if imp.direct else f"{imp.hops} hops")
        print(f"  {RISK_MARK[imp.risk]}  {comp.component_id} {comp.name:<22} {kind}")
        for e in imp.path:
            print(
                f"      {e.edge_id}: {e.provider} -> {e.consumer}  "
                f"[{e.contract_type}, {e.strength}, {e.evidence} = {e.risk.value}]"
            )
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    graph = DependencyGraph.from_dataset(load_dataset(args.dataset))
    requests = load_changes(args.changes or args.dataset or "data/raw/PS04_Before_It_Breaks.xlsx")
    start = time.perf_counter()
    results = run(graph, requests, _config(args))
    elapsed_ms = (time.perf_counter() - start) * 1000
    paths = write_outputs(results, args.out)

    errors = [r for r in results if r.error]
    pairs = sum(len(r.pairs()) for r in results)
    print(f"Changes run:      {len(results)}  ({len(errors)} with input errors)")
    print(f"Exposed pairs:    {pairs}")
    print(f"Engine time:      {elapsed_ms:.1f} ms total")
    print(f"Predictions:      {paths['csv']}  |  {paths['json']}")
    for r in errors:
        print(f"  error {r.request.change_id}: {r.error}")

    if args.key:
        s = score(results, load_key(args.key))
        print(f"\nScored changes:   {len(s.per_change)}")
        print(f"Mean pair F1:     {s.pair_f1:.3f}   (component + risk must both match)")
        print(f"Mean component F1:{s.component_f1:.3f}   (component only)")
        for change_id, m in sorted(s.per_change.items()):
            if m["pairs"].f1 < 1.0:
                p = m["pairs"]
                print(f"  {change_id}: P={p.precision:.2f} R={p.recall:.2f} F1={p.f1:.2f}")
        if s.missing_predictions:
            print(f"  in key but not run: {', '.join(s.missing_predictions)}")
    return 1 if errors and args.strict else 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("aftershock.api:app", host=args.host, port=args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aftershock", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("summary", help="validate the dataset and print row counts")
    p.add_argument("--dataset", help="path to the PS-04 workbook")
    p.set_defaults(func=_cmd_summary)

    p = sub.add_parser("analyze", help="show the blast radius of one change")
    p.add_argument("component", help="component ID, e.g. S006")
    p.add_argument(
        "change_type", help="'Unavailable' or '<API|Data|Event|Auth|Schema> incompatible'"
    )
    p.add_argument("--dataset", help="path to the PS-04 workbook")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    _add_rule_flags(p)
    p.set_defaults(func=_cmd_analyze)

    p = sub.add_parser("benchmark", help="run a set of changes; optionally score against a key")
    p.add_argument("--dataset", help="workbook providing the dependency graph")
    p.add_argument("--changes", help="xlsx/csv with change_id, component_id, change_type")
    p.add_argument("--key", help="xlsx/csv answer key: change_id, component_id, risk")
    p.add_argument("--out", default="runs/benchmark", help="output directory")
    p.add_argument("--strict", action="store_true", help="exit 1 if any change has an input error")
    _add_rule_flags(p)
    p.set_defaults(func=_cmd_benchmark)

    p = sub.add_parser("serve", help="run the HTTP API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=_cmd_serve)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (DatasetError, UnknownComponentError, ChangeTypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
