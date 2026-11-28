"""Honest search: keyword search that says which hits to rely on.

Ordinary search ranks records by how well they match the words, so drafts, outdated repeats and
suggestions nobody approved rank as high as the decision itself, and often higher, because
they are more numerous and more recent. Here every hit carries its standing against the
decision in force at the requested moment (see `insights.Standing`), and the decisions the hits
are about are returned alongside them.

Access comes first: the index is built per request from the records the role may read and
that existed at `as_of`. Term statistics never include restricted records, so scores cannot
reveal anything about them.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from precedent.corpus import Record
from precedent.insights import Standing, evidence_profile
from precedent.ledger import DecisionState, Ledger

TOKEN = re.compile(r"[a-z0-9]+")
STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "did",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "its",
        "me",
        "of",
        "on",
        "or",
        "our",
        "so",
        "that",
        "the",
        "their",
        "there",
        "this",
        "to",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
        "about",
        "any",
        "can",
        "current",
        "currently",
        "please",
        "tell",
        "show",
    ]
)


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text.casefold())


def search_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOP]


class BM25:
    """Okapi BM25 over a fixed set of documents."""

    def __init__(
        self,
        docs: dict[str, str],
        k1: float = 1.5,
        b: float = 0.75,
        tokenize: Callable[[str], list[str]] = tokens,
    ) -> None:
        self.tokenize = tokenize
        self.ids = list(docs)
        self.tf = [Counter(tokenize(docs[i])) for i in self.ids]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(1, len(self.len))
        df: Counter[str] = Counter()
        for t in self.tf:
            df.update(t.keys())
        n = len(self.ids)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}
        self.k1, self.b = k1, b

    def ranked(self, query: str, k: int = 5) -> list[tuple[str, float]]:
        q = self.tokenize(query)
        scores = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for w in q:
                f = tf.get(w, 0)
                if f:
                    norm = f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg)
                    s += self.idf.get(w, 0.0) * f * (self.k1 + 1) / norm
            scores.append((s, self.ids[i]))
        scores.sort(reverse=True)  # ties: higher record ID first (kept for baseline parity)
        return [(rid, round(s, 3)) for s, rid in scores[:k] if s > 0]

    def search(self, query: str, k: int = 5) -> list[str]:
        return [rid for rid, _ in self.ranked(query, k)]


@dataclass(frozen=True)
class Hit:
    record: Record
    score: float
    act: str | None
    value: str | None
    standing: Standing | None  # None: the record states no value for a decision


@dataclass
class SearchResult:
    query: str
    role: str
    as_of: datetime
    hits: list[Hit] = field(default_factory=list)
    decisions: list[DecisionState] = field(default_factory=list)  # one per topic hit

    @property
    def reliable(self) -> int:
        return sum(1 for h in self.hits if h.standing in {Standing.IN_FORCE, Standing.AGREES})


def search(ledger: Ledger, query: str, role: str, as_of: datetime, limit: int = 10) -> SearchResult:
    corpus = ledger.corpus
    role = corpus.policy.role(role)
    out = SearchResult(query=query, role=role, as_of=as_of)
    pool = [
        r
        for r in corpus.visible(role, list(corpus.records.values()))
        if r.timestamp is not None
        and r.timestamp <= as_of
        and corpus.can_open_project(role, r.project_id)
    ]
    if not pool or not search_tokens(query):
        return out
    docs = {
        r.record_id: f"{corpus.projects.get(r.project_id, '')} {r.title} {r.text}" for r in pool
    }
    ranked = BM25(docs, tokenize=search_tokens).ranked(query, k=max(1, min(limit, 50)))
    if not ranked:
        return out

    # Standing of every value statement in the projects the hits belong to, per topic.
    standing: dict[str, Standing] = {}
    seen: set[tuple[str, str]] = set()
    for rid, _ in ranked:
        pid = corpus.records[rid].project_id
        for attribute in ledger.attributes.get(pid, []):
            if (pid, attribute) in seen:
                continue
            seen.add((pid, attribute))
            state = ledger.resolve(pid, as_of, role, attribute)
            out.decisions.append(state)
            standing.update(
                {i.record_id: i.standing for i in evidence_profile(ledger, state).items}
            )

    for rid, score in ranked:
        claim = ledger.claims.get(rid)
        out.hits.append(
            Hit(
                record=corpus.records[rid],
                score=score,
                act=claim.act.value if claim else None,
                value=claim.value if claim else None,
                standing=standing.get(rid),
            )
        )
    return out
