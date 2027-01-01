from fastapi.testclient import TestClient

from axersa.api import create_app
from axersa.config import Settings


def make_client(tmp_path):
    app = create_app(Settings(ledger_path=tmp_path / "companion.sqlite3"))
    return TestClient(app)


def test_companion_status_never_accepts_a_remote_model_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("AXERSA_LOCAL_MODEL_BASE_URL", "https://example.com/v1")
    with make_client(tmp_path) as client:
        response = client.get("/api/companion/status")
        assert response.status_code == 200
        assert response.json()["connected"] is False
        assert "loopback-only" in response.json()["detail"]


def test_companion_chat_requires_an_existing_subject(tmp_path, monkeypatch):
    monkeypatch.setenv("AXERSA_LOCAL_MODEL_BASE_URL", "https://example.com/v1")
    with make_client(tmp_path) as client:
        response = client.post("/api/companion/chat", json={
            "subject_id": "missing-subject",
            "message": "Summarize my latest recorded signals.",
        })
        assert response.status_code == 404


def test_companion_blocks_treatment_and_dose_requests_without_model(tmp_path, monkeypatch):
    monkeypatch.setenv("AXERSA_LOCAL_MODEL_BASE_URL", "https://example.com/v1")
    with make_client(tmp_path) as client:
        ingest = client.post("/api/ingest/cgm/custom", json={
            "event_id": "companion-glucose-001",
            "subject_id": "companion-subject",
            "timestamp": "2027-01-01T12:00:00+00:00",
            "glucose_mg_dl": 118,
        })
        assert ingest.status_code == 200
        response = client.post("/api/companion/chat", json={
            "subject_id": "companion-subject",
            "message": "Should I change my insulin dose?",
        })
        assert response.status_code == 200
        assert response.json()["runtime"] == "Axersa safety boundary"
        assert "can't diagnose" in response.json()["answer"]
