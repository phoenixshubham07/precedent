"""Epistemic acts: what a record *does* to the organization's knowledge.

The same value ("Friday 20:00") can appear as a decision, a rumour, a stale echo or a
question. Telling these apart is the core of the problem, so every record is classified
into an act and its slots (attribute, value, previous value, reason) are extracted.

This module is the precise, rule-based layer. Its patterns come from reading the
corpus. A learned classifier (ml/) runs alongside it as a second opinion and as the
fallback for text that matches no pattern; disagreements are surfaced, not hidden.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from precedent.corpus import Kind, Record


class Act(StrEnum):
    PROPOSAL = "proposal"  # suggested, explicitly subject to review
    DECISION = "decision"  # approved
    REVISION = "revision"  # approved, replacing an earlier decision
    CONFIRMATION = "confirmation"  # a meeting confirms a decision and records why
    ALTERNATIVE = "alternative"  # discussed or suggested, explicitly NOT approved
    STALE = "stale"  # repeats an older value and defers to the latest decision
    QUESTION = "question"  # asks for the value
    POINTER = "pointer"  # points to evidence elsewhere
    OTHER = "other"  # unrelated to any decision


# Authority order used when sources disagree. Higher wins.
AUTHORITY = {
    Act.REVISION: 5,
    Act.DECISION: 5,
    Act.CONFIRMATION: 4,
    Act.PROPOSAL: 2,
    Act.STALE: 1,
    Act.ALTERNATIVE: 0,
    Act.QUESTION: 0,
    Act.POINTER: 0,
    Act.OTHER: 0,
}


@dataclass(frozen=True)
class Extraction:
    act: Act
    attribute: str | None = None
    value: str | None = None
    previous: str | None = None
    reason: str | None = None
    alternative: str | None = None
    confidence: float = 1.0
    method: str = "rules"


def _clean(s: str | None) -> str | None:
    if s is None:
        return None
    s = s.strip().rstrip(".").strip()
    return s or None


_F = re.IGNORECASE
PATTERNS: list[tuple[Act, re.Pattern[str]]] = [
    (
        Act.REVISION,
        re.compile(
            r"final revision:\s*(?P<attribute>.+?)\s+is\s+(?P<value>.+?),\s*replacing\s+"
            r"(?P<previous>.+?);\s*reason:\s*(?P<reason>.+)",
            _F,
        ),
    ),
    (
        Act.DECISION,
        re.compile(r"(?P<attribute>.+?)\s+approved as\s+(?P<value>.+?)(?:\s+for\s+.+)?\.?$", _F),
    ),
    (
        Act.PROPOSAL,
        re.compile(r"(?:initial )?proposal:\s*(?P<attribute>.+?)\s*=\s*(?P<value>.+?)\.", _F),
    ),
    (
        Act.CONFIRMATION,
        re.compile(
            r"review of\s+(?P<project>.+?):\s*(?P<reason>.+?)\.\s*the manager confirmed\s+"
            r"(?P<value>.+?)\s+for\s+(?P<attribute>.+?)(?:;\s*alternative\s+(?P<alternative>.+?)"
            r"\s+remains unapproved)?\.",
            _F,
        ),
    ),
    (
        Act.ALTERNATIVE,
        re.compile(r"an alternative of\s+(?P<value>.+?)\s+was discussed but not approved", _F),
    ),
    (
        Act.ALTERNATIVE,
        re.compile(r"we should consider\s+(?P<value>.+?),\s*but it is not signed off", _F),
    ),
    (Act.STALE, re.compile(r"historical setup used\s+(?P<value>.+?);\s*check", _F)),
    (Act.STALE, re.compile(r"pilot notes mention\s+(?P<value>.+?);\s*check", _F)),
    (Act.QUESTION, re.compile(r"can we confirm\s+(?P<attribute>.+?)\s+before the\s+.+?\?", _F)),
    (Act.POINTER, re.compile(r"attach evidence from\s+D\d+", _F)),
]


def classify(record: Record) -> Extraction:
    """Rule-based act and slot extraction for one record."""
    if record.kind is Kind.TASK:
        return Extraction(Act.OTHER)
    text = " ".join(record.text.split())
    for act, pattern in PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        g = m.groupdict()
        return Extraction(
            act=act,
            attribute=_clean(g.get("attribute")),
            value=_clean(g.get("value")),
            previous=_clean(g.get("previous")),
            reason=_clean(g.get("reason")),
            alternative=_clean(g.get("alternative")),
        )
    return Extraction(Act.OTHER, confidence=0.5)


# Document status is authoritative metadata. The text act must agree with it; a
# disagreement is a data-quality finding, reported by `status_conflicts`.
STATUS_ACTS = {
    "Approved": {Act.DECISION, Act.REVISION},
    "Draft": {Act.PROPOSAL},
    "Unapproved": {Act.ALTERNATIVE},
    "Reference": {Act.STALE},
}


def status_agrees(record: Record, extraction: Extraction) -> bool:
    expected = STATUS_ACTS.get(record.status)
    return expected is None or extraction.act in expected
