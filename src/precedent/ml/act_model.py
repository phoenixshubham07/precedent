"""A learned act classifier: FLAN-T5 fine-tuned on paraphrased records.

The rule classifier reads templates. On LLM paraphrases of the same records it mostly answers
"other", so a real organization's free text would fall through it. This model reads the record
(kind, status metadata and text) and returns its act and the value it states:

    source  "message | status: none | We talked about 100 accounts, but it wasn't approved."
    target  "act: alternative | value: 100 accounts"

At inference a value is kept only if it is grounded in the record's text: the model may not
introduce a value the record does not contain. The hybrid trusts the rules whenever they
recognise an act (they are exact on the patterns they know) and asks the model otherwise.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

from precedent.acts import Act, Extraction, classify
from precedent.corpus import Corpus, Record
from precedent.ml.act_data import eligible
from precedent.ml.parser_data import TEST_PROJECTS, Example
from precedent.ml.parser_model import _torch, generate, grounded

PREFIX = "classify record: "
MAX_SOURCE = 192
DEFAULT_MODEL_DIR = Path("models/acts-flan-t5-base")
VALUE_ACTS = {
    Act.DECISION,
    Act.REVISION,
    Act.PROPOSAL,
    Act.CONFIRMATION,
    Act.ALTERNATIVE,
    Act.STALE,
}


def _norm(s: str | None) -> str:
    return " ".join((s or "").casefold().split())


def source_string(record: Record, text: str | None = None) -> str:
    return f"{record.kind.value} | status: {record.status or 'none'} | {text or record.text}"


def target_string(act: str, value: str | None) -> str:
    return f"act: {act} | value: {value or 'none'}"


_TARGET = re.compile(r"^\s*act:\s*(?P<act>[a-z_]+)\s*\|\s*value:\s*(?P<value>.*?)\s*$", re.I)


def parse_target(text: str) -> tuple[str | None, str | None]:
    m = _TARGET.match(text or "")
    if not m:
        return None, None
    value = m.group("value").strip()
    return m.group("act").casefold(), None if value.casefold() in {"", "none"} else value


def to_extraction(record: Record, raw: str) -> Extraction:
    """A model output as an `Extraction`, with an invalid act read as OTHER and an
    ungrounded value dropped."""
    act_name, value = parse_target(raw)
    try:
        act = Act(act_name) if act_name else Act.OTHER
    except ValueError:
        act = Act.OTHER
    if value and not grounded(value, record.text):
        value = None
    if act not in VALUE_ACTS:
        value = None
    return Extraction(act=act, value=value, method="model")


def hybrid(rules: Extraction, model: Extraction) -> Extraction:
    """Rules when they recognise an act; the model when the rules see nothing."""
    return rules if rules.act is not Act.OTHER else model


# --- data --------------------------------------------------------------------------------


def _row(record: Record, text: str, act: str, value: str | None, tag: str) -> dict[str, Any]:
    ex = Example(
        source=source_string(record, text),
        target=target_string(act, value),
        template=tag,
        project_id=record.project_id,
        intent=act,
    )
    return ex.__dict__


def build_splits(
    corpus: Corpus,
    paraphrases: list[dict[str, Any]],
    out_dir: Path = Path("data/processed"),
    val_fraction: float = 0.15,
    seed: int = 3,
) -> dict[str, int]:
    """Write act_train / act_validation / act_test / act_test_original (JSON lines).

    - train: paraphrases of training-project records not held out for validation, plus the
      original text of every eligible training-project record;
    - validation: paraphrases of a held-out set of training-project records (by record, so a
      record's paraphrases never straddle train and validation);
    - test: paraphrases of held-out projects; test_original: their original text.
    """
    rng = random.Random(seed)
    by_act: dict[str, list[str]] = defaultdict(list)
    for rid in sorted({p["record_id"] for p in paraphrases if p["split"] == "train"}):
        by_act[next(p["act"] for p in paraphrases if p["record_id"] == rid)].append(rid)
    held: set[str] = set()
    for rids in by_act.values():
        rng.shuffle(rids)
        held.update(rids[: max(1, round(len(rids) * val_fraction))] if len(rids) > 2 else [])

    splits: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in paraphrases:
        rec = corpus.records[p["record_id"]]
        tag = f"{p['record_id']}#{p['variant']}"
        row = _row(rec, p["paraphrase"], p["act"], p["value"], tag)
        if p["split"] == "test":
            splits["act_test"].append(row)
        elif p["record_id"] in held:
            splits["act_validation"].append(row)
        else:
            splits["act_train"].append(row)
    for rec in eligible(corpus):
        gold = classify(rec)
        row = _row(rec, rec.text, gold.act.value, gold.value, rec.record_id)
        if rec.project_id in TEST_PROJECTS:
            splits["act_test_original"].append(row)
        elif rec.record_id not in held:
            splits["act_train"].append(row)
    rng.shuffle(splits["act_train"])
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in splits.items():
        with (out_dir / f"{name}.jsonl").open("w", encoding="utf-8") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    return {name: len(rows) for name, rows in sorted(splits.items())}


# --- inference ---------------------------------------------------------------------------


class ActModel:
    def __init__(self, model_dir: Path = DEFAULT_MODEL_DIR, device: str | None = None) -> None:
        torch = _torch()
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_dir).to(self.device)
        self.model.eval()

    def raw(self, sources: list[str]) -> list[str]:
        return generate(
            self.model, self.tok, sources, self.device, prefix=PREFIX, max_source=MAX_SOURCE
        )

    def classify(self, records: list[Record]) -> list[Extraction]:
        outs = self.raw([source_string(r) for r in records])
        return [to_extraction(r, o) for r, o in zip(records, outs, strict=True)]


# --- evaluation --------------------------------------------------------------------------


def evaluate(corpus: Corpus, rows: list[dict[str, Any]], model: Any | None) -> dict[str, Any]:
    """Rules, model and hybrid on `rows` (Example dicts whose template is "<record_id>[#n]").

    Act accuracy is the headline. Value accuracy is reported only where the gold value
    survived the paraphrase verbatim, since a rewritten value ("6 pm Friday") cannot match
    the canonical one whatever the classifier does.
    """
    records = []
    for r in rows:
        rec = corpus.records[r["template"].split("#")[0]]
        text = r["source"].split(" | ", 2)[2]
        records.append(replace(rec, text=text))
    gold = [parse_target(r["target"]) for r in rows]
    rules = [classify(rec) for rec in records]
    learned = model.classify(records) if model is not None else [None] * len(records)
    systems: dict[str, list[Extraction | None]] = {"rules": list(rules)}
    if model is not None:
        systems["model"] = list(learned)
        systems["hybrid"] = [hybrid(a, b) for a, b in zip(rules, learned, strict=True)]

    out: dict[str, Any] = {"examples": len(rows)}
    for name, preds in systems.items():
        acts_ok = values_ok = value_rows = 0
        per_act: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        confusion: Counter[str] = Counter()
        for (g_act, g_val), pred, rec in zip(gold, preds, records, strict=True):
            assert pred is not None
            hit = pred.act.value == g_act
            acts_ok += hit
            per_act[g_act or "?"][0] += hit
            per_act[g_act or "?"][1] += 1
            if not hit:
                confusion[f"{g_act}->{pred.act.value}"] += 1
            if g_val and g_val.casefold() in rec.text.casefold():
                value_rows += 1
                values_ok += hit and _norm(pred.value) == _norm(g_val)
        out[name] = {
            "act_accuracy": round(acts_ok / max(1, len(rows)), 4),
            "act_correct": acts_ok,
            "value_accuracy_where_kept": round(values_ok / max(1, value_rows), 4),
            "value_rows": value_rows,
            "per_act": {k: f"{a}/{b}" for k, (a, b) in sorted(per_act.items())},
            "top_errors": dict(confusion.most_common(6)),
        }
    return out


def hybrid_extractions(corpus: Corpus, model: Any) -> dict[str, Extraction]:
    """Extractions for every non-task record: the rules' reading, or the model's where the rules
    recognise nothing. Each extraction keeps its `method`, so a stored claim says which reader
    produced it. Authority is untouched: the ledger still requires an approved document for a
    decision, whatever any reader says."""
    records = [r for r in corpus.records.values() if r.kind.value != "task"]
    rules = {r.record_id: classify(r) for r in records}
    unknown = [r for r in records if rules[r.record_id].act is Act.OTHER]
    for rec, ext in zip(unknown, model.classify(unknown) if unknown else [], strict=True):
        if ext.act is not Act.OTHER:
            rules[rec.record_id] = ext
    return rules


def rewritten_corpus(
    corpus: Corpus, paraphrases: list[dict[str, Any]], split: str = "test"
) -> Corpus:
    """The corpus with every record of `split` that has a paraphrase replaced by its first
    one: the same organization, written by different people."""
    first: dict[str, str] = {}
    for p in sorted(paraphrases, key=lambda p: (p["record_id"], p["variant"])):
        if p["split"] == split:
            first.setdefault(p["record_id"], p["paraphrase"])
    records = {
        rid: replace(rec, text=first[rid]) if rid in first else rec
        for rid, rec in corpus.records.items()
    }
    return Corpus(
        records=records,
        projects=corpus.projects,
        people=corpus.people,
        policy=corpus.policy,
        project_levels=corpus.project_levels,
    )


def ledger_on_rewritten_projects(
    corpus: Corpus, paraphrases: list[dict[str, Any]], model: Any | None
) -> dict[str, Any]:
    """The metadata-derived suite, restricted to the held-out projects, answered from their
    rewritten records: by a rules-only ledger, and with the model reading what the rules miss."""
    from precedent.benchmark import evaluate_suite, synthesize_suite
    from precedent.ledger import Ledger

    rewritten = rewritten_corpus(corpus, paraphrases)
    suite = [e for e in synthesize_suite(corpus) if e.project_id in TEST_PROJECTS]
    out: dict[str, Any] = {"probes": len(suite)}
    ledgers = {"rules": Ledger(rewritten)}
    if model is not None:
        ledgers["hybrid"] = Ledger(rewritten, hybrid_extractions(rewritten, model))
    for name, ledger in ledgers.items():
        report = evaluate_suite(rewritten, ledger, suite)
        out[name] = {"passed": report.passed, "failed": len(report.failures)}
    return out
