"""Fine-tuned FLAN-T5 question parser: training, inference, and evaluation against the
rule-based parser.

The model only turns a question into a structured query. Its output is validated against
the known project names and attribute vocabulary before use; anything invalid falls back
to the rule parser. The ledger still decides the answer.
"""

from __future__ import annotations

import difflib
import json
import random
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from precedent.ml.parser_data import Example, load_split, parse_target

BASE_MODEL = "google/flan-t5-base"
DEFAULT_MODEL_DIR = Path("models/parser-flan-t5-base")
PREFIX = "parse question: "
MAX_SOURCE, MAX_TARGET = 96, 48


def _torch():
    import torch

    return torch


# --- training ----------------------------------------------------------------------------


def train(
    data_dir: Path = Path("data/processed"),
    out_dir: Path = DEFAULT_MODEL_DIR,
    base_model: str = BASE_MODEL,
    epochs: int = 6,
    batch_size: int = 16,
    lr: float = 3e-4,
    seed: int = 42,
    train_file: str = "parser_train.jsonl",
    val_file: str = "parser_validation.jsonl",
    prefix: str = PREFIX,
    max_source: int = 0,
) -> dict[str, Any]:
    """Fine-tune a seq2seq model on `Example` rows (source -> target) and keep the checkpoint
    with the best exact match on the validation split. Shared by the question parser and the
    act classifier; `prefix` and `max_source` select the task."""
    max_source = max_source or MAX_SOURCE
    torch = _torch()
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    random.seed(seed)
    torch.manual_seed(seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForSeq2SeqLM.from_pretrained(base_model).to(device)

    train_rows = load_split(data_dir / train_file)
    val_rows = load_split(data_dir / val_file)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = epochs * ((len(train_rows) + batch_size - 1) // batch_size)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: max(0.0, 1 - s / steps))
    use_bf16 = device == "cuda" and torch.cuda.is_bf16_supported()

    history, best = [], -1.0
    start = time.time()
    for epoch in range(1, epochs + 1):
        model.train()
        random.shuffle(train_rows)
        total = 0.0
        for i in range(0, len(train_rows), batch_size):
            batch = train_rows[i : i + batch_size]
            enc = tok(
                [prefix + b.source for b in batch],
                max_length=max_source,
                truncation=True,
                padding=True,
                return_tensors="pt",
            ).to(device)
            labels = tok(
                [b.target for b in batch],
                max_length=MAX_TARGET,
                truncation=True,
                padding=True,
                return_tensors="pt",
            ).input_ids.to(device)
            labels[labels == tok.pad_token_id] = -100
            with torch.autocast(device_type=device, dtype=torch.bfloat16, enabled=use_bf16):
                loss = model(**enc, labels=labels).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            total += loss.item() * len(batch)
        preds = generate(
            model, tok, [r.source for r in val_rows], device, prefix=prefix, max_source=max_source
        )
        exact = sum(p == r.target for p, r in zip(preds, val_rows, strict=True)) / len(val_rows)
        history.append({"epoch": epoch, "train_loss": total / len(train_rows), "val_exact": exact})
        if exact > best:
            best = exact
            out_dir.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(out_dir)
            tok.save_pretrained(out_dir)
    info = {
        "base_model": base_model,
        "device": torch.cuda.get_device_name(0) if device == "cuda" else "cpu",
        "epochs": epochs,
        "batch_size": batch_size,
        "lr": lr,
        "train_examples": len(train_rows),
        "validation_examples": len(val_rows),
        "best_val_exact": best,
        "seconds": round(time.time() - start, 1),
        "history": history,
        "trained_at": datetime.now().isoformat(timespec="seconds"),
    }
    (out_dir / "training_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def generate(
    model: Any,
    tok: Any,
    questions: list[str],
    device: str,
    batch_size: int = 64,
    prefix: str = PREFIX,
    max_source: int = 0,
) -> list[str]:
    torch = _torch()
    model.eval()
    out: list[str] = []
    with torch.no_grad():
        for i in range(0, len(questions), batch_size):
            enc = tok(
                [prefix + q for q in questions[i : i + batch_size]],
                max_length=max_source or MAX_SOURCE,
                truncation=True,
                padding=True,
                return_tensors="pt",
            ).to(device)
            ids = model.generate(**enc, max_new_tokens=MAX_TARGET, num_beams=1)
            out.extend(tok.batch_decode(ids, skip_special_tokens=True))
    return out


# --- inference ---------------------------------------------------------------------------

_PROJECT_ID = re.compile(r"^p\d{3,}$", re.IGNORECASE)


def resolve_project(span: str | None, projects: dict[str, str], notes: list[str]) -> str | None:
    """Map the project name as the model read it to a real project, deterministically:
    project ID, exact name, a known name inside the span, a unique first word, then fuzzy
    matching for typos. Returns None when nothing matches with confidence."""
    if not span:
        return None
    text = span.strip().strip("'\".,?!").casefold()
    if text.endswith("'s"):
        text = text[:-2]
    if _PROJECT_ID.match(text.rstrip("s")):  # "P017" and the possessive "P017s"
        pid = text.rstrip("s").upper()
        return pid if pid in projects else None
    by_name = {name.casefold(): pid for pid, name in projects.items()}
    if text in by_name:
        return by_name[text]
    inside = [n for n in by_name if n in text]
    if inside:
        return by_name[max(inside, key=len)]
    by_first: dict[str, list[str]] = {}
    for n, pid in by_name.items():
        by_first.setdefault(n.split()[0], []).append(pid)
    head = text.split()[0] if text.split() else text
    for candidate in (head, head.rstrip("s")):
        if len(by_first.get(candidate, [])) == 1:
            notes.append(f"'{span}' read as {projects[by_first[candidate][0]]}")
            return by_first[candidate][0]
    close = difflib.get_close_matches(text, list(by_name), n=1, cutoff=0.8)
    if close:
        notes.append(f"'{span}' matched to {projects[by_name[close[0]]]}")
        return by_name[close[0]]
    heads = [
        h
        for h in difflib.get_close_matches(head, list(by_first), n=1, cutoff=0.8)
        if len(by_first[h]) == 1
    ]
    if heads:
        notes.append(f"'{span}' matched to {projects[by_first[heads[0]][0]]}")
        return by_first[heads[0]][0]
    return None


def grounded(span: str, question: str, cutoff: float = 0.8) -> bool:
    """True if `span` occurs in `question`, exactly or as a near match of the same length
    (the model may normalise case or fix a typo, but must not invent a name)."""
    s, q = span.casefold().strip(), question.casefold()
    if s in q:
        return True
    words = re.findall(r"[a-z0-9']+", q)
    n = max(1, len(s.split()))
    windows = {" ".join(words[i : i + n]) for i in range(max(1, len(words) - n + 1))}
    return bool(difflib.get_close_matches(s, list(windows), n=1, cutoff=cutoff))


@dataclass
class ParseResult:
    project_id: str | None
    attribute: str | None
    as_of: datetime | None
    intent: str | None
    raw: str = ""
    valid: bool = False
    notes: list[str] = field(default_factory=list)


class T5Parser:
    """Loads a fine-tuned parser and validates its output against the known vocabulary."""

    def __init__(
        self, model_dir: Path | str = DEFAULT_MODEL_DIR, device: str | None = None
    ) -> None:
        torch = _torch()
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(str(model_dir))
        self.model = AutoModelForSeq2SeqLM.from_pretrained(str(model_dir)).to(self.device)
        self.model.eval()

    def raw(self, questions: list[str]) -> list[str]:
        return generate(self.model, self.tok, questions, self.device)

    @staticmethod
    def validate(
        raw: str, projects: dict[str, str], vocabulary: list[str], question: str | None = None
    ) -> ParseResult:
        slots = parse_target(raw)
        notes: list[str] = []
        span = slots["project"]
        if span and question is not None and not grounded(span, question):
            # An extractor must extract: keep only the words of the name that really are in
            # the question ("tidal fallback policy" -> "tidal"); drop the rest as invented.
            asked = set(re.findall(r"[a-z0-9]+", question.casefold()))
            kept = " ".join(w for w in span.split() if w.casefold().strip("'s") in asked)
            notes.append(f"model named '{span}'; kept only '{kept}', which is in the question")
            span = kept or None
        pid = resolve_project(span, projects, notes)
        attribute = slots["attribute"] if slots["attribute"] in vocabulary else None
        as_of = None
        if slots["date"]:
            try:
                as_of = datetime.fromisoformat(slots["date"])
                if "T" not in slots["date"]:
                    as_of = as_of.replace(hour=23, minute=59)  # a bare date means end of that day
            except ValueError:
                notes.append(f"model date '{slots['date']}' not understood")
        valid = pid is not None and attribute is not None
        return ParseResult(pid, attribute, as_of, slots["intent"], raw, valid, notes)

    def parse(self, question: str, projects: dict[str, str], vocabulary: list[str]) -> ParseResult:
        return self.validate(self.raw([question])[0], projects, vocabulary, question)


# --- evaluation --------------------------------------------------------------------------


def _gold(ex: Example, name_to_id: dict[str, str]) -> dict[str, Any]:
    g = parse_target(ex.target)
    return {
        "project_id": ex.project_id if ex.project_id != "-" else None,
        "attribute": g["attribute"],
        "date": g["date"],
    }


def _date_key(dt: datetime | None, gold: str | None) -> str | None:
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%dT%H:%M") if gold and "T" in gold else dt.strftime("%Y-%m-%d")


def evaluate(
    examples: list[Example],
    projects: dict[str, str],
    vocabulary: list[str],
    rule_parse: Any,
    t5: T5Parser | None,
    hybrid_parse: Any = None,
) -> dict[str, Any]:
    """Slot accuracy for rules, T5 and the validated hybrid on the same examples.

    `hybrid_parse(question, model_reading)` should be the production parser
    (`answer.parse_question`) fed with the model reading, so the reported hybrid number is
    the code that actually runs, not a re-implementation of it."""
    name_to_id = {n.casefold(): p for p, n in projects.items()}
    raws = t5.raw([e.source for e in examples]) if t5 else [""] * len(examples)
    tallies: dict[str, dict[str, int]] = {}
    failures: list[dict[str, Any]] = []

    def score(system: str, got: dict[str, Any], gold: dict[str, Any]) -> bool:
        t = tallies.setdefault(system, {"project": 0, "attribute": 0, "date": 0, "all": 0})
        ok_p = got["project_id"] == gold["project_id"]
        ok_a = got["attribute"] == gold["attribute"]
        ok_d = got["date"] == gold["date"]
        t["project"] += ok_p
        t["attribute"] += ok_a
        t["date"] += ok_d
        t["all"] += ok_p and ok_a and ok_d
        return ok_p and ok_a and ok_d

    for ex, raw in zip(examples, raws, strict=True):
        gold = _gold(ex, name_to_id)
        r = rule_parse(ex.source)
        rules = {
            "project_id": r.project_id,
            "attribute": r.attribute,
            "date": _date_key(r.as_of, gold["date"]),
        }
        score("rules", rules, gold)
        if t5:
            v = T5Parser.validate(raw, projects, vocabulary, ex.source)
            model = {
                "project_id": v.project_id,
                "attribute": v.attribute,
                "date": _date_key(v.as_of, gold["date"]),
            }
            ok = score("t5", model, gold)
            if hybrid_parse is not None:
                h = hybrid_parse(ex.source, v)
                hybrid = {
                    "project_id": h.project_id,
                    "attribute": h.attribute,
                    "date": _date_key(h.as_of, gold["date"]),
                }
                score("hybrid", hybrid, gold)
            if not ok and len(failures) < 25:
                failures.append({"question": ex.source, "expected": ex.target, "model": raw})

    n = len(examples)
    return {
        "examples": n,
        "accuracy": {s: {k: round(v / n, 4) for k, v in t.items()} for s, t in tallies.items()},
        "t5_failures_sample": failures,
    }
