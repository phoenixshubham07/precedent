"""Entry point for ML jobs that run in a GPU container without the web stack installed.

    python3 -m precedent.ml.jobs train-parser --base-model models/hf/flan-t5-small
    python3 -m precedent.ml.jobs eval-parser  --model models/parser-flan-t5-small

Only needs PyTorch, Transformers and openpyxl, so it runs in any CUDA PyTorch image.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser(prog="precedent.ml.jobs")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train-parser")
    t.add_argument("--data", default="data/processed")
    t.add_argument("--base-model", default="google/flan-t5-small")
    t.add_argument("--out", default="models/parser-flan-t5-small")
    t.add_argument("--epochs", type=int, default=10)
    t.add_argument("--batch-size", type=int, default=16)
    t.add_argument("--lr", type=float, default=5e-4)
    e = sub.add_parser("eval-parser")
    e.add_argument("--data", default="data/processed")
    e.add_argument("--model", default="models/parser-flan-t5-small")
    e.add_argument("--split", default="test")
    args = p.parse_args()

    if args.cmd == "train-parser":
        from precedent.ml.parser_model import train

        info = train(
            Path(args.data), Path(args.out), args.base_model, args.epochs, args.batch_size, args.lr
        )
        print(json.dumps(info, indent=2))
        return

    from precedent.answer import parse_question
    from precedent.corpus import Corpus
    from precedent.data import load_dataset
    from precedent.ledger import Ledger
    from precedent.ml.parser_data import load_split
    from precedent.ml.parser_model import T5Parser, evaluate

    corpus = Corpus.from_dataset(load_dataset())
    ledger = Ledger(corpus)
    examples = load_split(Path(args.data) / f"parser_{args.split}.jsonl")
    t5 = T5Parser(args.model)

    class _Reading:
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
        hybrid_parse=lambda q, r: parse_question(q, corpus, ledger, _Reading(r)),
    )
    report["model"] = args.model
    out = Path(args.data) / f"parser_eval_{args.split}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["accuracy"], indent=2))


if __name__ == "__main__":
    main()
