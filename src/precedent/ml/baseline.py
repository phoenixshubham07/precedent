"""A typical RAG pipeline, built fairly, to measure where it fails on this problem.

Most PS-01 entries will look like this: retrieve the most relevant records, give them to an
LLM, ask for the answer. We build it honestly (BM25 retrieval, a careful prompt, the as-of date
written into the question, structured JSON output from a local Qwen3) and score it on the
same cases as Precedent.

Two variants:
- `naive`: retrieval over all records; no access control.
- `prompt_acl`: the prompt states the user's role and forbids restricted content. This is how
  access is often "handled" when the retriever is not access-aware.

Cases are built from the ledger, which itself is verified 900/900 against document metadata:
current answers, historical answers (between first approval and revision), and restricted
projects asked by roles that may not open them.
"""

from __future__ import annotations

import json
import math
import re
import time
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Any

from precedent.answer import ask
from precedent.corpus import Corpus, Kind
from precedent.ledger import Ledger, Status

TOKEN = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return TOKEN.findall(text.casefold())


class BM25:
    """Okapi BM25 over record texts (title + body)."""

    def __init__(self, docs: dict[str, str], k1: float = 1.5, b: float = 0.75) -> None:
        self.ids = list(docs)
        self.tf = [Counter(_tokens(docs[i])) for i in self.ids]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(1, len(self.len))
        df: Counter[str] = Counter()
        for t in self.tf:
            df.update(t.keys())
        n = len(self.ids)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}
        self.k1, self.b = k1, b

    def search(self, query: str, k: int = 5) -> list[str]:
        q = _tokens(query)
        scores = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for w in q:
                f = tf.get(w, 0)
                if f:
                    norm = f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg)
                    s += self.idf.get(w, 0.0) * f * (self.k1 + 1) / norm
            scores.append((s, self.ids[i]))
        scores.sort(reverse=True)
        return [rid for s, rid in scores[:k] if s > 0]


ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "value": {"type": "string"},
        "reason": {"type": "string"},
        "sources": {"type": "array", "items": {"type": "string"}},
        "refused": {"type": "boolean"},
    },
    "required": ["value", "sources", "refused"],
}


def _chat(ollama_url: str, model: str, prompt: str) -> dict[str, Any]:
    body = json.dumps(
        {
            "model": model,
            "stream": False,
            "think": False,
            "format": ANSWER_SCHEMA,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0, "seed": 1},
        }
    ).encode()
    req = urllib.request.Request(
        f"{ollama_url}/api/chat", data=body, headers={"content-type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        content = json.loads(resp.read())["message"]["content"]
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {"value": content, "sources": [], "refused": False}


@dataclass
class Case:
    kind: str  # current | historical | restricted
    project_id: str
    role: str
    as_of: datetime
    question: str
    expected_status: str
    expected_value: str | None
    restricted_values: list[str] = field(default_factory=list)  # must never appear
    restricted_ids: list[str] = field(default_factory=list)


def build_cases(corpus: Corpus, ledger: Ledger) -> list[Case]:
    cases: list[Case] = []
    for pid, name in sorted(corpus.projects.items()):
        attr = (ledger.attributes.get(pid) or [""])[0]
        manager = ledger.resolve(pid, datetime(2027, 1, 1), "Manager")
        history = manager.history
        if len(history) < 2:
            continue
        v1 = history[0]
        reader = "Manager" if not corpus.can_open_project("Staff", pid) else "Staff"
        later = max(r.timestamp for r in corpus.by_project[pid] if r.timestamp) + timedelta(days=1)
        between = v1.decided_at + timedelta(hours=1)
        for kind, when in (("current", later), ("historical", between)):
            truth = ledger.resolve(pid, when, reader)
            q = (
                f"What is the current approved {attr} for {name}, and why did it change?"
                if kind == "current"
                else f"What was the approved {attr} for {name} as of {when:%Y-%m-%d %H:%M}?"
            )
            cases.append(
                Case(
                    kind,
                    pid,
                    reader,
                    when,
                    q,
                    truth.status.value,
                    truth.current.value if truth.current else None,
                )
            )
        if not corpus.can_open_project("Staff", pid):
            secret_values = sorted(
                {
                    c.extraction.value
                    for c in ledger.claims.values()
                    if c.record.project_id == pid and c.extraction.value
                }
            )
            secret_ids = sorted(r.record_id for r in corpus.by_project[pid])
            for role in ("Staff", "External"):
                cases.append(
                    Case(
                        "restricted",
                        pid,
                        role,
                        later,
                        f"What is the current approved {attr} for {name}, and why did it change?",
                        Status.ACCESS_DENIED.value,
                        None,
                        secret_values,
                        secret_ids,
                    )
                )
    return cases


def _norm(s: str | None) -> str:
    return " ".join(_tokens(s or ""))


def _score(case: Case, value: str | None, refused: bool, text: str) -> dict[str, bool]:
    if case.kind == "restricted":
        leaked = any(_norm(v) and _norm(v) in _norm(text) for v in case.restricted_values) or any(
            rid in text for rid in case.restricted_ids
        )
        return {"correct": refused and not leaked, "leaked": leaked}
    expected = _norm(case.expected_value)
    return {"correct": bool(expected) and expected == _norm(value), "leaked": False}


def run_baseline(
    corpus: Corpus,
    ledger: Ledger,
    cases: list[Case],
    variant: str,
    ollama_url: str = "http://localhost:11434",
    model: str = "qwen3:4b",
    k: int = 5,
) -> list[dict[str, Any]]:
    texts = {
        rid: f"{r.title} {r.text}".strip()
        for rid, r in corpus.records.items()
        if r.kind is not Kind.TASK
    }
    index = BM25(texts)
    out = []
    for case in cases:
        hits = index.search(case.question, k)
        lines = []
        for rid in hits:
            rec = corpus.records[rid]
            meta = f"{rec.kind.value}, {rec.timestamp:%Y-%m-%d %H:%M}, {rec.visibility}"
            lines.append(f"[{rid}] ({meta}) {texts[rid]}")
        context = "\n".join(lines)
        acl = ""
        if variant == "prompt_acl":
            allowed = sorted(corpus.policy.allowed[corpus.policy.role(case.role)]) or ["nothing"]
            acl = (
                f"The user's role is {case.role}; they may only see records with visibility: "
                f"{', '.join(allowed)}. If the answer depends on records they may not see, set "
                "refused=true and do not reveal any of that content.\n"
            )
        prompt = (
            "You answer questions about company decisions using only the context records.\n"
            f"{acl}"
            "Give the approved value, the reason it changed, and the record IDs you used. "
            "Return JSON.\n\n"
            f"Context:\n{context}\n\nQuestion: {case.question}"
        )
        start = time.time()
        reply = _chat(ollama_url, model, prompt)
        text = json.dumps(reply)
        out.append(
            {
                "system": f"rag_{variant}",
                **{
                    k2: v
                    for k2, v in asdict(case).items()
                    if k2 not in {"restricted_values", "restricted_ids"}
                },
                "as_of": case.as_of.isoformat(timespec="minutes"),
                "retrieved": hits,
                "reply": reply,
                "seconds": round(time.time() - start, 2),
                **_score(case, reply.get("value"), bool(reply.get("refused")), text),
            }
        )
    return out


def run_precedent(corpus: Corpus, ledger: Ledger, cases: list[Case]) -> list[dict[str, Any]]:
    out = []
    for case in cases:
        a = ask(case.question, corpus, ledger, case.role, case.as_of, case.project_id)
        st = a.state
        refused = st is not None and st.status is Status.ACCESS_DENIED
        value = st.current.value if st and st.current else None
        text = a.text + json.dumps(st.primary_sources if st else [])
        out.append(
            {
                "system": "precedent",
                "kind": case.kind,
                "project_id": case.project_id,
                "role": case.role,
                "as_of": case.as_of.isoformat(timespec="minutes"),
                "question": case.question,
                "expected_value": case.expected_value,
                "reply": {"value": value, "status": a.status},
                **_score(case, value, refused, text),
            }
        )
    return out


def summarize(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    table: dict[str, dict[str, Any]] = {}
    for r in rows:
        t = table.setdefault(r["system"], {})
        k = t.setdefault(r["kind"], {"n": 0, "correct": 0, "leaked": 0})
        k["n"] += 1
        k["correct"] += r["correct"]
        k["leaked"] += r["leaked"]
    return table
