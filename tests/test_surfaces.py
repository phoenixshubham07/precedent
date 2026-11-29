"""API, CLI and benchmark harness."""

import csv
import json

from fastapi.testclient import TestClient

from precedent import __version__
from precedent.api import app
from precedent.benchmark import load_queries, run
from precedent.cli import main

client = TestClient(app)


def test_ops_endpoints():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json()["dataset"]["documents"] == 100
    assert client.get("/version").json() == {"version": __version__}


def test_ask_endpoint():
    r = client.post(
        "/api/v1/ask",
        json={
            "question": "What is the current approved release window for Atlas checkout, and why did it change?",
            "role": "Staff",
            "as_of": "2026-08-12T09:00:00",
        },
    )
    body = r.json()
    assert r.status_code == 200
    assert body["state"]["value"] == "Tuesday 10:00"
    assert body["state"]["sources"] == ["D003", "N001"]


def test_ask_unknown_role_is_422():
    r = client.post("/api/v1/ask", json={"question": "Atlas checkout?", "role": "Intern"})
    assert r.status_code == 422


def test_projects_and_state():
    projects = client.get("/api/v1/projects", params={"role": "Staff"}).json()
    assert len(projects) == 20 and projects[0]["attributes"] == ["release window"]
    ember = next(p for p in projects if p["project_id"] == "P005")
    assert ember == {
        "project_id": "P005",
        "name": "Ember mobile",
        "accessible": False,
        "attributes": [],
    }
    manager = client.get("/api/v1/projects", params={"role": "Manager"}).json()
    assert next(p for p in manager if p["project_id"] == "P005")["attributes"] == [
        "support coverage"
    ]
    assert client.get("/api/v1/projects", params={"role": "Robot"}).status_code == 422
    s = client.get(
        "/api/v1/projects/P001/state", params={"role": "Staff", "as_of": "2026-08-06T12:00"}
    ).json()
    assert s["value"] == "Friday 18:00"


def test_workbook_endpoint_follows_the_access_view():
    def counts(role):
        body = client.get("/api/v1/workbook", params={"role": role}).json()
        assert body["role"] == role
        return {s["name"]: len(s["rows"]) for s in body["sheets"]}

    manager, staff, external = counts("Manager"), counts("Staff"), counts("External")
    assert manager == {
        "Projects": 20,
        "People": 30,
        "Documents": 100,
        "Messages": 500,
        "Meetings": 20,
        "Tasks": 50,
        "Access_Rules": 3,
    }
    assert (staff["Documents"], staff["Messages"], staff["Meetings"], staff["Tasks"]) == (
        80,
        400,
        16,
        40,
    )
    assert external["Documents"] == external["Messages"] == external["Tasks"] == 0
    docs = next(
        s
        for s in client.get("/api/v1/workbook", params={"role": "Staff"}).json()["sheets"]
        if s["name"] == "Documents"
    )
    assert docs["columns"][0] == "doc_id" and docs["columns"][-1] == "body"
    assert all(row[docs["columns"].index("visibility")] == "Internal" for row in docs["rows"])


def test_record_endpoint_hides_existence_of_restricted_records():
    assert client.get("/api/v1/records/D003", params={"role": "Staff"}).status_code == 200
    hidden = client.get("/api/v1/records/D023", params={"role": "Staff"})
    missing = client.get("/api/v1/records/D999", params={"role": "Staff"})
    assert hidden.status_code == missing.status_code == 404
    assert hidden.json() == missing.json()
    assert client.get("/api/v1/records/D023", params={"role": "Manager"}).status_code == 200


def test_benchmark_on_jury_style_csv(real, tmp_path):
    _, corpus, ledger = real
    p = tmp_path / "jury.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["query_id", "viewer_role", "question", "as_of"])
        w.writerow(
            [
                "J1",
                "Manager",
                "What was the approved fallback policy for Tidal releases?",
                "2026-10-02 09:00",
            ]
        )
        w.writerow(
            ["J2", "Staff", "What is the fallback policy for Tidal releases?", "2026-10-09 09:00"]
        )
        w.writerow(["J3", "Robot", "Atlas checkout?", "2026-10-09 09:00"])
    results = run(corpus, ledger, load_queries(p))
    assert results[0].answer.state.current.value == "manual review"
    assert results[1].answer.status == "access_denied"
    assert results[2].error and "Robot" in results[2].error


def test_cli_ask_and_benchmark(tmp_path, capsys):
    assert (
        main(
            [
                "ask",
                "release window for Atlas checkout?",
                "--role",
                "Staff",
                "--as-of",
                "2026-08-12",
            ]
        )
        == 0
    )
    assert "Tuesday 10:00" in capsys.readouterr().out
    assert main(["ask", "Atlas checkout?", "--role", "Staff", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "answered"
    assert main(["benchmark", "--out", str(tmp_path), "--self-check"]) == 0
    out = capsys.readouterr().out
    assert "Queries run:   14" in out and "900/900" in out
    assert main(["ask", "x", "--role", "Robot"]) == 1
