"""The deterministic half of answer verification (no model needed), plus the real HHEM model
when its weights are present."""

from __future__ import annotations

from pathlib import Path

import pytest

from precedent.ml.verify import Facts, fact_lock, sentences, strip_reasoning

FACTS = Facts("Tuesday 10:00", ("Friday 18:00", "Friday 20:00"))


def test_fact_lock_accepts_a_faithful_rewrite():
    s = sentences(
        "The release window is Tuesday at 10:00. It replaced Friday 18:00 in August. "
        "Friday 20:00 was discussed but never approved."
    )
    assert fact_lock(s, FACTS) == []


def test_fact_lock_rejects_an_unapproved_value_stated_as_current():
    problems = fact_lock(["The release window is Friday 20:00."], FACTS)
    assert any("approved value" in p for p in problems)
    assert any("Friday 20:00" in p for p in problems)


def test_fact_lock_rejects_a_superseded_value_even_with_the_right_one_elsewhere():
    s = ["The approved window is Tuesday 10:00.", "Releases go out Friday 18:00."]
    assert fact_lock(s, FACTS) == [
        "'Friday 18:00' is stated as if current: 'Releases go out Friday 18:00.'"
    ]


def test_fact_lock_does_not_relax_values_beyond_filler_words():
    assert fact_lock(["It is Tuesday 11:00."], FACTS)  # a different time is still wrong
    assert fact_lock(["It is Tuesday at 10:00."], FACTS) == []


def test_strip_reasoning_handles_a_missing_opening_tag():
    raw = "Hmm, the user wants a rewrite...\nLet me draft it.\n</think>\n\nThe window is Tuesday 10:00."
    assert strip_reasoning(raw) == "The window is Tuesday 10:00."
    assert strip_reasoning("<think>plan</think>Answer.") == "Answer."
    assert strip_reasoning("<think>never closed") == ""


def test_sentence_split():
    assert sentences("A is 1. B is 2 (D003). C?") == ["A is 1.", "B is 2 (D003).", "C?"]


HHEM = Path("models/hf/hhem-2.1-open")


@pytest.fixture(scope="module")
def verifier():
    pytest.importorskip("torch")
    if not HHEM.is_dir() or not Path("models/hf/flan-t5-base").is_dir():
        pytest.skip("HHEM or FLAN-T5-base weights not present")
    from precedent.ml.verify import Verifier

    return Verifier()


def test_hhem_separates_supported_from_invented_claims(verifier):
    premise = (
        "The approved release window for Atlas checkout is Tuesday 10:00. It replaced "
        "Friday 18:00 because customer acceptance criteria changed."
    )
    good, invented = verifier.scores(
        premise,
        [
            "Atlas checkout releases on Tuesday 10:00.",
            "The CEO changed the window to cut costs.",
        ],
    )
    assert good > 0.8 and invented < 0.1
