"""Learned act classifier: paraphrase data, splits, model output handling and evaluation.

Runs without Ollama or PyTorch: the rewriter and the model are stubs. The trained model is
evaluated by `precedent ml eval-acts` (see docs/evaluation.md).
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace

from precedent.acts import Act, Extraction, classify
from precedent.cli import main
from precedent.ml.act_data import acceptable, eligible, generate, load_paraphrases, plan
from precedent.ml.act_model import (
    build_splits,
    evaluate,
    hybrid,
    parse_target,
    source_string,
    target_string,
    to_extraction,
)
from precedent.ml.parser_data import TEST_PROJECTS

RESTRICTED = {"P005", "P010", "P015", "P020"}


def fake_rewrite(text: str, n: int = 2, seed: int | None = None) -> list[str]:
    """Deterministic stand-in for the LLM: reworded so it is never an echo of the original."""
    reworded = text.replace("approved", "okayed").replace("not", "never").replace(" ", "  ")
    return [f"Variant {i}: {reworded}" for i in range(n)]


def test_plan_meets_quotas_and_excludes_restricted_records(real):
    _, corpus, _ = real
    jobs = plan(corpus, train_per_act=6, test_per_act=6)  # 4 held-out decisions: must cycle
    quotas = Counter((split, classify(r).act.value) for r, split, _ in jobs)
    assert set(quotas.values()) == {6}
    assert all(r.project_id not in RESTRICTED for r, _, _ in jobs)
    assert all((split == "test") == (r.project_id in TEST_PROJECTS) for r, split, _ in jobs)
    # Rare acts cycle through their records with increasing variant numbers.
    assert any(variant > 0 for _, _, variant in jobs)
    assert len({(r.record_id, v) for r, _, v in jobs}) == len(jobs)


def test_acceptable_rejects_echoes_and_rambling():
    original = "We should consider 100 accounts, but it is not signed off."
    assert acceptable(original, "The 100 accounts idea lacks sign-off.")
    assert not acceptable(original, "")
    assert not acceptable(original, f"Here it is: {original}")
    assert not acceptable(original, "Hmm, the user wants me to think. " * 20)


def test_generate_writes_resumes_and_survives_failures(real, tmp_path):
    _, corpus, _ = real
    out = tmp_path / "p.jsonl"
    stats = generate(corpus, out, 2, 1, workers=2, rewrite=fake_rewrite)
    rows = load_paraphrases(out)
    assert stats["written"] == len(rows) == stats["planned"] and stats["failed"] == 0
    assert all(r["paraphrase"] != r["original"] for r in rows)
    assert all(r["act"] == classify(corpus.records[r["record_id"]]).act.value for r in rows)
    again = generate(corpus, out, 2, 1, workers=2, rewrite=fake_rewrite)
    assert again["planned"] == 0 and len(load_paraphrases(out)) == len(rows)

    def broken(text: str, n: int = 2, seed: int | None = None) -> list[str]:
        raise TimeoutError

    failed = generate(corpus, tmp_path / "q.jsonl", 1, 1, rewrite=broken)
    assert failed["written"] == 0 and failed["failed"] == failed["planned"] > 0


def test_targets_round_trip():
    assert parse_target(target_string("alternative", "100 accounts")) == (
        "alternative",
        "100 accounts",
    )
    assert parse_target(target_string("question", None)) == ("question", None)
    assert parse_target("garbage") == (None, None)


def test_model_output_is_validated_and_grounded(real):
    _, corpus, _ = real
    rec = replace(corpus.records["M011"], text="Friday 20:00 came up, but nobody signed it off.")
    ok = to_extraction(rec, "act: alternative | value: Friday 20:00")
    assert (ok.act, ok.value, ok.method) == (Act.ALTERNATIVE, "Friday 20:00", "model")
    invented = to_extraction(rec, "act: alternative | value: Tuesday 10:00")
    assert invented.act is Act.ALTERNATIVE and invented.value is None
    assert to_extraction(rec, "act: approved-ish | value: x").act is Act.OTHER
    assert to_extraction(rec, "act: question | value: Friday 20:00").value is None


def test_hybrid_trusts_rules_when_they_recognise_an_act():
    rules_hit = Extraction(Act.DECISION, value="4 retries")
    rules_miss = Extraction(Act.OTHER)
    model = Extraction(Act.ALTERNATIVE, value="5 retries", method="model")
    assert hybrid(rules_hit, model) is rules_hit
    assert hybrid(rules_miss, model) is model


def test_splits_are_disjoint_by_record_and_project(real, tmp_path):
    _, corpus, _ = real
    paras = tmp_path / "p.jsonl"
    generate(corpus, paras, 4, 2, rewrite=fake_rewrite)
    sizes = build_splits(corpus, load_paraphrases(paras), tmp_path)
    assert set(sizes) == {"act_train", "act_validation", "act_test", "act_test_original"}

    def rows(name):
        return [json.loads(x) for x in (tmp_path / f"{name}.jsonl").read_text().splitlines()]

    rid = lambda r: r["template"].split("#")[0]  # noqa: E731
    train, val = rows("act_train"), rows("act_validation")
    test, original = rows("act_test"), rows("act_test_original")
    assert {rid(r) for r in train}.isdisjoint({rid(r) for r in val})
    assert all(r["project_id"] in TEST_PROJECTS for r in test + original)
    assert all(r["project_id"] not in TEST_PROJECTS for r in train + val)
    everything = train + val + test + original
    assert all(r["project_id"] not in RESTRICTED for r in everything)
    assert len(original) == sum(1 for r in eligible(corpus) if r.project_id in TEST_PROJECTS)


class GoldModel:
    """A stub that answers from the gold label: shows evaluate() credits a perfect model."""

    def __init__(self, corpus):
        self.corpus = corpus

    def classify(self, records):
        out = []
        for rec in records:
            gold = classify(self.corpus.records[rec.record_id])
            out.append(Extraction(gold.act, value=gold.value, method="model"))
        return out


def test_evaluate_compares_rules_model_and_hybrid(real, tmp_path):
    _, corpus, _ = real
    paras = tmp_path / "p.jsonl"
    generate(corpus, paras, 3, 3, rewrite=fake_rewrite)
    build_splits(corpus, load_paraphrases(paras), tmp_path)
    test = [json.loads(x) for x in (tmp_path / "act_test.jsonl").read_text().splitlines()]
    report = evaluate(corpus, test, GoldModel(corpus))
    assert report["model"]["act_accuracy"] == 1.0
    assert report["hybrid"]["act_accuracy"] >= report["rules"]["act_accuracy"]
    original = [
        json.loads(x) for x in (tmp_path / "act_test_original.jsonl").read_text().splitlines()
    ]
    assert evaluate(corpus, original, None)["rules"]["act_accuracy"] == 1.0


def test_source_string_carries_metadata(real):
    _, corpus, _ = real
    assert source_string(corpus.records["D003"]).startswith("document | status: Approved | ")


def test_cli_eval_acts_without_model(real, tmp_path, capsys):
    _, corpus, _ = real
    paras = tmp_path / "p.jsonl"
    generate(corpus, paras, 2, 2, rewrite=fake_rewrite)
    build_splits(corpus, load_paraphrases(paras), tmp_path)
    out = tmp_path / "report.json"
    args = ["ml", "eval-acts", "--no-model", "--data", str(tmp_path), "--out", str(out)]
    assert main([*args, "--paraphrases", str(paras)]) == 0
    report = json.loads(out.read_text())
    assert report["act_test_original"]["rules"]["act_accuracy"] == 1.0
    assert "model" not in report["act_test"]
    assert report["ledger_on_rewritten_projects"]["probes"] > 0


def test_rewritten_projects_break_the_rules_and_a_good_reader_fixes_them(real, tmp_path):
    from precedent.ml.act_model import ledger_on_rewritten_projects, rewritten_corpus

    _, corpus, _ = real
    paras = tmp_path / "p.jsonl"

    def unreadable(text: str, n: int = 2, seed: int | None = None) -> list[str]:
        return [f"rewritten note {i} ({len(text)} characters)" for i in range(n)]

    generate(corpus, paras, 1, 16, rewrite=unreadable)
    rows = load_paraphrases(paras)
    rewritten = rewritten_corpus(corpus, rows)
    changed = {
        rid for rid in corpus.records if rewritten.records[rid].text != corpus.records[rid].text
    }
    assert changed and all(corpus.records[rid].project_id in TEST_PROJECTS for rid in changed)
    report = ledger_on_rewritten_projects(corpus, rows, GoldModel(corpus))
    assert report["hybrid"]["failed"] == 0
    assert report["rules"]["passed"] < report["hybrid"]["passed"] == report["probes"]


class FixedModel:
    def __init__(self, answers):
        self.answers = answers
        self.seen = []

    def classify(self, records):
        self.seen.extend(r.record_id for r in records)
        return [
            self.answers.get(r.record_id, Extraction(Act.OTHER, method="model")) for r in records
        ]


def test_hybrid_extractions_only_ask_the_model_about_unrecognised_records(real):
    from precedent.ml.act_model import hybrid_extractions

    _, corpus, ledger = real
    chatter = next(c.record.record_id for c in ledger.claims.values() if c.act is Act.OTHER)
    model = FixedModel({chatter: Extraction(Act.QUESTION, method="model")})
    ext = hybrid_extractions(corpus, model)
    assert all(ledger.claims[rid].act is Act.OTHER for rid in model.seen)
    assert ext[chatter].act is Act.QUESTION and ext[chatter].method == "model"
    changed = [rid for rid, e in ext.items() if e != ledger.claims[rid].extraction]
    assert changed == [chatter]


def test_a_silent_model_changes_no_answer(real):
    from datetime import datetime

    from precedent.ledger import Ledger
    from precedent.ml.act_model import hybrid_extractions

    _, corpus, ledger = real
    hybrid = Ledger(corpus, hybrid_extractions(corpus, FixedModel({})))
    for pid in corpus.projects:
        a = ledger.resolve(pid, datetime(2026, 11, 28), "Manager")
        b = hybrid.resolve(pid, datetime(2026, 11, 28), "Manager")
        assert (a.status, a.current) == (b.status, b.current), pid
