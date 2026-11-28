"""Token mode: the role comes from a signed token, never from what the caller claims."""

from __future__ import annotations

import base64
import json
from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from precedent import auth
from precedent.api import app
from precedent.cli import main

SECRET = "s" * 48
client = TestClient(app)
ASK = {"question": "support coverage for Ember mobile", "as_of": "2026-08-24T09:00:00"}


@pytest.fixture
def token_mode(monkeypatch):
    monkeypatch.setenv(auth.AUTH_MODE_ENV, "token")
    monkeypatch.setenv(auth.SECRET_ENV, SECRET)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_demo_mode_is_the_default():
    assert auth.mode() == "demo"
    assert client.get("/ready").json()["auth"] == "demo"


def test_role_comes_from_the_token(token_mode):
    staff = auth.issue_token("Staff", "alice@example.com")
    manager = auth.issue_token("Manager", "bob@example.com")
    r = client.post("/api/v1/ask", json=ASK, headers=bearer(staff))
    assert r.status_code == 200 and r.json()["status"] == "access_denied"
    r = client.post("/api/v1/ask", json=ASK, headers=bearer(manager))
    assert r.json()["state"]["value"] == "24-hour coverage"


def test_claiming_a_different_role_is_forbidden(token_mode):
    staff = auth.issue_token("Staff", "alice@example.com")
    r = client.post("/api/v1/ask", json={**ASK, "role": "Manager"}, headers=bearer(staff))
    assert r.status_code == 403
    r = client.get("/api/v1/projects", params={"role": "Manager"}, headers=bearer(staff))
    assert r.status_code == 403
    r = client.get("/api/v1/projects", params={"role": "staff"}, headers=bearer(staff))
    assert r.status_code == 200  # matching claim, any case, is fine


def test_missing_or_bad_tokens_are_rejected(token_mode):
    assert client.post("/api/v1/ask", json={**ASK, "role": "Manager"}).status_code == 401
    r = client.get("/api/v1/records/D003", headers=bearer("not-a-token"))
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    expired = auth.issue_token("Manager", "bob", ttl=timedelta(minutes=-10))
    assert client.post("/api/v1/ask", json=ASK, headers=bearer(expired)).status_code == 401
    forged = jwt.encode(
        {"sub": "eve", "role": "Manager", "exp": 4102444800}, "x" * 48, algorithm="HS256"
    )
    assert client.post("/api/v1/ask", json=ASK, headers=bearer(forged)).status_code == 401


def test_tampered_payload_is_rejected(token_mode):
    header, _, sig = auth.issue_token("Staff", "alice").split(".")
    payload = (
        base64.urlsafe_b64encode(
            json.dumps({"sub": "alice", "role": "Manager", "exp": 4102444800}).encode()
        )
        .rstrip(b"=")
        .decode()
    )
    tampered = f"{header}.{payload}.{sig}"
    assert client.post("/api/v1/ask", json=ASK, headers=bearer(tampered)).status_code == 401


def test_unsigned_alg_none_token_is_rejected(token_mode):
    none_token = jwt.encode(
        {"sub": "eve", "role": "Manager", "exp": 4102444800}, None, algorithm="none"
    )
    assert client.post("/api/v1/ask", json=ASK, headers=bearer(none_token)).status_code == 401


def test_weak_or_missing_secret_fails_closed(monkeypatch):
    monkeypatch.setenv(auth.AUTH_MODE_ENV, "token")
    monkeypatch.setenv(auth.SECRET_ENV, "short")
    r = client.post("/api/v1/ask", json={**ASK, "role": "Staff"}, headers=bearer("x.y.z"))
    assert r.status_code == 503


def test_cli_issues_valid_tokens(token_mode, capsys):
    assert main(["token", "--role", "manager", "--subject", "bob@example.com"]) == 0
    claims = auth.verify(capsys.readouterr().out.strip())
    assert claims["role"] == "Manager" and claims["sub"] == "bob@example.com"
    assert main(["token", "--role", "Superuser", "--subject", "x"]) == 1
