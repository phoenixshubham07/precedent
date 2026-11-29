"""The preflight walks the demo script; here it runs against the in-process app."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from precedent import api
from precedent.preflight import Check, http_fetch, report, run


def _fetch(client: TestClient):
    def fetch(method: str, path: str, body: dict[str, Any] | None = None):
        r = client.request(method, path, json=body)
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, r.text

    return fetch


def test_every_demo_step_passes_on_the_workbook_backend():
    with TestClient(api.app) as client:
        checks = run(_fetch(client), rewrite=False)
    by_name = {c.name: c for c in checks}
    failed = [c for c in checks if c.mark == "FAIL"]
    assert not failed, failed
    # Unit tests run without models or a database: those are warnings, never failures.
    assert by_name["PostgreSQL backend"].mark == "WARN"
    assert by_name["question parser"].mark == "WARN"
    assert "7 verified rewrite" not in by_name  # skipped when asked
    assert by_name["5 restricted: Staff refused"].ok
    assert by_name["2 evidence profile"].detail == "2 of 12 records match the decision"


def test_report_verdicts():
    ok = Check("a", True, "")
    warn = Check("b", False, "", fatal=False)
    fail = Check("c", False, "")
    assert report([ok])[1] == 0 and "READY: every" in report([ok])[0]
    assert report([ok, warn]) == (report([ok, warn])[0], 0)
    assert "READY, with warnings" in report([ok, warn])[0]
    text, code = report([ok, warn, fail])
    assert code == 1 and "NOT READY" in text


def test_no_server_is_one_clear_failure():
    checks = run(http_fetch("http://127.0.0.1:9", timeout=2))
    assert [c.mark for c in checks] == ["FAIL"]
    assert "start it first" in checks[0].detail
