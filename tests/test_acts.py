import pytest

from precedent.acts import Act, classify, status_agrees
from precedent.corpus import Kind, Record
from tests.conftest import T, doc


def rec(text: str, kind: Kind = Kind.MESSAGE) -> Record:
    return Record("X", kind, "P1", T(1), "U1", "Internal", text)


@pytest.mark.parametrize(
    ("text", "act", "slots"),
    [
        (
            "Initial proposal: release window = Friday 18:00. Subject to review.",
            Act.PROPOSAL,
            {"attribute": "release window", "value": "Friday 18:00"},
        ),
        (
            "release window approved as Friday 18:00 for the initial pilot.",
            Act.DECISION,
            {"attribute": "release window", "value": "Friday 18:00"},
        ),
        (
            "Final revision: pilot size is 50 accounts, replacing 20 accounts; reason: customer acceptance criteria changed.",
            Act.REVISION,
            {
                "attribute": "pilot size",
                "value": "50 accounts",
                "previous": "20 accounts",
                "reason": "customer acceptance criteria changed",
            },
        ),
        (
            "Review of Grove inventory: incident review identified an operational risk. The manager confirmed "
            "security manager for approval owner; alternative product manager remains unapproved. See D033.",
            Act.CONFIRMATION,
            {
                "attribute": "approval owner",
                "value": "security manager",
                "alternative": "product manager",
                "reason": "incident review identified an operational risk",
            },
        ),
        (
            "An alternative of automatic retry was discussed but not approved.",
            Act.ALTERNATIVE,
            {"value": "automatic retry"},
        ),
        ("We should consider XLSX, but it is not signed off.", Act.ALTERNATIVE, {"value": "XLSX"}),
        (
            "Historical setup used 20 accounts; check latest approved record before acting.",
            Act.STALE,
            {"value": "20 accounts"},
        ),
        (
            "Pilot notes mention West region; check the approved decision.",
            Act.STALE,
            {"value": "West region"},
        ),
        (
            "Can we confirm retry limit before the Delta support handoff?",
            Act.QUESTION,
            {"attribute": "retry limit"},
        ),
        ("Please attach evidence from D032.", Act.POINTER, {}),
        ("QA found 7 follow-up items in batch 22.", Act.OTHER, {}),
    ],
)
def test_classify(text, act, slots):
    e = classify(rec(text))
    assert e.act is act
    for k, v in slots.items():
        assert getattr(e, k) == v


def test_whitespace_and_case_tolerant():
    e = classify(
        rec("  FINAL REVISION:  pilot size   is 50 accounts, replacing 20 accounts; reason: x.  ")
    )
    assert (e.act, e.value) == (Act.REVISION, "50 accounts")


def test_tasks_are_not_claims():
    assert classify(rec("release window approved as Friday", Kind.TASK)).act is Act.OTHER


def test_status_agreement_detects_mislabelled_document():
    good = doc(
        "D1", 1, "Approved", "release window approved as Friday 18:00 for the initial pilot."
    )
    bad = doc("D2", 1, "Approved", "An alternative of Friday 20:00 was discussed but not approved.")
    assert status_agrees(good, classify(good))
    assert not status_agrees(bad, classify(bad))


def test_every_real_document_agrees_with_its_status(real):
    _, corpus, ledger = real
    docs = [r for r in corpus.records.values() if r.kind is Kind.DOCUMENT]
    assert len(docs) == 100
    assert all(status_agrees(d, ledger.claims[d.record_id].extraction) for d in docs)
