from datetime import datetime, timezone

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
            "timestamp": datetime.now(timezone.utc).isoformat(),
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
        interpretation = client.post("/api/companion/chat", json={
            "subject_id": "companion-subject",
            "message": "Is this glucose reading safe?",
        })
        assert interpretation.status_code == 200
        assert interpretation.json()["runtime"] == "Axersa safety boundary"



def test_companion_uses_only_the_loopback_model_and_reduced_snapshot(tmp_path, monkeypatch):
    calls = []

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            assert kwargs.get("trust_env") is False

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url, json):
            calls.append((url, json))
            return FakeResponse({
                "choices": [{"message": {"content": "I found a glucose record and its source label."}}]
            })

    monkeypatch.setenv("AXERSA_LOCAL_MODEL_BASE_URL", "http://127.0.0.1:8000/v1")
    monkeypatch.setenv("AXERSA_LOCAL_MODEL_ID", "glimmer_1_5")
    monkeypatch.setattr("axersa.companion_api.httpx.AsyncClient", FakeAsyncClient)

    with make_client(tmp_path) as client:
        ingest = client.post("/api/ingest/cgm/custom", json={
            "event_id": "companion-local-glucose-001",
            "subject_id": "companion-local-subject",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "glucose_mg_dl": 118,
        })
        assert ingest.status_code == 200
        response = client.post("/api/companion/chat", json={
            "subject_id": "companion-local-subject",
            "message": "Summarize my latest recorded signals.",
        })

    assert response.status_code == 200
    assert response.json()["runtime"] == "local_model"
    assert len(calls) == 1
    url, payload = calls[0]
    assert url == "http://127.0.0.1:8000/v1/chat/completions"
    assert payload["model"] == "glimmer_1_5"
    assert payload["messages"][0]["role"] == "system"
    assert "insulin" in payload["messages"][0]["content"]
    assert "118" in payload["messages"][1]["content"]
    assert "tool" not in payload
