"""Honest search: every hit labelled with whether to rely on it, inside the access boundary."""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from precedent.api import app
from precedent.cli import main
from precedent.corpus import Corpus
from precedent.ledger import Ledger
from precedent.search import BM25, search, search_tokens

NOW = datetime(2026, 11, 28)
client = TestClient(app)


def test_hits_carry_their_standing_and_the_decision_in_force(real):
    _, _, ledger = real
    r = search(ledger, "who said friday 20:00 for atlas checkout", "Staff", NOW, 8)
    by_id = {h.record.record_id: h.standing.value for h in r.hits if h.standing}
    assert by_id["M019"] == "unapproved" and by_id["N001"] == "agrees"
    assert [(d.project_id, d.current.value) for d in r.decisions] == [("P001", "Tuesday 10:00")]
    assert r.reliable == sum(1 for v in by_id.values() if v in {"in_force", "agrees"})
    assert r.reliable < len(r.hits)  # the point: most hits are not to be relied on


def test_standing_follows_the_moment_asked(real):
    _, _, ledger = real
    r = search(
        ledger, "atlas checkout release window friday 18:00", "Staff", datetime(2026, 8, 7), 10
    )
    by_id = {h.record.record_id: h.standing for h in r.hits if h.standing}
    assert by_id["D002"].value == "in_force"
    assert all(h.record.timestamp <= datetime(2026, 8, 7) for h in r.hits)
    assert "D003" not in by_id  # not written yet


def test_restricted_records_are_never_searched(real):
    _, _, ledger = real
    staff = search(ledger, "support coverage ember mobile 24-hour", "Staff", NOW, 50)
    assert all(h.record.visibility != "Restricted" for h in staff.hits)
    assert all(d.project_id not in {"P005", "P010", "P015", "P020"} for d in staff.decisions)
    manager = search(ledger, "support coverage ember mobile 24-hour", "Manager", NOW, 50)
    assert any(h.record.project_id == "P005" for h in manager.hits)


def test_scores_reveal_nothing_about_restricted_records(real):
    """Term statistics come only from what the role may read: Staff's results are identical
    whether or not restricted records exist at all."""
    _, corpus, ledger = real
    internal = {k: r for k, r in corpus.records.items() if r.visibility != "Restricted"}
    without = Corpus(
        records=internal,
        projects=corpus.projects,
        people=corpus.people,
        policy=corpus.policy,
        project_levels=corpus.project_levels,
    )
    other = Ledger(without)
    for q in ("support coverage", "release window", "approved retention", "fallback policy"):
        a = search(ledger, q, "Staff", NOW, 20)
        b = search(other, q, "Staff", NOW, 20)
        assert [(h.record.record_id, h.score) for h in a.hits] == [
            (h.record.record_id, h.score) for h in b.hits
        ], q


@pytest.mark.parametrize("q", ["", "   ", "what is the", "?!"])
def test_empty_or_stopword_queries_find_nothing(real, q):
    _, _, ledger = real
    assert search(ledger, q, "Staff", NOW).hits == []


def test_external_finds_nothing(real):
    _, _, ledger = real
    r = search(ledger, "release window atlas checkout", "External", NOW)
    assert r.hits == [] and r.decisions == []


def test_bm25_ranks_and_tokenizes():
    index = BM25({"a": "release window friday", "b": "budget review", "c": "release notes"})
    assert index.search("release window") == ["a", "c"]
    assert search_tokens("What is the release window?") == ["release", "window"]


def test_search_endpoint():
    r = client.get("/api/v1/search", params={"q": "friday 20:00 atlas", "role": "Staff"})
    assert r.status_code == 200
    body = r.json()
    assert body["hits"] and {"standing", "author_name", "project_name"} <= set(body["hits"][0])
    assert body["decisions"][0]["value"] == "Tuesday 10:00"
    assert body["reliable"] < len(body["hits"])


def test_search_endpoint_validates_input():
    assert client.get("/api/v1/search", params={"q": "", "role": "Staff"}).status_code == 422
    assert client.get("/api/v1/search", params={"q": "x" * 501, "role": "Staff"}).status_code == 422
    assert (
        client.get("/api/v1/search", params={"q": "a", "role": "Staff", "limit": 0}).status_code
        == 422
    )
    assert client.get("/api/v1/search", params={"q": "a", "role": "Boss"}).status_code == 422


def test_cli_search(capsys):
    assert main(["search", "friday 20:00 atlas checkout", "--role", "Staff", "--limit", "5"]) == 0
    out = capsys.readouterr().out
    assert "Decision in force, Atlas checkout release window: Tuesday 10:00" in out
    assert "unapproved" in out and "hits can be relied on" in out
    assert main(["search", "atlas", "--role", "Staff", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["role"] == "Staff"
