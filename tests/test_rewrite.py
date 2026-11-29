"""The rewriter's contract with Ollama, without a model: what is sent, how replies are read,
and what reaches the user when the rewriter fails."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from precedent.answer import compose
from precedent.ml.verify import REWRITE_SCHEMA, Facts, fact_lock, llm_rewrite, parse_rewrite


@pytest.fixture
def fake_ollama():
    """A one-endpoint stand-in for Ollama that records requests and replies with `reply`."""
    seen: list[dict] = []
    state = {"reply": json.dumps({"rewrite": "Atlas checkout ships Tuesday 10:00 (D003)."})}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            seen.append(body)
            out = json.dumps({"message": {"role": "assistant", "content": state["reply"]}})
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(out.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", seen, state
    server.shutdown()


def test_request_is_schema_constrained_and_pins_the_value(fake_ollama):
    url, seen, _ = fake_ollama
    out = llm_rewrite(
        "The window is Tuesday 10:00.", url, "qwen3:4b", approved_value="Tuesday 10:00"
    )
    assert out == "Atlas checkout ships Tuesday 10:00 (D003)."
    body = seen[0]
    assert body["format"] == REWRITE_SCHEMA  # no free text, so no reasoning preamble
    assert body["think"] is False and body["stream"] is False
    assert body["options"]["num_predict"] > 0  # bounded: a runaway reply cannot stall the API
    prompt = body["messages"][0]["content"]
    assert '"Tuesday 10:00"' in prompt and "The window is Tuesday 10:00." in prompt


def test_reply_parsing():
    assert parse_rewrite('{"rewrite": " Plain. "}') == "Plain."
    assert parse_rewrite("<think>x</think>Plain text reply.") == "Plain text reply."
    assert parse_rewrite('{"other": 1}') == ""  # empty: verification then rejects it
    assert parse_rewrite('{"rewrite": 3}') == ""
    assert parse_rewrite("[1, 2]") == "[1, 2]"


def test_present_tense_replace_counts_as_marking_a_value_not_current():
    facts = Facts("90 days", ("30 days",))
    s = ["Beacon analytics keeps data 90 days.", "It was approved to replace 30 days (D007)."]
    assert fact_lock(s, facts) == []


def test_core_answer_leaves_the_lists_to_the_structured_view():
    from precedent.backend import InMemoryBackend

    _, ledger = InMemoryBackend().view("Staff")
    state = ledger.resolve("P001", datetime(2026, 11, 29), "Staff")
    full, core = compose(state), compose(state, full=False)
    assert "Not approved" in full and "Outdated values" in full
    assert "Not approved" not in core and "Outdated values" not in core
    assert full.startswith(core.removesuffix("."))
    assert state.current.value in core and "Sources:" in core


def test_api_returns_the_cited_answer_when_the_rewriter_is_down(monkeypatch):
    """With no Ollama listening, /ask still answers; the rewrite block says why it is absent."""
    from fastapi.testclient import TestClient

    from precedent import api, service

    monkeypatch.setenv("PRECEDENT_OLLAMA_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(service, "answer_verifier", lambda wait=False: object())
    client = TestClient(api.app)
    r = client.post(
        "/api/v1/ask",
        json={"question": "release window for Atlas checkout?", "role": "Staff", "rewrite": True},
    )
    assert r.status_code == 200
    body = r.json()
    assert "Tuesday 10:00" in body["answer"]
    assert body["rewrite"]["verified"] is False
    assert body["rewrite"]["reason"].startswith("rewriter unavailable")
