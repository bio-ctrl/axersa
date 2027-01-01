import hashlib
import hmac
import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from axersa.ingestion import (
    parse_cgm_payload,
    parse_wearable_payload,
    verify_webhook_signature,
)


def payload():
    return {
        "event_id": "cgm-event-0001",
        "subject_id": "subject-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "glucose_mg_dl": 112.5,
    }


def test_parse_cgm_envelope_is_provider_neutral():
    reading, source = parse_cgm_payload("dexcom", json.dumps(payload()).encode())
    assert source == "dexcom"
    assert reading.glucose_mg_dl == 112.5


def test_cgm_rejects_naive_timestamp_and_bad_measurement():
    body = json.dumps({**payload(), "timestamp": "2027-01-01T12:00:00", "glucose_mg_dl": -4})
    with pytest.raises(ValidationError):
        parse_cgm_payload("abbott", body.encode())


def test_wearable_requires_at_least_one_measurement():
    body = {
        "event_id": "wearable-event-01",
        "subject_id": "subject-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    with pytest.raises(ValidationError):
        parse_wearable_payload(json.dumps(body).encode())


def test_wearable_validates_hrv_sleep_and_strain():
    body = {
        "event_id": "wearable-event-02",
        "subject_id": "subject-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "oura",
        "hrv_ms": 48.2,
        "sleep_minutes": 435,
        "strain_score": 41.5,
    }
    reading = parse_wearable_payload(json.dumps(body).encode())
    assert reading.source == "oura"
    assert reading.sleep_minutes == 435
    assert reading.strain_score == 41.5


def test_hmac_signature_is_verified_and_fails_closed():
    raw = b'{"reading":1}'
    secret = "test-secret"
    digest = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    assert verify_webhook_signature(raw, "sha256=" + digest, secret)
    assert not verify_webhook_signature(raw, "sha256=bad", secret)
    assert not verify_webhook_signature(raw, None, secret)
    assert verify_webhook_signature(raw, None, None)
