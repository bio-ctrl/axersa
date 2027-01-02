from datetime import date, datetime, timedelta, timezone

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



def test_explanation_route_reports_rule_basis_and_trajectory_scope(tmp_path):
    with make_client(tmp_path) as client:
        stamp = datetime.now(timezone.utc) - timedelta(minutes=15)
        for index, value in enumerate((100, 110, 120)):
            response = client.post("/api/ingest/cgm/custom", json={
                "event_id": f"explain-cgm-{index:03d}",
                "subject_id": "explain-subject",
                "timestamp": (stamp + timedelta(minutes=index * 5)).isoformat(),
                "glucose_mg_dl": value,
            })
            assert response.status_code == 200
        explanation = client.get(
            "/api/metabolic/explanation", params={"subject_id": "explain-subject"}
        )
        assert explanation.status_code == 200
        body = explanation.json()
        assert body["available"] is True
        assert body["observed_state"] == "GLUCOSE_RISING"
        assert "1.5 or greater" in body["drivers"][0]
        assert "not a medical assessment" in body["scope"]


def test_remote_processing_opt_in_is_not_reported_as_used_when_no_key_exists(tmp_path):
    with make_client(tmp_path) as client:
        response = client.post("/api/ambient/events", json={
            "subject_id": "subject-api",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "raw_text": "I went for a walk.",
            "consent_confirmed": True,
            "allow_external_processing": True,
        })
        assert response.status_code == 200
        event = response.json()["event"]
        assert event["external_processing_requested"] is True
        assert event["external_processing"] is False
        assert event["parser"] == "local_rules"
        ledger = client.get("/api/ledger").json()["events"]
        ambient_audit = next(item for item in ledger if item["event_type"] == "ambient.event.logged")
        assert ambient_audit["payload"]["external_processing_used"] is False


def test_new_glucose_endpoint_updates_original_live_signal_snapshot(tmp_path):
    with make_client(tmp_path) as client:
        stamp = datetime.now(timezone.utc) - timedelta(minutes=15)
        for index, value in enumerate((100, 110, 120)):
            response = client.post("/api/metabolic/glucose", json={
                "event_id": f"new-glucose-{index:03d}",
                "subject_id": "new-endpoint-subject",
                "timestamp": (stamp + timedelta(minutes=index * 5)).isoformat(),
                "glucose_mg_dl": value,
                "source": "libre",
            })
            assert response.status_code == 200
        state = client.get("/api/state").json()["subjects"][0]
        assert state["subject_id"] == "new-endpoint-subject"
        assert state["glucose"]["samples_2h"] == 3
        explanation = client.get(
            "/api/metabolic/explanation",
            params={"subject_id": "new-endpoint-subject"},
        ).json()
        assert explanation["observed_state"] == "GLUCOSE_RISING"



def test_apple_healthkit_sources_are_accepted_by_both_native_upload_routes(tmp_path):
    with make_client(tmp_path) as client:
        stamp = datetime(2027, 1, 1, 8, tzinfo=timezone.utc).isoformat()
        glucose = client.post("/api/metabolic/glucose", json={
            "event_id": "healthkit-glucose-001",
            "subject_id": "healthkit-subject",
            "timestamp": stamp,
            "glucose_mg_dl": 110,
            "source": "apple_healthkit",
        })
        assert glucose.status_code == 200
        biometric = client.post("/api/metabolic/biometrics", json={
            "subject_id": "healthkit-subject",
            "summary_date": "2027-01-01",
            "hrv_ms": 49,
            "resting_heart_rate_bpm": 62,
            "sleep_minutes": 425,
            "source": "apple_healthkit",
        })
        assert biometric.status_code == 200
        glucose_rows, biometric_rows, _ = client.app.state.ambient_store.get_day_inputs(
            "healthkit-subject", date(2027, 1, 1)
        )
        assert len(glucose_rows) == 1
        assert glucose_rows[0]["source"] == "apple_healthkit"
        assert biometric_rows[0]["source"] == "apple_healthkit"


def test_reposting_identical_daily_biometrics_does_not_duplicate_live_events(tmp_path):
    with make_client(tmp_path) as client:
        payload = {
            "subject_id": "subject-biometric-idempotency",
            "summary_date": "2027-01-01",
            "hrv_ms": 48,
            "sleep_minutes": 410,
            "source": "oura",
        }
        first = client.post("/api/metabolic/biometrics", json=payload)
        second = client.post("/api/metabolic/biometrics", json=payload)
        assert first.status_code == 200 and second.status_code == 200
        ledger_events = client.get("/api/ledger").json()["events"]
        wearable_events = [
            row for row in ledger_events
            if row["event_type"] == "telemetry.wearable"
            and row["subject_id"] == "subject-biometric-idempotency"
        ]
        assert len(wearable_events) == 1



def test_sleep_score_only_biometrics_do_not_create_empty_live_wearable_event(tmp_path):
    with make_client(tmp_path) as client:
        response = client.post("/api/metabolic/biometrics", json={
            "subject_id": "subject-score-only",
            "summary_date": "2027-01-01",
            "sleep_score": 82,
            "source": "oura",
        })
        assert response.status_code == 200
        assert response.json()["summary"]["sleep_score"] == 82
        ledger = client.get("/api/ledger").json()["events"]
        assert not any(
            event["event_type"] == "telemetry.wearable"
            and event["subject_id"] == "subject-score-only"
            for event in ledger
        )
