"""Paraphrase data for a learned act classifier.

The rule classifier is exact on the dataset because the records are templated. Real people do
not write in templates. To measure that gap and train for it, a local LLM rewrites records in
other words while keeping every fact; each paraphrase keeps the act and value of its original,
as classified by the rules (which agree with status metadata on every document).

Splits are by project, as for the question parser: paraphrases of held-out projects are never
trained on. Restricted records are excluded from every split, so no model weights are ever
derived from content some roles may not read.
"""

from __future__ import annotations

import json
import random
import threading
import urllib.request
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from precedent.acts import classify
from precedent.corpus import Corpus, Kind, Record
from precedent.ml.parser_data import TEST_PROJECTS
from precedent.ml.verify import strip_reasoning

PARAPHRASES_PATH = Path("data/processed/act_paraphrases.jsonl")
SYSTEM = "You rewrite workplace records. Reply in JSON."
PROMPT = (
    "Write {n} different rewrites of this record, each the way a different colleague might "
    "write it (vary tone, word choice and sentence structure). Keep every fact: names, values, "
    "times, numbers, record IDs, and whether something was approved, proposed, rejected, "
    "outdated or asked. Do not add facts.\n\nRecord: {text}"
)


def paraphrases(
    text: str,
    n: int = 2,
    ollama_url: str = "http://localhost:11434",
    model: str = "qwen3:4b",
    temperature: float = 0.9,
    seed: int | None = None,
    timeout: float = 180,
) -> list[str]:
    """`n` rewrites of `text`. The reply is constrained to a JSON schema, which also keeps a
    reasoning model from writing its reasoning into the answer (and makes it ~20x faster per
    rewrite than free text)."""
    schema = {
        "type": "object",
        "properties": {
            "rewrites": {"type": "array", "items": {"type": "string"}, "minItems": n, "maxItems": n}
        },
        "required": ["rewrites"],
    }
    options: dict[str, Any] = {"temperature": temperature, "num_predict": 250 * n}
    if seed is not None:
        options["seed"] = seed
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": PROMPT.format(n=n, text=text)},
            ],
            "stream": False,
            "think": False,
            "format": schema,
            "options": options,
        }
    ).encode()
    req = urllib.request.Request(
        f"{ollama_url}/api/chat", data=body, headers={"content-type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        content = json.loads(resp.read())["message"]["content"]
    rewrites = json.loads(strip_reasoning(content)).get("rewrites", [])
    return [str(r).strip().strip('"') for r in rewrites if str(r).strip()]


def acceptable(original: str, rewritten: str) -> bool:
    """Reject echoes, empty output and rambling (reasoning that leaked into the answer)."""
    if not rewritten or original.casefold() in rewritten.casefold():
        return False
    return len(rewritten) <= 3 * len(original) + 80


def eligible(corpus: Corpus) -> list[Record]:
    return sorted(
        (
            r
            for r in corpus.records.values()
            if r.kind is not Kind.TASK and r.visibility != "Restricted"
        ),
        key=lambda r: r.record_id,
    )


def plan(
    corpus: Corpus, train_per_act: int, test_per_act: int, seed: int = 11
) -> list[tuple[Record, str, int]]:
    """(record, split, variant) jobs: per act, cycle through the act's records until the
    quota is met, so rare acts (one decision per project) get several paraphrases each."""
    rng = random.Random(seed)
    pools: dict[tuple[str, str], list[Record]] = defaultdict(list)
    for r in eligible(corpus):
        split = "test" if r.project_id in TEST_PROJECTS else "train"
        pools[(split, classify(r).act.value)].append(r)
    jobs: list[tuple[Record, str, int]] = []
    for (split, _act), records in sorted(pools.items()):
        quota = train_per_act if split == "train" else test_per_act
        rng.shuffle(records)
        for i in range(quota):
            jobs.append((records[i % len(records)], split, i // len(records)))
    return jobs


def generate(
    corpus: Corpus,
    out: Path = PARAPHRASES_PATH,
    train_per_act: int = 24,
    test_per_act: int = 8,
    workers: int = 2,
    rewrite: Callable[..., list[str]] = paraphrases,
    progress: Callable[[int, int], None] | None = None,
) -> dict[str, int]:
    """Append paraphrases to `out` (JSON lines), one model call per record for all of its
    variants, skipping variants already written, so an interrupted run resumes."""
    out.parent.mkdir(parents=True, exist_ok=True)
    done: set[tuple[str, int]] = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                done.add((row["record_id"], row["variant"]))
    pending: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for record, split, variant in plan(corpus, train_per_act, test_per_act):
        if (record.record_id, variant) not in done:
            pending[record.record_id].append((split, variant))
    lock = threading.Lock()
    stats = {"planned": sum(len(v) for v in pending.values()), "written": 0, "rejected": 0}
    stats["failed"] = 0

    def work(record_id: str) -> None:
        record = corpus.records[record_id]
        wanted = pending[record_id]
        gold = classify(record)
        try:
            texts = rewrite(record.text, n=max(2, len(wanted)), seed=int(record_id[1:]))
        except Exception:
            with lock:
                stats["failed"] += len(wanted)
            return
        with lock:
            good = [t for t in dict.fromkeys(texts) if acceptable(record.text, t)]
            stats["rejected"] += max(0, len(wanted) - len(good))
            for (split, variant), text in zip(wanted, good, strict=False):
                row = {
                    "record_id": record.record_id,
                    "variant": variant,
                    "split": split,
                    "project_id": record.project_id,
                    "kind": record.kind.value,
                    "status": record.status,
                    "act": gold.act.value,
                    "value": gold.value,
                    "attribute": gold.attribute,
                    "original": record.text,
                    "paraphrase": text,
                }
                with out.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                stats["written"] += 1
            if progress:
                progress(stats["written"], stats["planned"])

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(work, sorted(pending)))
    return stats


def load_paraphrases(path: Path = PARAPHRASES_PATH) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
