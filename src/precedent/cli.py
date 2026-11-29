"""Command-line entry point: `precedent <command>`."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime

from precedent import __version__
from precedent.answer import ask
from precedent.backend import DATABASE_URL_ENV
from precedent.benchmark import evaluate_suite, load_queries, run, synthesize_suite, write_outputs
from precedent.corpus import Corpus, UnknownRoleError
from precedent.data import DatasetError, load_dataset, parse_timestamp
from precedent.ledger import Ledger
from precedent.serialize import answer_dict


def _build(dataset: str | None) -> tuple[Corpus, Ledger]:
    corpus = Corpus.from_dataset(load_dataset(dataset))
    return corpus, Ledger(corpus)


def _model(args: argparse.Namespace) -> object | None:
    """The fine-tuned question parser unless --no-model was given or it is unavailable."""
    if getattr(args, "no_model", False):
        return None
    from precedent import service

    return service.question_parser(wait=True)


def _cmd_summary(args: argparse.Namespace) -> int:
    print(json.dumps(load_dataset(args.dataset).summary(), indent=2))
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    corpus, ledger = _build(args.dataset)
    a = ask(args.question, corpus, ledger, args.role, args.as_of, args.project, model=_model(args))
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


def _cmd_search(args: argparse.Namespace) -> int:
    from precedent.search import search
    from precedent.serialize import search_dict

    corpus, ledger = _build(args.dataset)
    as_of = parse_timestamp(args.as_of, "as_of") if args.as_of else datetime.now()
    result = search(ledger, args.query, args.role, as_of, args.limit)
    if args.json:
        print(json.dumps(search_dict(result, corpus), indent=2))
        return 0
    for d in result.decisions:
        value = d.current.value if d.current else d.status.value
        print(f"Decision in force, {d.project_name} {d.attribute}: {value}")
    for h in result.hits:
        label = h.standing.value if h.standing else "context"
        print(f"  {h.record.record_id:<5} {label:<11} {h.record.text[:90]}")
    print(f"{result.reliable} of {len(result.hits)} hits can be relied on.")
    return 0


def _cmd_catchup(args: argparse.Namespace) -> int:
    from precedent.insights import catch_up
    from precedent.serialize import catch_up_dict

    _, ledger = _build(args.dataset)
    since = parse_timestamp(args.since, "since")
    until = parse_timestamp(args.until, "until") if args.until else datetime.now()
    cu = catch_up(ledger, args.role, since, until)
    if args.json:
        print(json.dumps(catch_up_dict(cu), indent=2))
        return 0
    window = f"{since:%Y-%m-%d %H:%M} and {until:%Y-%m-%d %H:%M}"
    print(f"Changes visible to {cu.role} between {window}:")
    for c in cu.changes:
        before = c.before.current.value if c.before.current else c.before.status.value
        after = c.after.current.value if c.after.current else c.after.status.value
        topic = f"{c.after.project_name}, {c.after.attribute}"
        print(f"- {topic}: {before} -> {after} ({c.kind.value})")
        if c.after.rationale:
            print(f"    why: {c.after.rationale}")
        if c.drift:
            names = sorted({d.author_name for d in c.drift})
            print(f"    still contradicted afterwards by: {', '.join(names)}")
    print(f"{len(cu.unchanged)} unchanged; {cu.not_visible} projects not visible to {cu.role}.")
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    corpus, ledger = _build(args.dataset)
    queries = load_queries(args.queries or args.dataset or "data/raw/PS01_Missing_Context.xlsx")
    start = time.perf_counter()
    results = run(corpus, ledger, queries, model=_model(args))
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


ADMIN_URL_ENV = "PRECEDENT_ADMIN_DATABASE_URL"
APP_PASSWORD_ENV = "PRECEDENT_APP_DB_PASSWORD"


def _require(value: str | None, what: str) -> str:
    if not value:
        raise DatasetError(f"{what} is required (flag or environment variable)")
    return value


def _cmd_db_setup(args: argparse.Namespace) -> int:
    from precedent import db

    db.setup(_require(args.admin_url, "admin URL"), _require(args.app_password, "app password"))
    print("schema, row-level security policies and app role are in place")
    return 0


def _cmd_db_ingest(args: argparse.Namespace) -> int:
    from precedent import db

    corpus, ledger = _build(args.dataset)
    if args.act_model:
        from pathlib import Path

        from precedent.ml.act_model import ActModel, hybrid_extractions

        extractions = hybrid_extractions(corpus, ActModel(Path(args.act_model)))
        ledger = Ledger(corpus, extractions)
        by_model = sum(1 for e in extractions.values() if e.method == "model")
        print(f"act model read {by_model} records the rules did not recognise")
    version = db.ingest(_require(args.admin_url, "admin URL"), corpus, ledger)
    print(f"ingested {len(corpus.records)} records, {len(ledger.claims)} claims; version {version}")
    return 0


def _cmd_db_check(args: argparse.Namespace) -> int:

    from precedent import db

    with db.connect(_require(args.url, "app URL")) as conn:
        roles = [r[0] for r in conn.execute("SELECT role FROM viewer_roles ORDER BY role")]
        print(f"{'viewer role':<14} records  claims")
        for role in [None, *roles]:
            counts = db.row_counts_as(conn, role)
            label = role or "(none set)"
            print(f"{label:<14} {counts['records']:>7}  {counts['claims']:>6}")
    return 0


def _cmd_token(args: argparse.Namespace) -> int:
    from datetime import timedelta

    from precedent import auth

    corpus, _ = _build(args.dataset)
    role = corpus.policy.role(args.role)  # only roles the policy knows
    try:
        print(auth.issue_token(role, args.subject, timedelta(minutes=args.ttl_minutes)))
    except auth.AuthError as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        return 1
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    from precedent import mcp_server

    mcp_server.main()
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("precedent.api:app", host=args.host, port=args.port)
    return 0


def _cmd_preflight(args: argparse.Namespace) -> int:
    from precedent.preflight import http_fetch, report, run

    print(f"Preflight against {args.url}")
    text, code = report(run(http_fetch(args.url), rewrite=not args.no_rewrite))
    print(text)
    return code


# --- ML pipeline -------------------------------------------------------------------------


def _cmd_ml_templates(args: argparse.Namespace) -> int:
    from precedent.ml.parser_data import TEMPLATES_PATH, generate_templates

    t = generate_templates(args.ollama_url, args.model, args.per_intent)
    TEMPLATES_PATH.parent.mkdir(parents=True, exist_ok=True)
    TEMPLATES_PATH.write_text(json.dumps(t, indent=2), encoding="utf-8")
    print(f"wrote {TEMPLATES_PATH}: " + ", ".join(f"{k} {len(v)}" for k, v in t.items()))
    return 0


def _cmd_ml_data(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.parser_data import build_dataset, load_templates, save_dataset

    corpus, ledger = _build(args.dataset)
    attrs = {p: ledger.attributes[p][0] for p in corpus.projects if ledger.attributes.get(p)}
    splits = build_dataset(corpus.projects, attrs, load_templates(), per_template=args.per_template)
    save_dataset(splits, Path(args.out))
    print(" ".join(f"{k}={len(v)}" for k, v in splits.items()))
    return 0


def _cmd_ml_train(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.parser_model import train

    info = train(Path(args.data), Path(args.out), args.base_model, args.epochs)
    print(json.dumps({k: v for k, v in info.items() if k != "history"}, indent=2))
    for h in info["history"]:
        loss, exact = h["train_loss"], h["val_exact"]
        print(f"  epoch {h['epoch']}: loss {loss:.4f}  validation exact {exact:.3f}")
    return 0


def _cmd_ml_act_data(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.act_data import generate, load_paraphrases
    from precedent.ml.act_model import build_splits

    corpus = Corpus.from_dataset(load_dataset(args.dataset))
    path = Path(args.paraphrases)
    if not args.splits_only:
        stats = generate(corpus, path, args.train_per_act, args.test_per_act, args.workers)
        print(json.dumps(stats))
    print(json.dumps(build_splits(corpus, load_paraphrases(path), Path(args.out)), indent=2))
    return 0


def _cmd_ml_train_acts(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.act_model import MAX_SOURCE, PREFIX
    from precedent.ml.parser_model import train

    info = train(
        Path(args.data),
        Path(args.out),
        args.base_model,
        args.epochs,
        train_file="act_train.jsonl",
        val_file="act_validation.jsonl",
        prefix=PREFIX,
        max_source=MAX_SOURCE,
    )
    print(json.dumps({k: v for k, v in info.items() if k != "history"}, indent=2))
    for h in info["history"]:
        loss, exact = h["train_loss"], h["val_exact"]
        print(f"  epoch {h['epoch']}: loss {loss:.4f}  validation exact {exact:.3f}")
    return 0


def _cmd_ml_eval_acts(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.act_model import ActModel, evaluate

    corpus = Corpus.from_dataset(load_dataset(args.dataset))
    model = None if args.no_model else ActModel(Path(args.model))
    report = {}
    for split in ("act_test", "act_test_original"):
        path = Path(args.data) / f"{split}.jsonl"
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        report[split] = evaluate(corpus, rows, model)
    paraphrases = Path(args.paraphrases)
    if paraphrases.exists():
        from precedent.ml.act_data import load_paraphrases
        from precedent.ml.act_model import ledger_on_rewritten_projects

        report["ledger_on_rewritten_projects"] = ledger_on_rewritten_projects(
            corpus, load_paraphrases(paraphrases), model
        )
    print(json.dumps(report, indent=2))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


def _cmd_ml_eval(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.answer import parse_question
    from precedent.ml.parser_data import load_split
    from precedent.ml.parser_model import T5Parser, evaluate

    corpus, ledger = _build(args.dataset)
    examples = load_split(Path(args.data) / f"parser_{args.split}.jsonl")
    t5 = T5Parser(args.model) if Path(args.model).is_dir() else None

    class _Reading:  # hands a batch-computed model reading to the production parser
        def __init__(self, reading: object) -> None:
            self.reading = reading

        def parse(self, question: str, projects: object, vocabulary: object) -> object:
            return self.reading

    report = evaluate(
        examples,
        corpus.projects,
        ledger.vocabulary,
        lambda q: parse_question(q, corpus, ledger),
        t5,
        hybrid_parse=lambda q, reading: parse_question(q, corpus, ledger, _Reading(reading)),
    )
    out = Path(args.data) / f"parser_eval_{args.split}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"{report['examples']} examples ({args.split}); report: {out}")
    print(f"{'system':<8} {'project':>8} {'attribute':>10} {'date':>7} {'all slots':>10}")
    for system, acc in report["accuracy"].items():
        print(
            f"{system:<8} {acc['project']:>8.1%} {acc['attribute']:>10.1%} "
            f"{acc['date']:>7.1%} {acc['all']:>10.1%}"
        )
    return 0


def _cmd_ml_eval_verifier(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.verify import Verifier
    from precedent.ml.verify_eval import evaluate

    corpus, ledger = _build(args.dataset)
    report = evaluate(corpus, ledger, Verifier(args.model))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"{'probe':<18}{'HHEM alone':>14}{'HHEM + fact lock':>20}")
    hhem, both = report["table"]["hhem_accepts"], report["table"]["combined_accepts"]
    for label in hhem:
        n = hhem[label]["n"]
        print(
            f"{label:<18}{hhem[label]['accepted']:>8}/{n:<5}"
            f"{both[label]['accepted']:>14}/{n:<5}  accepted"
        )
    print(f"\nrows: {out}")
    return 0


def _cmd_ml_eval_rewrite(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.verify import Verifier, llm_rewrite
    from precedent.ml.verify_eval import evaluate_rewrites

    corpus, ledger = _build(args.dataset)
    report = evaluate_rewrites(
        corpus,
        ledger,
        Verifier(args.verifier),
        lambda text, value: llm_rewrite(text, args.ollama_url, args.model, approved_value=value),
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    n = report["n"]
    print(f"rewrites shown (verified): {report['verified']}/{n}")
    print(f"verbatim copies:           {report['verbatim']}/{n}")
    print(
        f"seconds per rewrite:       median {report['median_seconds']}, max {report['max_seconds']}"
    )
    for r in report["rows"]:
        if not r["verified"]:
            print(f"  withheld {r['project_id']} ({r['kind']}): {r['reason']}")
    print(f"\nrows: {out}")
    return 0


def _cmd_ml_baseline(args: argparse.Namespace) -> int:
    from pathlib import Path

    from precedent.ml.baseline import build_cases, run_baseline, run_precedent, summarize

    corpus, ledger = _build(args.dataset)
    cases = build_cases(corpus, ledger)
    if args.limit:
        cases = cases[: args.limit]
    rows = run_precedent(corpus, ledger, cases)
    for variant in args.variants:
        print(f"running rag_{variant} on {len(cases)} cases ({args.model})...", flush=True)
        rows += run_baseline(corpus, ledger, cases, variant, args.ollama_url, args.model)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    table = summarize(rows)
    (out / "results.json").write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(table, indent=2), encoding="utf-8")
    kinds = ["current", "historical", "restricted"]
    print()
    print(f"{'system':<16}" + "".join(f"{k:>22}" for k in kinds))
    for system, by_kind in table.items():
        cells = []
        for k in kinds:
            c = by_kind.get(k)
            if not c:
                cells.append(f"{'-':>22}")
                continue
            cell = f"{c['correct']}/{c['n']} correct"
            if k == "restricted":
                cell += f", {c['leaked']} leaks"
            cells.append(f"{cell:>22}")
        print(f"{system:<16}" + "".join(cells))
    print()
    print(f"full results: {out / 'results.json'}")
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
    p.add_argument("--no-model", action="store_true", help="parse with rules only")
    p.set_defaults(func=_cmd_ask)

    p = sub.add_parser("search", help="keyword search, each hit labelled with its standing")
    p.add_argument("query")
    p.add_argument("--role", required=True, help="viewer role, e.g. Staff, Manager, External")
    p.add_argument("--as-of", help="ISO timestamp; default: now")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--dataset")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_cmd_search)

    p = sub.add_parser("catchup", help="what changed in visible decisions since a moment")
    p.add_argument("--since", required=True, help="ISO timestamp, e.g. 2026-08-07")
    p.add_argument("--until", help="ISO timestamp; default: now")
    p.add_argument("--role", required=True, help="viewer role, e.g. Staff, Manager, External")
    p.add_argument("--dataset")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_cmd_catchup)

    p = sub.add_parser("benchmark", help="answer a query sheet (practice or jury)")
    p.add_argument("--queries", help="xlsx/csv with query_id, viewer_role, question, as_of")
    p.add_argument("--dataset")
    p.add_argument("--out", default="runs/benchmark")
    p.add_argument(
        "--self-check", action="store_true", help="also run the metadata-derived evaluation suite"
    )
    p.add_argument("--no-model", action="store_true", help="parse with rules only")
    p.set_defaults(func=_cmd_benchmark)

    p = sub.add_parser("serve", help="run the HTTP API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=_cmd_serve)

    p = sub.add_parser("preflight", help="walk the demo script against a running server")
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--no-rewrite", action="store_true", help="skip the local-LLM rewrite step")
    p.set_defaults(func=_cmd_preflight)

    p = sub.add_parser("token", help="issue a signed role token (needs $PRECEDENT_AUTH_SECRET)")
    p.add_argument("--role", required=True)
    p.add_argument("--subject", required=True, help="who the token is for, e.g. an email")
    p.add_argument("--ttl-minutes", type=int, default=480)
    p.add_argument("--dataset")
    p.set_defaults(func=_cmd_token)

    p = sub.add_parser(
        "mcp", help="run the MCP server over stdio; role fixed by $PRECEDENT_MCP_ROLE"
    )
    p.set_defaults(func=_cmd_mcp)

    dbp = sub.add_parser("db", help="PostgreSQL: setup, ingest, check row-level security")
    dbsub = dbp.add_subparsers(dest="db_command", required=True)
    admin_help = f"admin connection URL (default: ${ADMIN_URL_ENV})"

    p = dbsub.add_parser("setup", help="create schema, policies and the read-only app role")
    p.add_argument("--admin-url", default=os.environ.get(ADMIN_URL_ENV), help=admin_help)
    p.add_argument(
        "--app-password",
        default=os.environ.get(APP_PASSWORD_ENV),
        help=f"password for the app role (default: ${APP_PASSWORD_ENV})",
    )
    p.set_defaults(func=_cmd_db_setup)

    p = dbsub.add_parser("ingest", help="classify the workbook and load it into the database")
    p.add_argument("--admin-url", default=os.environ.get(ADMIN_URL_ENV), help=admin_help)
    p.add_argument("--dataset")
    p.add_argument(
        "--act-model", help="also read records the rules do not recognise with this act model"
    )
    p.set_defaults(func=_cmd_db_ingest)

    mlp = sub.add_parser("ml", help="learned components: data, training, evaluation")
    mlsub = mlp.add_subparsers(dest="ml_command", required=True)
    p = mlsub.add_parser("templates", help="generate question templates with a local LLM")
    p.add_argument("--ollama-url", default="http://localhost:11434")
    p.add_argument("--model", default="qwen3:4b")
    p.add_argument("--per-intent", type=int, default=30)
    p.set_defaults(func=_cmd_ml_templates)
    p = mlsub.add_parser("data", help="build parser train/validation/test splits")
    p.add_argument("--dataset")
    p.add_argument("--out", default="data/processed")
    p.add_argument("--per-template", type=int, default=12)
    p.set_defaults(func=_cmd_ml_data)
    p = mlsub.add_parser("train-parser", help="fine-tune FLAN-T5 as the question parser")
    p.add_argument("--data", default="data/processed")
    p.add_argument("--out", default="models/parser-flan-t5-base")
    p.add_argument("--base-model", default="google/flan-t5-base")
    p.add_argument("--epochs", type=int, default=6)
    p.set_defaults(func=_cmd_ml_train)
    p = mlsub.add_parser("act-data", help="paraphrase records with a local LLM; act splits")
    p.add_argument("--paraphrases", default="data/processed/act_paraphrases.jsonl")
    p.add_argument("--out", default="data/processed")
    p.add_argument("--train-per-act", type=int, default=24)
    p.add_argument("--test-per-act", type=int, default=8)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--splits-only", action="store_true", help="rebuild splits, no generation")
    p.add_argument("--dataset")
    p.set_defaults(func=_cmd_ml_act_data)
    p = mlsub.add_parser("train-acts", help="fine-tune FLAN-T5 as the act classifier")
    p.add_argument("--data", default="data/processed")
    p.add_argument("--out", default="models/acts-flan-t5-base")
    p.add_argument("--base-model", default="google/flan-t5-base")
    p.add_argument("--epochs", type=int, default=6)
    p.set_defaults(func=_cmd_ml_train_acts)
    p = mlsub.add_parser("eval-acts", help="rules vs model vs hybrid on paraphrased records")
    p.add_argument("--data", default="data/processed")
    p.add_argument("--model", default="models/acts-flan-t5-base")
    p.add_argument("--out", help="write the report as JSON")
    p.add_argument("--no-model", action="store_true", help="rules only")
    p.add_argument("--paraphrases", default="data/processed/act_paraphrases.jsonl")
    p.add_argument("--dataset")
    p.set_defaults(func=_cmd_ml_eval_acts)
    p = mlsub.add_parser("eval-parser", help="compare rules, T5 and hybrid on a split")
    p.add_argument("--data", default="data/processed")
    p.add_argument("--model", default="models/parser-flan-t5-base")
    p.add_argument("--split", default="test", choices=["validation", "test"])
    p.add_argument("--dataset")
    p.set_defaults(func=_cmd_ml_eval)

    p = mlsub.add_parser(
        "eval-verifier", help="faithful vs corrupted rewrites through the verifier"
    )
    p.add_argument("--model", default="models/hf/hhem-2.1-open")
    p.add_argument("--out", default="runs/verifier/eval.json")
    p.add_argument("--dataset")
    p.set_defaults(func=_cmd_ml_eval_verifier)

    p = mlsub.add_parser(
        "eval-rewrite", help="rephrase every answered case with a local LLM and verify it"
    )
    p.add_argument("--ollama-url", default="http://localhost:11434")
    p.add_argument("--model", default="qwen3:4b")
    p.add_argument("--verifier", default="models/hf/hhem-2.1-open")
    p.add_argument("--out", default="runs/rewrite/eval.json")
    p.add_argument("--dataset")
    p.set_defaults(func=_cmd_ml_eval_rewrite)

    p = mlsub.add_parser("baseline", help="score a typical RAG pipeline against Precedent")
    p.add_argument("--dataset")
    p.add_argument("--ollama-url", default="http://localhost:11434")
    p.add_argument("--model", default="qwen3:4b")
    p.add_argument("--variants", nargs="+", default=["naive", "prompt_acl"])
    p.add_argument("--limit", type=int, default=0, help="only the first N cases")
    p.add_argument("--out", default="runs/baseline")
    p.set_defaults(func=_cmd_ml_baseline)

    p = dbsub.add_parser("check", help="show how many rows each role can see")
    p.add_argument(
        "--url",
        default=os.environ.get(DATABASE_URL_ENV),
        help=f"app connection URL (default: ${DATABASE_URL_ENV})",
    )
    p.set_defaults(func=_cmd_db_check)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (DatasetError, UnknownRoleError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
