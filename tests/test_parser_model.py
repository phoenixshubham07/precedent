"""Question parser: hybrid policy (with a fake model, always runs), target format, data
splits, and the real fine-tuned model (only when its weights and torch are present)."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest

from precedent.answer import ask, parse_question
from precedent.ml.parser_data import (
    TEST_PROJECTS,
    build_dataset,
    load_templates,
    parse_target,
    target_string,
    valid_template,
)
from precedent.ml.parser_model import ParseResult, T5Parser


class FakeModel:
    def __init__(self, result: ParseResult | Exception) -> None:
        self.result = result

    def parse(self, question, projects, vocabulary):
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_valid_model_reading_wins(real):
    _, corpus, ledger = real
    m = FakeModel(
        ParseResult("P002", "retention period", datetime(2026, 8, 9), "as_of", valid=True)
    )
    p = parse_question("how long do we keep beacon data, as of 9 Aug", corpus, ledger, m)
    assert (p.project_id, p.attribute, p.as_of) == (
        "P002",
        "retention period",
        datetime(2026, 8, 9),
    )
    assert "parsed by fine-tuned FLAN-T5" in p.notes


def test_invalid_model_reading_falls_back_to_rules(real):
    _, corpus, ledger = real
    m = FakeModel(ParseResult(None, None, None, None, valid=False))
    p = parse_question("release window for Atlas checkout", corpus, ledger, m)
    assert (p.project_id, p.attribute) == ("P001", "release window")
    assert any("rules" in n for n in p.notes)


def test_model_crash_never_breaks_an_answer(real):
    _, corpus, ledger = real
    a = ask(
        "launch window for Atlas checkout",  # a synonym, so the rules are not confident
        corpus,
        ledger,
        "Staff",
        "2026-08-12",
        model=FakeModel(RuntimeError("CUDA out of memory")),
    )
    assert a.state.current.value == "Tuesday 10:00"
    assert any("unavailable" in n for n in a.parsed.notes)


def test_exact_questions_skip_the_model(real):
    _, corpus, ledger = real
    boom = FakeModel(AssertionError("model must not be called"))
    p = parse_question("release window for Atlas checkout", corpus, ledger, boom)
    assert p.confident and p.project_id == "P001"
    assert any("model not needed" in n for n in p.notes)
    for unsure in (
        "launch window for Atlas checkout",  # synonym
        "release window for atlas chekout",  # typo
        "release window for Atlas checkout on 6 Aug",
    ):  # unread date phrase
        assert not parse_question(unsure, corpus, ledger).confident, unsure


def test_attribute_the_project_does_not_track_is_corrected(real):
    _, corpus, ledger = real
    m = FakeModel(ParseResult("P001", "pilot size", None, "current", valid=True))
    a = ask("atlas checkout?", corpus, ledger, "Staff", "2026-08-12", model=m)
    assert a.state.attribute == "release window"
    assert a.state.current.value == "Tuesday 10:00"


def test_access_still_applies_whatever_the_model_reads(real):
    _, corpus, ledger = real
    m = FakeModel(ParseResult("P005", "support coverage", None, "current", valid=True))
    a = ask("anything", corpus, ledger, "Staff", "2026-08-24", model=m)
    assert a.status == "access_denied"


def test_target_round_trip():
    t = target_string("Atlas checkout", "release window", "2026-08-06", "as_of")
    assert parse_target(t) == {
        "project": "Atlas checkout",
        "attribute": "release window",
        "date": "2026-08-06",
        "intent": "as_of",
    }
    assert parse_target(target_string("none", "none", None, "current"))["project"] is None


def test_validate_maps_names_and_rejects_unknowns(real):
    _, corpus, ledger = real
    ok = T5Parser.validate(
        "project=reef alerts; attribute=export format; date=2026-08-19; intent=as_of",
        corpus.projects,
        ledger.vocabulary,
    )
    assert ok.valid and ok.project_id == "P018" and ok.as_of == datetime(2026, 8, 19, 23, 59)
    bad = T5Parser.validate(
        "project=Moon base; attribute=gravity; date=soon; intent=current",
        corpus.projects,
        ledger.vocabulary,
    )
    assert not bad.valid and bad.project_id is None and bad.attribute is None


def test_template_validation():
    assert valid_template("What is {attribute} for {project}?", "current")
    assert not valid_template("What is {attribute}?", "current")
    assert not valid_template("{project} {attribute} {colour}", "current")
    assert valid_template("{project} {attribute} on {date}", "as_of")


def test_test_split_uses_only_unseen_projects_and_templates(real):
    _, corpus, ledger = real
    attrs = {p: ledger.attributes[p][0] for p in corpus.projects}
    splits = build_dataset(corpus.projects, attrs, load_templates())
    train_templates = {e.template for e in splits["train"]}
    assert all(e.project_id in TEST_PROJECTS for e in splits["test"])
    assert not {e.template for e in splits["test"]} & train_templates
    assert all(e.project_id not in TEST_PROJECTS for e in splits["train"] if e.project_id != "-")


MODEL_DIR = Path(os.environ.get("PRECEDENT_TEST_PARSER_MODEL", "models/parser-flan-t5-base"))


@pytest.fixture(scope="module")
def t5():
    pytest.importorskip("torch")
    if not MODEL_DIR.is_dir():
        pytest.skip("trained parser weights not present")
    return T5Parser(MODEL_DIR)


@pytest.mark.parametrize(
    ("question", "project", "attribute", "date"),
    [
        ("how long do we keep data for beacon analytics?", "P002", "retention period", None),
        ("Who signs off for Quartz export these days", "P017", "approval owner", None),
        (
            "what was tidal's fallback behaviour on 2 Oct 2026",
            "P020",
            "fallback policy",
            "2026-10-02",
        ),
        (
            "launch window for kite delivery as of 6th September",
            "P011",
            "release window",
            "2026-09-06",
        ),
    ],
)
def test_trained_model_on_unseen_phrasings(t5, real, question, project, attribute, date):
    _, corpus, ledger = real
    r = t5.parse(question, corpus.projects, ledger.vocabulary)
    assert (r.project_id, r.attribute) == (project, attribute), r.raw
    assert (r.as_of.strftime("%Y-%m-%d") if r.as_of else None) == date, r.raw


def test_grounding_rejects_invented_project_names(real):
    _, corpus, ledger = real
    q = "What's the current approved value for pilot size in Pine CRM?"
    invented = T5Parser.validate(
        "project=Pepper CRM; attribute=pilot size; date=none; intent=current",
        corpus.projects,
        ledger.vocabulary,
        q,
    )
    assert invented.project_id is None and not invented.valid
    assert any("kept only" in n for n in invented.notes)
    typo = T5Parser.validate(
        "project=reef alrets; attribute=export format; date=none; intent=why",
        corpus.projects,
        ledger.vocabulary,
        "why was the export format for reef alrets changed?",
    )
    assert typo.project_id == "P018"


def test_possessive_project_id(real):
    from precedent.ml.parser_model import resolve_project

    _, corpus, _ = real
    assert resolve_project("p017s", corpus.projects, []) == "P017"
    assert resolve_project("P999", corpus.projects, []) is None
