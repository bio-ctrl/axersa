from datetime import date, datetime, timezone

from axersa.ambient_models import AmbientEventAnalysis, AmbientEventInput, BiometricSummary, GlucoseReading
from axersa.ambient_store import AmbientStore, DuplicateAmbientRecordError
from axersa.ledger import AuditLedger


def test_schema_migration_is_idempotent_and_preserves_existing_ledger(tmp_path):
    database = tmp_path / "axersa.sqlite3"
    ledger = AuditLedger(database)
    event = ledger.append("test.before_migration", {"preserve": True}, source="test")
    first = AmbientStore(database)
    second = AmbientStore(database)
    assert ledger.verify()["valid"] is True
    assert ledger.all_events()[0]["event_hash"] == event["event_hash"]
    with first._connection() as connection:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {
            "audit_events", "axersa_schema_migrations", "glucose_readings",
            "biometric_summaries", "ambient_events", "daily_metabolic_scores",
        } <= tables
        assert connection.execute(
            "SELECT MAX(version) FROM axersa_schema_migrations"
        ).fetchone()[0] == 1


def test_records_and_day_queries_are_subject_scoped(tmp_path):
    store = AmbientStore(tmp_path / "ambient.sqlite3")
    day = date(2027, 1, 1)
    stamp = datetime(2027, 1, 1, 8, tzinfo=timezone.utc)
    store.record_glucose(GlucoseReading(
        event_id="glucose-event-001", subject_id="subject-a", timestamp=stamp,
        glucose_mg_dl=111, source="demo",
    ))
    store.record_glucose(GlucoseReading(
        event_id="glucose-event-002", subject_id="subject-b", timestamp=stamp,
        glucose_mg_dl=123, source="demo",
    ))
    store.record_biometrics(BiometricSummary(
        subject_id="subject-a", summary_date=day, hrv_ms=45, source="demo",
    ))
    event = AmbientEventInput(
        event_id="ambient-event-001", subject_id="subject-a", timestamp=stamp,
        raw_text="Breakfast logged.", consent_confirmed=True,
    )
    analysis = AmbientEventAnalysis(
        category="meal", summary="Breakfast logged.", confidence=0.9,
        needs_review=False,
    )
    store.record_ambient_event(event, analysis)
    glucose, biometrics, ambient = store.get_day_inputs("subject-a", day)
    assert len(glucose) == 1
    assert len(biometrics) == 1
    assert len(ambient) == 1
    assert glucose[0]["glucose_mg_dl"] == 111


def test_duplicate_event_ids_are_rejected(tmp_path):
    store = AmbientStore(tmp_path / "ambient.sqlite3")
    reading = GlucoseReading(
        event_id="glucose-event-001", subject_id="subject-a",
        timestamp=datetime.now(timezone.utc), glucose_mg_dl=110,
    )
    store.record_glucose(reading)
    try:
        store.record_glucose(reading)
    except DuplicateAmbientRecordError:
        pass
    else:
        raise AssertionError("duplicate event identifiers must be rejected")


def test_partial_biometric_update_preserves_existing_fields(tmp_path):
    store = AmbientStore(tmp_path / "ambient.sqlite3")
    day = date(2027, 1, 1)
    store.record_biometrics(BiometricSummary(
        subject_id="subject-a", summary_date=day, hrv_ms=48,
        resting_heart_rate_bpm=61, source="oura",
    ))
    store.record_biometrics(BiometricSummary(
        subject_id="subject-a", summary_date=day, sleep_minutes=420, source="oura",
    ))
    _, biometrics, _ = store.get_day_inputs("subject-a", day)
    assert len(biometrics) == 1
    assert biometrics[0]["hrv_ms"] == 48
    assert biometrics[0]["resting_heart_rate_bpm"] == 61
    assert biometrics[0]["sleep_minutes"] == 420
