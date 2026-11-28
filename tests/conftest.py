from __future__ import annotations

import os
from datetime import datetime

# Unit tests use the rule parser only, so they stay fast and deterministic whether or not
# trained weights exist locally. The model has its own tests (tests/test_parser_model.py).
os.environ.setdefault("PRECEDENT_PARSER_MODEL", "off")
os.environ.setdefault("PRECEDENT_VERIFIER_MODEL", "off")

import pytest

from precedent.corpus import AccessPolicy, Corpus, Kind, Record
from precedent.data import load_dataset
from precedent.ledger import Ledger

POLICY = AccessPolicy(
    {
        "External": frozenset(),
        "Staff": frozenset({"Internal"}),
        "Manager": frozenset({"Internal", "Restricted"}),
    }
)


def T(day: int, hour: int = 9) -> datetime:
    return datetime(2026, 8, day, hour, 0)


def doc(rid, day, status, text, supersedes="", vis="Internal", project="P1", title=""):
    return Record(
        rid,
        Kind.DOCUMENT,
        project,
        T(day),
        "U1",
        vis,
        text,
        title=title or status,
        status=status,
        supersedes=supersedes,
    )


def msg(rid, day, text, vis="Internal", project="P1", hour=12):
    return Record(rid, Kind.MESSAGE, project, T(day, hour), "U2", vis, text)


def meeting(rid, day, text, vis="Internal", project="P1"):
    return Record(rid, Kind.MEETING, project, T(day, 11), "U1", vis, text)


def make(*records: Record, projects=None) -> tuple[Corpus, Ledger]:
    corpus = Corpus(
        records={r.record_id: r for r in records},
        projects=projects or {"P1": "Atlas checkout"},
        people={},
        policy=POLICY,
    )
    return corpus, Ledger(corpus)


LIFECYCLE = (
    doc("D1", 4, "Draft", "Initial proposal: release window = Friday 18:00. Subject to review."),
    doc("D2", 5, "Approved", "release window approved as Friday 18:00 for the initial pilot."),
    doc(
        "D5",
        6,
        "Reference",
        "Historical setup used Friday 18:00; check latest approved record before acting.",
    ),
    doc(
        "D3",
        8,
        "Approved",
        "Final revision: release window is Tuesday 10:00, replacing Friday 18:00; reason: customer acceptance criteria changed.",
        supersedes="D2",
    ),
    meeting(
        "N1",
        8,
        "Review of Atlas checkout: customer acceptance criteria changed. The manager confirmed Tuesday 10:00 "
        "for release window; alternative Friday 20:00 remains unapproved. See D3.",
    ),
    doc("D4", 10, "Unapproved", "An alternative of Friday 20:00 was discussed but not approved."),
    msg("M1", 9, "We should consider Friday 20:00, but it is not signed off."),
    msg("M2", 9, "Pilot notes mention Friday 18:00; check the approved decision."),
    msg("M3", 9, "Can we confirm release window before the Atlas checkout handoff?"),
)


@pytest.fixture(scope="session")
def real():
    ds = load_dataset()
    corpus = Corpus.from_dataset(ds)
    return ds, corpus, Ledger(corpus)
