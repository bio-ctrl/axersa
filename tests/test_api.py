import hashlib
import hmac
import json
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from axersa.api import create_app
from axersa.config import Settings


def cgm_payload(event_id="api-cgm-0001", glucose=118):
    return {
        "event_id": event_id,
        "subject_id": "subject-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "glucose_mg_dl": glucose,
        "trend": "flat",
    }


def wearable_payload(event_id="api-wear-0001"):
    return {
        "event_id": event_id,
        "subject_id": "subject-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "apple_watch",
        "heart_rate_bpm": 68,
        "hrv_ms": 47.5,
        "resting_heart_rate_bpm": 59,
        "sleep_minutes": 420,
        "strain_score": 35.5,
    }


def make_client(tmp_path, secret=None):
    app = create_app(Settings(
        ledger_path=tmp_path / "api-ledger.sqlite3",
        demo_enabled=True,
        webhook_secret=secret,
    ))
    return TestClient(app)


def test_health_and_static_dashboard_routes(tmp_path):
    with make_client(tmp_path) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.json()["ledger_integrity"] is True
        home = client.get("/")
        assert home.status_code == 200
        assert "Axersa — Personal Health Intelligence" in home.text
        assert '<div id="root"></div>' in home.text
        assert 'type="module"' in home.text and '/assets/' in home.text and '.js' in home.text
        legacy = client.get("/legacy")
        assert legacy.status_code == 200
        assert 'id="companion"' in legacy.text


def test_cgm_and_wearable_ingestion_and_ledger_inspection(tmp_path):
    with make_client(tmp_path) as client:
        cgm = client.post("/api/ingest/cgm/dexcom", json=cgm_payload())
        assert cgm.status_code == 200
        assert cgm.json()["source"] == "dexcom"

        wearable = client.post("/api/ingest/wearable", json=wearable_payload())
        assert wearable.status_code == 200
        assert wearable.json()["source"] == "apple_watch"

        state = client.get("/api/state").json()["subjects"][0]
        assert state["subject_id"] == "subject-api"
        assert state["wearable"]["hrv_ms"] == 47.5
        assert state["wearable"]["strain_score"] == 35.5
        assert len(client.get("/api/ledger").json()["events"]) >= 4
        assert client.get("/api/ledger/verify").json()["valid"] is True
        assert client.get("/api/fleet").json()["subject_count"] == 1


def test_provider_validation_duplicate_and_unknown_adapter(tmp_path):
    with make_client(tmp_path) as client:
        bad = cgm_payload()
        bad["glucose_mg_dl"] = -1
        assert client.post("/api/ingest/cgm/dexcom", json=bad).status_code == 422
        assert client.post("/api/ingest/cgm/nope", json=cgm_payload()).status_code == 404
        payload = cgm_payload()
        assert client.post("/api/ingest/cgm/abbott", json=payload).status_code == 200
        assert client.post("/api/ingest/cgm/abbott", json=payload).status_code == 409


def test_hmac_required_when_configured(tmp_path):
    secret = "local-test-secret"
    payload = cgm_payload("signed-event-01")
    raw = json.dumps(payload, separators=(",", ":")).encode()
    digest = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    with make_client(tmp_path, secret=secret) as client:
        denied = client.post("/api/ingest/cgm/custom", content=raw)
        assert denied.status_code == 401
        accepted = client.post(
            "/api/ingest/cgm/custom",
            content=raw,
            headers={"Content-Type": "application/json", "X-Axersa-Signature": "sha256=" + digest},
        )
        assert accepted.status_code == 200


def test_demo_stream_is_explicitly_labeled_and_can_stop(tmp_path):
    with make_client(tmp_path) as client:
        started = client.post("/api/demo/start")
        assert started.status_code == 200
        assert started.json()["mode"] == "DEMO — SYNTHETIC SIGNALS"
        client.post("/api/demo/stop")
        events = client.get("/api/ledger").json()["events"]
        assert any(event["source"] == "demo" for event in events)
        assert client.get("/api/config").json()["demo_enabled"] is True


def test_websocket_receives_initial_snapshot_and_live_update(tmp_path):
    with make_client(tmp_path) as client:
        with client.websocket_connect("/ws/live") as websocket:
            initial = websocket.receive_json()
            assert initial["type"] == "snapshot"
            client.post("/api/ingest/cgm/custom", json=cgm_payload("socket-event-01"))
            streamed = websocket.receive_json()
            assert streamed["type"] == "snapshot"
            assert streamed["data"]["subjects"][0]["subject_id"] == "subject-api"
