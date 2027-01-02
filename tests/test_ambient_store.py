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
        ).fetchone()[0] == 3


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


def test_v1_ambient_table_gets_additive_v3_encryption_migration(tmp_path):
    import sqlite3

    database = tmp_path / "previous-version.sqlite3"
    store = AmbientStore(database)
    with store._connection() as connection:
        connection.execute(
            "ALTER TABLE ambient_events DROP COLUMN external_processing_requested"
        )
        connection.execute("DELETE FROM axersa_schema_migrations WHERE version=2")
        connection.execute(
            "INSERT OR IGNORE INTO axersa_schema_migrations(version, applied_at) VALUES (1, ?)",
            ("2027-01-01T00:00:00+00:00",),
        )
    migrated = AmbientStore(database)
    with migrated._connection() as connection:
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(ambient_events)").fetchall()
        }
        versions = {
            row["version"] for row in connection.execute(
                "SELECT version FROM axersa_schema_migrations"
            ).fetchall()
        }
    assert "external_processing_requested" in columns
    assert 1 in versions and 3 in versions


def test_sensitive_measurements_and_ambient_notes_are_encrypted_at_rest(tmp_path):
    import sqlite3
    from cryptography.fernet import Fernet

    database = tmp_path / "encrypted.sqlite3"
    key = Fernet.generate_key().decode()
    store = AmbientStore(database, encryption_key=key)
    day = date(2027, 1, 1)
    stamp = datetime(2027, 1, 1, 8, tzinfo=timezone.utc)
    store.record_glucose(GlucoseReading(
        event_id="encrypted-glucose-001", subject_id="subject-secure",
        timestamp=stamp, glucose_mg_dl=117, trend_arrow="flat", source="demo",
    ))
    store.record_biometrics(BiometricSummary(
        subject_id="subject-secure", summary_date=day, hrv_ms=48,
        resting_heart_rate_bpm=61, sleep_minutes=420, source="oura",
    ))
    note = "sensitive ambient note unique plaintext marker"
    event = AmbientEventInput(
        event_id="encrypted-ambient-001", subject_id="subject-secure",
        timestamp=stamp, raw_text=note, consent_confirmed=True,
    )
    analysis = AmbientEventAnalysis(
        category="meal", summary="private summary marker", confidence=0.9, needs_review=False,
    )
    store.record_ambient_event(event, analysis)

    with sqlite3.connect(database) as connection:
        for table, column in (
            ("glucose_readings", "glucose_mg_dl"),
            ("ambient_events", "raw_text"),
            ("ambient_events", "summary"),
        ):
            raw = str(connection.execute(f"SELECT {column} FROM {table} LIMIT 1").fetchone()[0])
            assert note not in raw
            assert "private summary marker" not in raw
        ambient_raw = str(connection.execute("SELECT raw_text, summary FROM ambient_events").fetchone())
        assert "sensitive ambient note" not in ambient_raw
        assert "private summary marker" not in ambient_raw
    assert store.has_unencrypted_data() is False
    glucose, biometrics, ambient = store.get_day_inputs("subject-secure", day)
    assert glucose[0]["glucose_mg_dl"] == 117
    assert biometrics[0]["hrv_ms"] == 48
    assert ambient[0]["raw_text"] == note
    assert store.list_ambient_events("subject-secure")[0]["summary"] == "private summary marker"


def test_store_refuses_to_read_encrypted_rows_without_encryption_key(tmp_path):
    from cryptography.fernet import Fernet

    database = tmp_path / "encrypted.sqlite3"
    key = Fernet.generate_key().decode()
    store = AmbientStore(database, encryption_key=key)
    day = date(2027, 1, 1)
    store.record_biometrics(BiometricSummary(
        subject_id="subject-secure", summary_date=day, hrv_ms=48, source="oura",
    ))
    missing_key_store = AmbientStore(database)
    try:
        missing_key_store.get_day_inputs("subject-secure", day)
    except RuntimeError as exc:
        assert "AXERSA_DATA_ENCRYPTION_KEY" in str(exc)
    else:
        raise AssertionError("encrypted measurements must not be readable without key")
