from fastapi.testclient import TestClient

from aftershock import __version__
from aftershock.api import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_ready_reports_dataset():
    body = client.get("/ready").json()
    assert body["status"] == "ready"
    assert body["dataset"]["components"] == 60


def test_version():
    assert client.get("/version").json() == {"version": __version__}


def test_graph_lists_everything_with_edge_risk():
    body = client.get("/api/v1/graph").json()
    assert len(body["components"]) == 60
    assert len(body["edges"]) == 107
    assert {e["risk"] for e in body["edges"]} == {"High", "Degraded", "Uncertain"}


def test_component_lookup():
    assert client.get("/api/v1/components/S006").json()["name"] == "identity-queue"
    assert client.get("/api/v1/components/S999").status_code == 404


def test_practice_changes():
    changes = client.get("/api/v1/changes").json()
    assert len(changes) == 36
    assert changes[0]["change_id"] == "CH001"


def test_analyze_full_report():
    r = client.post("/api/v1/analyze", json={"component_id": "S006", "change_type": "Unavailable"})
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["exposed"] == 22
    assert body["summary"]["by_risk"] == {"High": 1, "Degraded": 15, "Uncertain": 6}
    assert body["impacts"][0]["risk"] == "High"
    assert body["impacts"][0]["path"][0]["provider_id"] == "S006"
    assert body["mitigations"][0]["edge"]["edge_id"] == "L008"
    assert [s["phase"] for s in body["rollout"]][-1] == "Restore"
    assert body["owners"]


def test_analyze_rule_options_change_the_answer():
    base = {"component_id": "S002", "change_type": "Schema incompatible"}
    literal = {**base, "rules": {"schema_contract": None}}
    a = client.post("/api/v1/analyze", json=base).json()
    b = client.post("/api/v1/analyze", json=literal).json()
    assert b["summary"]["exposed"] == 0
    assert b["first_hop_contracts"] == []
    assert a["first_hop_contracts"] == ["Data"]


def test_analyze_errors_are_client_errors():
    r = client.post("/api/v1/analyze", json={"component_id": "S999", "change_type": "Unavailable"})
    assert r.status_code == 404
    r = client.post("/api/v1/analyze", json={"component_id": "S006", "change_type": "Melted"})
    assert r.status_code == 422
    assert "unknown change type" in r.json()["detail"]
    r = client.post("/api/v1/analyze", json={"component_id": "S006"})
    assert r.status_code == 422


def test_practice_change_analysis_by_id():
    body = client.get("/api/v1/changes/CH013/analysis").json()
    assert body["root"]["component_id"] == "S006"
    assert client.get("/api/v1/changes/CH999/analysis").status_code == 404


def test_openapi_documents_v1():
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/analyze" in paths
