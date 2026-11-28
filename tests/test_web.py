"""Endpoints behind the web UI, and the UI assets themselves."""

from fastapi.testclient import TestClient

from precedent.api import app

client = TestClient(app)


def test_ui_is_served_without_external_assets():
    page = client.get("/")
    assert page.status_code == 200
    assert "<title>Precedent</title>" in page.text
    for asset in ("/app.js", "/app.css"):
        assert client.get(asset).status_code == 200
    # The demo must work offline: no CDN or remote resources.
    for text in (page.text, client.get("/app.js").text, client.get("/app.css").text):
        assert "http://" not in text and "https://" not in text


def test_ui_never_renders_api_text_as_html():
    js = client.get("/app.js").text
    assert "innerHTML" not in js and "outerHTML" not in js and "insertAdjacentHTML" not in js


def test_api_routes_still_win_over_static_mount():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/v1/projects", params={"role": "Staff"}).status_code == 200


def test_events_for_timeline():
    body = client.get("/api/v1/projects/P001/events", params={"role": "Staff"}).json()
    assert body["accessible"] is True
    acts = {e["record_id"]: e["act"] for e in body["events"]}
    assert (
        acts["D003"] == "revision"
        and acts["N001"] == "confirmation"
        and acts["D004"] == "alternative"
    )
    assert all(e["timestamp"] for e in body["events"])
    times = [e["timestamp"] for e in body["events"]]
    assert times == sorted(times)


def test_events_hidden_for_project_role_cannot_open():
    body = client.get("/api/v1/projects/P005/events", params={"role": "Staff"}).json()
    assert body == {"project_id": "P005", "accessible": False, "events": []}
    assert client.get("/api/v1/projects/P999/events", params={"role": "Staff"}).status_code == 404


def test_roles_endpoint_never_offers_more_privileged_roles():
    def names(role):
        return [r["role"] for r in client.get("/api/v1/roles", params={"role": role}).json()]

    assert names("External") == ["External"]
    assert names("Staff") == ["External", "Staff"]
    assert names("Manager") == ["External", "Staff", "Manager"]
    assert client.get("/api/v1/roles", params={"role": "Robot"}).status_code == 422


def test_state_includes_composed_answer():
    s = client.get(
        "/api/v1/projects/P001/state", params={"role": "Staff", "as_of": "2026-08-06T12:00"}
    ).json()
    assert s["value"] == "Friday 18:00"
    assert s["answer"].startswith("As of 2026-08-06 12:00, the approved release window")
