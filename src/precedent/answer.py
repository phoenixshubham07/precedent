"""Question understanding and grounded answer composition.

`ask()` is the single entry point every surface uses (CLI, API, MCP, benchmark).
The answer text is composed deterministically from the resolved ledger state, so it is
always faithful to its sources. An optional LLM rewrite (ml/) must pass a per-sentence
entailment check against the cited records before it may replace this text.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from precedent.corpus import Corpus
from precedent.data import parse_timestamp
from precedent.ledger import DecisionState, Ledger, Status

PROJECT_ID = re.compile(r"\bP\d{3,}\b")
ISO_DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}(?::\d{2})?))?\b")


@dataclass
class ParsedQuestion:
    project_id: str | None
    attribute: str | None
    as_of: datetime | None
    notes: list[str] = field(default_factory=list)
    # The rules matched the project and attribute exactly and left no date phrase unread.
    confident: bool = False


# Words and shapes that suggest a date the ISO pattern did not catch.
DATE_HINT = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b\d{1,2}/\d{1,2}\b"
    r"|\b\d{1,2}(st|nd|rd|th)\b|\b(yesterday|ago|last|before|back on|as of|on the)\b",
    re.IGNORECASE,
)


class ModelParser(Protocol):
    """A learned parser (ml.parser_model.T5Parser) whose output is already validated."""

    def parse(self, question: str, projects: dict[str, str], vocabulary: list[str]) -> Any: ...


def parse_question(
    question: str, corpus: Corpus, ledger: Ledger, model: ModelParser | None = None
) -> ParsedQuestion:
    """Rules first. When the rules are confident (exact project and attribute, no unread
    date phrase) the model is not called: it could not add anything but latency. Otherwise
    use the model's reading when it names a known project and attribute, else keep the
    rules' reading, filling gaps from the model. Any model failure falls back to rules, so
    answers never depend on the model being available."""
    rules = _parse_rules(question, corpus, ledger)
    if model is None:
        return rules
    if rules.confident:
        rules.notes.append("parsed by rules (exact match; model not needed)")
        return rules
    try:
        m = model.parse(question, corpus.projects, ledger.vocabulary)
    except Exception as exc:  # the model is optional; never let it break an answer
        rules.notes.append(f"model parser unavailable ({type(exc).__name__}); used rules")
        return rules
    if m.valid:
        notes = ["parsed by fine-tuned FLAN-T5", *m.notes]
        return ParsedQuestion(m.project_id, m.attribute, m.as_of or rules.as_of, notes)
    return ParsedQuestion(
        rules.project_id or m.project_id,
        rules.attribute or m.attribute,
        rules.as_of or m.as_of,
        [*rules.notes, "parsed by rules (model reading incomplete)"],
    )


def _parse_rules(question: str, corpus: Corpus, ledger: Ledger) -> ParsedQuestion:
    text = " ".join(question.split())
    low = text.casefold()
    notes: list[str] = []

    project_id = None
    exact_project = exact_attribute = False
    if m := PROJECT_ID.search(text):
        project_id = m.group(0)
        exact_project = project_id in corpus.projects
    else:
        # Longest project name contained in the question wins ("Atlas checkout").
        hits = [pid for pid, name in corpus.projects.items() if name.casefold() in low]
        if hits:
            project_id = max(hits, key=lambda p: len(corpus.projects[p]))
            exact_project = True
        else:
            # Tolerate typos: compare every two-word window with the project names.
            names = {name.casefold(): pid for pid, name in corpus.projects.items()}
            tokens = re.findall(r"[a-z0-9]+", low)
            windows = [" ".join(tokens[i : i + 2]) for i in range(len(tokens) - 1)]
            for w in windows:
                cand = difflib.get_close_matches(w, list(names), n=1, cutoff=0.85)
                if cand:
                    project_id = names[cand[0]]
                    notes.append(f"project matched approximately: '{w}' -> {cand[0]}")
                    break

    attribute = None
    vocab = ledger.attributes.get(project_id, []) if project_id else ledger.vocabulary
    for attr in sorted(vocab, key=len, reverse=True):
        if attr in low:
            attribute = attr
            exact_attribute = True
            break
    if attribute is None and project_id and vocab and len(vocab) == 1:
        attribute = vocab[0]

    as_of = None
    if m := ISO_DATE.search(text):
        if m.group(2):
            as_of = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}")
        else:
            # "on 2026-08-06" means as of the end of that day, including its decisions.
            as_of = datetime.fromisoformat(m.group(1)).replace(hour=23, minute=59)
        notes.append("as-of date taken from the question text")
    unread_date = as_of is None and bool(DATE_HINT.search(text))
    confident = exact_project and exact_attribute and not unread_date
    return ParsedQuestion(project_id, attribute, as_of, notes, confident)


@dataclass
class Answer:
    question: str
    state: DecisionState | None
    text: str
    parsed: ParsedQuestion

    @property
    def status(self) -> str:
        return self.state.status.value if self.state else "not_understood"


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def compose(state: DecisionState, full: bool = True) -> str:
    """Deterministic, source-cited answer text for a resolved state. With `full=False` the
    lists of unapproved and outdated values are left out: that core is what a language model
    may rephrase, while the lists stay structured on screen."""
    s, name = state, f"{state.project_name} ({state.project_id})"
    attr = s.attribute or "decision"

    if s.status is Status.ACCESS_DENIED:
        return (
            f"You do not have access to records for {name} as {s.role}. "
            "No content from this project can be shared."
        )
    if s.status is Status.UNKNOWN_PROJECT:
        return f"There is no project {s.project_id}."
    if s.status is Status.NO_RECORDS:
        return f"As of {_fmt(s.as_of)} there are no records about {attr} for {name}."
    if s.status is Status.NO_DECISION:
        parts = [f"As of {_fmt(s.as_of)} no {attr} has been approved for {name}."]
        for p in s.proposals:
            parts.append(
                f"A proposal suggested {p.value} ({', '.join(p.record_ids)}); "
                "it was still subject to review."
            )
        return " ".join(parts)
    if s.status is Status.CONFLICT:
        options = "; ".join(f"{c.value} ({c.record_id}, {_fmt(c.decided_at)})" for c in s.conflicts)
        return (
            f"As of {_fmt(s.as_of)} the records for {name} disagree on the approved {attr}: "
            f"{options}. Neither supersedes the other, so this needs confirmation from the owner."
        )

    assert s.current is not None
    cur = s.current
    parts = [f"As of {_fmt(s.as_of)}, the approved {attr} for {name} is {cur.value}."]
    replaced = [h for h in s.history if h.superseded_by == cur.record_id]
    if replaced:
        prev = replaced[-1]
        parts.append(
            f"It replaced {prev.value} ({prev.record_id}) on {_fmt(cur.decided_at)}"
            + (f" because {s.rationale}." if s.rationale else ".")
        )
    elif s.rationale:
        parts.append(f"Rationale: {s.rationale}.")
    sources = ", ".join(s.primary_sources)
    parts.append(f"Sources: {sources}.")
    if full and s.alternatives:
        alts = "; ".join(f"{a.value} ({', '.join(a.record_ids[:4])})" for a in s.alternatives)
        parts.append(f"Not approved, do not act on: {alts}.")
    if full and s.stale:
        old = "; ".join(f"{m.value} ({', '.join(m.record_ids[:4])})" for m in s.stale)
        parts.append(f"Outdated values still repeated: {old}.")
    if s.contradicting_confirmations:
        parts.append(
            "Caution: a later meeting records a different value "
            f"({', '.join(s.contradicting_confirmations)})."
        )
    return " ".join(parts)


def ask(
    question: str,
    corpus: Corpus,
    ledger: Ledger,
    role: str,
    as_of: datetime | str | None = None,
    project_id: str | None = None,
    model: ModelParser | None = None,
) -> Answer:
    role = corpus.policy.role(role)  # reject unknown roles before doing anything else
    parsed = parse_question(question, corpus, ledger, model)
    project_id = project_id or parsed.project_id
    known = ledger.attributes.get(project_id or "", [])
    if parsed.attribute and known and parsed.attribute not in known:
        # Never resolve against an attribute the project does not have.
        parsed.notes.append(f"'{parsed.attribute}' is not tracked for {project_id}")
        parsed.attribute = known[0] if len(known) == 1 else None
    if isinstance(as_of, str) and as_of.strip():
        as_of = parse_timestamp(as_of, "as_of")
    as_of = as_of or parsed.as_of or datetime.now()
    if project_id is None:
        return Answer(
            question,
            None,
            "I could not tell which project this question is about. Name the project.",
            parsed,
        )
    state = ledger.resolve(project_id, as_of, role, parsed.attribute)
    return Answer(question, state, compose(state), parsed)
