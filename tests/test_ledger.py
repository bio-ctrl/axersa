import sqlite3
from datetime import datetime, timezone

import pytest

from axersa.ledger import AuditLedger


def test_hash_chain_persists_and_verifies(tmp_path):
    path = tmp_path / "ledger.sqlite3"
    ledger = AuditLedger(path)
    first = ledger.append("telemetry.cgm", {"glucose_mg_dl": 100}, subject_id="subject-01", source="custom")
    second = ledger.append("system.trigger", {"to": "STABLE_SIGNALS"}, subject_id="subject-01")
    assert first["event_hash"] != second["event_hash"]
    result = ledger.verify()
    assert result["valid"] is True
    assert result["checked_events"] == 2
    ledger.close()

    reopened = AuditLedger(path)
    assert reopened.verify()["valid"] is True
    assert len(reopened.all_events()) == 2
    reopened.close()


def test_ledger_rejects_update_and_delete(tmp_path):
    ledger = AuditLedger(tmp_path / "ledger.sqlite3")
    ledger.append("audit.test", {"ok": True}, recorded_at=datetime.now(timezone.utc))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        ledger._db.execute("UPDATE audit_events SET source='changed' WHERE id=1")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        ledger._db.execute("DELETE FROM audit_events WHERE id=1")
    assert ledger.verify()["valid"] is True
    ledger.close()


def test_chain_verifier_detects_out_of_band_database_edit(tmp_path):
    path = tmp_path / "ledger.sqlite3"
    ledger = AuditLedger(path)
    ledger.append("audit.test", {"value": 1}, source="test")
    ledger.close()

    connection = sqlite3.connect(path)
    connection.execute("DROP TRIGGER audit_events_no_update")
    connection.execute("UPDATE audit_events SET payload_json=replace(payload_json, '1', '2') WHERE id=1")
    connection.commit()
    connection.close()

    tampered = AuditLedger(path)
    result = tampered.verify()
    assert result["valid"] is False
    assert "mismatch" in result["error"]
    tampered.close()
