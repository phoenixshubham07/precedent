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
