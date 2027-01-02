import sqlite3

from cryptography.fernet import Fernet

from axersa.ledger import AuditLedger


def test_audit_payload_is_encrypted_and_hash_chain_verifies(tmp_path):
    database = tmp_path / "ledger.sqlite3"
    key = Fernet.generate_key().decode()
    marker = "sensitive biometrics payload marker"
    ledger = AuditLedger(database, key)
    ledger.append(
        "telemetry.test",
        {"private_marker": marker, "glucose_mg_dl": 121},
        subject_id="subject-secure",
        source="test",
    )
    assert ledger.verify()["valid"] is True
    assert ledger.has_unencrypted_events() is False
    assert ledger.all_events()[0]["payload"]["private_marker"] == marker

    with sqlite3.connect(database) as connection:
        stored_payload = connection.execute(
            "SELECT payload_json FROM audit_events"
        ).fetchone()[0]
    assert marker not in stored_payload

    missing_key = AuditLedger(database)
    assert missing_key.verify()["valid"] is False
    try:
        missing_key.all_events()
    except RuntimeError as exc:
        assert "AXERSA_DATA_ENCRYPTION_KEY" in str(exc)
    else:
        raise AssertionError("encrypted audit payload must not be readable without its key")


def test_legacy_plaintext_and_new_encrypted_events_are_distinguished(tmp_path):
    database = tmp_path / "mixed-ledger.sqlite3"
    plain = AuditLedger(database)
    plain.append("legacy.event", {"legacy": True}, source="test")
    key = Fernet.generate_key().decode()
    encrypted = AuditLedger(database, key)
    encrypted.append("new.event", {"new": True}, source="test")
    assert encrypted.verify()["valid"] is True
    assert encrypted.has_unencrypted_events() is True
    events = encrypted.all_events()
    assert events[0]["payload"] == {"legacy": True}
    assert events[1]["payload"] == {"new": True}
