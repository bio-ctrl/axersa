from datetime import date, datetime, timezone

from fastapi.testclient import TestClient

from axersa.api import create_app
from axersa.config import Settings


def make_client(tmp_path):
    app = create_app(Settings(ledger_path=tmp_path / "api.sqlite3", demo_enabled=False))
    return TestClient(app)


def test_additive_metabolic_routes_and_coverage_score(tmp_path):
    with make_client(tmp_path) as client:
        stamp = datetime(2027, 1, 1, 8, tzinfo=timezone.utc).isoformat()
        glucose = client.post("/api/metabolic/glucose", json={
            "event_id": "api-glucose-001", "subject_id": "subject-api",
            "timestamp": stamp, "glucose_mg_dl": 117, "source": "demo",
        })
        assert glucose.status_code == 200
        biometric = client.post("/api/metabolic/biometrics", json={
            "subject_id": "subject-api", "summary_date": "2027-01-01",
            "hrv_ms": 48, "resting_heart_rate_bpm": 60,
            "sleep_score": 82, "sleep_minutes": 420, "strain_score": 35,
            "source": "demo",
        })
        assert biometric.status_code == 200
        ambient = client.post("/api/ambient/events", json={
            "event_id": "api-ambient-001", "subject_id": "subject-api",
            "timestamp": stamp, "raw_text": "Breakfast was logged at 8 AM.",
            "consent_confirmed": True, "allow_external_processing": False,
        })
        assert ambient.status_code == 200
        assert ambient.json()["event"]["category"] == "meal"

        score = client.get(
            "/api/metabolic/score",
            params={"subject_id": "subject-api", "score_date": "2027-01-01"},
        )
        assert score.status_code == 200
        assert 0 <= score.json()["overall_score"] <= 100
        assert "not a measure of health" in score.json()["score_basis"]
        assert client.get("/api/ambient/events", params={"subject_id": "subject-api"}).json()["count"] == 1
        assert client.get("/api/ledger/verify").json()["valid"] is True


def test_ambient_note_requires_explicit_consent(tmp_path):
    with make_client(tmp_path) as client:
        response = client.post("/api/ambient/events", json={
            "subject_id": "subject-api",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "raw_text": "I went for a walk.",
            "consent_confirmed": False,
        })
        assert response.status_code == 422


def test_ambient_raw_text_is_not_written_to_immutable_audit_payload(tmp_path):
    secret_note = "private note contents should not enter the audit payload"
    with make_client(tmp_path) as client:
        response = client.post("/api/ambient/events", json={
            "subject_id": "subject-api",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "raw_text": secret_note,
            "consent_confirmed": True,
        })
        assert response.status_code == 200
        ledger = client.get("/api/ledger").json()["events"]
        serialized = str([event["payload"] for event in ledger])
        assert secret_note not in serialized

def test_daily_score_also_reads_existing_telemetry_ingestion(tmp_path):
    with make_client(tmp_path) as client:
        stamp = datetime(2027, 1, 1, 8, tzinfo=timezone.utc).isoformat()
        cgm = client.post("/api/ingest/cgm/custom", json={
            "event_id": "legacy-glucose-001", "subject_id": "legacy-subject",
            "timestamp": stamp, "glucose_mg_dl": 115,
        })
        assert cgm.status_code == 200
        wearable = client.post("/api/ingest/wearable", json={
            "event_id": "legacy-wearable-001", "subject_id": "legacy-subject",
            "timestamp": stamp, "source": "demo", "hrv_ms": 48,
            "resting_heart_rate_bpm": 61, "sleep_minutes": 420, "strain_score": 33,
        })
        assert wearable.status_code == 200
        score = client.get(
            "/api/metabolic/score",
            params={"subject_id": "legacy-subject", "score_date": "2027-01-01"},
        ).json()
        assert score["components"]["glucose_coverage"] > 0
        assert score["components"]["biometric_coverage"] > 0

