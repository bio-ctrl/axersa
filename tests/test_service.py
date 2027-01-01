from datetime import datetime, timezone

import pytest

from axersa.ledger import AuditLedger
from axersa.service import AxersaService, DuplicateEventError


def test_service_records_raw_state_and_dispatch_events(tmp_path):
    ledger = AuditLedger(tmp_path / "ledger.sqlite3")
    service = AxersaService(ledger)
    stamp = datetime.now(timezone.utc).isoformat()
    first = {
        "event_id": "service-cgm-0001",
        "subject_id": "subject-01",
        "timestamp": stamp,
        "glucose_mg_dl": 111.0,
        "source": "custom",
    }
    event, snapshot = service.ingest_cgm(first, "custom")
    assert event["event_type"] == "telemetry.cgm"
    assert snapshot["subject_id"] == "subject-01"
    assert any(e["event_type"] == "state.changed" for e in ledger.all_events())
    assert any(e["event_type"] == "system.trigger" for e in ledger.all_events())
    with pytest.raises(DuplicateEventError):
        service.ingest_cgm(first, "custom")
    assert ledger.verify()["valid"]
    ledger.close()


def test_service_rehydrates_subjects_from_ledger(tmp_path):
    path = tmp_path / "ledger.sqlite3"
    ledger = AuditLedger(path)
    service = AxersaService(ledger)
    service.ingest_wearable({
        "event_id": "service-wear-0001",
        "subject_id": "subject-02",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "custom",
        "hrv_ms": 42.0,
    })
    ledger.close()

    restored_ledger = AuditLedger(path)
    restored = AxersaService(restored_ledger)
    assert "subject-02" in restored.subjects
    assert restored.subjects["subject-02"]["wearable"][0]["hrv_ms"] == 42
    restored_ledger.close()
