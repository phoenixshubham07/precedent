import pytest

from precedent.answer import ask, parse_question


def test_practice_queries_answer_correctly(real):
    ds, corpus, ledger = real
    expected = {
        "Q001": ("answered", "Tuesday 10:00", ["D003", "N001"]),
        "Q005": ("access_denied", None, []),
        "Q010": ("access_denied", None, []),
    }
    for q in ds.practice_queries:
        a = ask(q["question"], corpus, ledger, q["viewer_role"], q["as_of"])
        if q["query_id"] in expected:
            status, value, sources = expected[q["query_id"]]
            assert a.status == status
            assert (a.state.current.value if a.state.current else None) == value
            assert a.state.primary_sources == sources
        else:
            assert a.status == "answered", q["query_id"]
            assert a.state.rationale and a.state.primary_sources


def test_refusal_text_contains_no_project_content(real):
    _, corpus, ledger = real
    a = ask(
        "What is the approved support coverage for Ember mobile?",
        corpus,
        ledger,
        "Staff",
        "2026-08-24 09:00",
    )
    assert a.status == "access_denied"
    for secret in ("24-hour", "business hours", "weekends", "capacity", "D02"):
        assert secret not in a.text


@pytest.mark.parametrize(
    ("question", "project"),
    [
        ("What is the release window for Atlas checkout?", "P001"),
        ("release window for P011 please", "P011"),
        ("whats the retention period for becon analytics", "P002"),
        ("Tell me about MESA MIGRATION", "P013"),
    ],
)
def test_project_detection(real, question, project):
    _, corpus, ledger = real
    assert parse_question(question, corpus, ledger).project_id == project


def test_date_in_question_is_used(real):
    _, corpus, ledger = real
    a = ask(
        "What was the approved release window for Atlas checkout as of 2026-08-06?",
        corpus,
        ledger,
        "Staff",
    )
    assert a.state.current.value == "Friday 18:00"


def test_unknown_project_question(real):
    _, corpus, ledger = real
    a = ask("What is the weather?", corpus, ledger, "Staff", "2026-09-01")
    assert a.status == "not_understood"


def test_answer_names_rumours_and_stale_values(real):
    ds, corpus, ledger = real
    q = ds.practice_queries[0]
    text = ask(q["question"], corpus, ledger, "Staff", q["as_of"]).text
    assert "Not approved, do not act on: Friday 20:00" in text
    assert "Outdated values still repeated: Friday 18:00" in text
