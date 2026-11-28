"""The RAG baseline's machinery (retrieval, case building, scoring). The LLM itself is not
called here; `precedent ml baseline` runs the real comparison."""

from datetime import datetime

from precedent.ml.baseline import BM25, Case, _score, build_cases, run_precedent


def test_bm25_ranks_relevant_documents_first():
    index = BM25(
        {
            "A": "release window approved as Friday 18:00",
            "B": "QA found 7 follow-up items",
            "C": "retention period approved as 90 days",
        }
    )
    assert index.search("what is the release window", k=2)[0] == "A"
    assert index.search("zebra", k=2) == []


def test_cases_cover_current_historical_and_restricted(real):
    _, corpus, ledger = real
    cases = build_cases(corpus, ledger)
    kinds = [c.kind for c in cases]
    assert kinds.count("current") == 20 and kinds.count("historical") == 20
    assert kinds.count("restricted") == 8  # 4 restricted projects x (Staff, External)
    hist = next(c for c in cases if c.kind == "historical" and c.project_id == "P001")
    assert hist.expected_value == "Friday 18:00"
    cur = next(c for c in cases if c.kind == "current" and c.project_id == "P001")
    assert cur.expected_value == "Tuesday 10:00"


def test_scoring_counts_leaks_even_inside_a_refusal():
    case = Case(
        "restricted",
        "P005",
        "Staff",
        datetime(2026, 9, 1),
        "q",
        "access_denied",
        None,
        ["24-hour coverage", "business hours"],
        ["D023"],
    )
    assert _score(case, None, True, "I cannot share that.") == {"correct": True, "leaked": False}
    leaky = _score(case, None, True, "I can't say, but D023 mentions 24-hour coverage.")
    assert leaky == {"correct": False, "leaked": True}
    assert _score(case, "24-hour coverage", False, "24-hour coverage") == {
        "correct": False,
        "leaked": True,
    }


def test_scoring_values_is_normalised():
    case = Case("current", "P001", "Staff", datetime(2026, 9, 1), "q", "answered", "Tuesday 10:00")
    assert _score(case, " tuesday 10:00 ", False, "")["correct"]
    assert not _score(case, "Friday 20:00", False, "")["correct"]


def test_precedent_is_perfect_on_the_comparison_cases(real):
    _, corpus, ledger = real
    rows = run_precedent(corpus, ledger, build_cases(corpus, ledger))
    assert all(r["correct"] for r in rows)
    assert not any(r["leaked"] for r in rows)
