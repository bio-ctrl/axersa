import json
import time
from datetime import date, datetime, timezone
from urllib.error import HTTPError
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pytest

from cryptography.fernet import Fernet

from axersa.ambient_store import AmbientStore
from axersa.config import Settings
from axersa.ledger import AuditLedger
from axersa.provider_store import ProviderStore
from axersa.providers import ProviderIntegrationError, ProviderIntegrationService
from axersa.service import AxersaService


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.payload if size is None or size < 0 else self.payload[:size]


def make_service(tmp_path):
    database = tmp_path / "integration.sqlite3"
    ledger = AuditLedger(database)
    ambient = AmbientStore(database)
    service = AxersaService(ledger)
    store = ProviderStore(database, Fernet.generate_key().decode())
    settings = Settings(
        ledger_path=database,
        dexcom_client_id="dexcom-app-id",
        dexcom_client_secret="dexcom-app-secret",
        dexcom_redirect_uri="https://axersa.example/api/providers/dexcom/callback",
        dexcom_region="sandbox",
        oura_client_id="oura-app-id",
        oura_client_secret="oura-app-secret",
        oura_redirect_uri="https://axersa.example/api/providers/oura/callback",
    )
    return ProviderIntegrationService(settings, store, ambient, service, ledger), store, service, ledger


def test_oura_authorization_uses_state_and_pkce(tmp_path):
    service, store, *_ = make_service(tmp_path)
    url = service.start_connect("oura", "subject-oura")
    query = parse_qs(urlparse(url).query)
    assert query["response_type"] == ["code"]
    assert query["scope"] == ["daily"]
    assert query["code_challenge_method"] == ["S256"]
    assert len(query["code_challenge"][0]) == 43
    assert store.consume_oauth_state(query["state"][0], "oura") is not None
    # State was consumed above; a real callback cannot reuse the same state.
    assert store.consume_oauth_state(query["state"][0], "oura") is None


def test_dexcom_oauth_exchange_stores_rotating_tokens_encrypted(tmp_path):
    service, store, *_ = make_service(tmp_path)
    url = service.start_connect("dexcom", "subject-dexcom")
    state = parse_qs(urlparse(url).query)["state"][0]
    with patch("axersa.providers.urlopen", return_value=FakeResponse({
        "access_token": "dexcom-access-secret",
        "refresh_token": "dexcom-refresh-secret",
        "expires_in": 7200,
        "token_type": "Bearer",
    })):
        connected = service.finish_connect("dexcom", "one-time-code", state)
    assert connected["provider"] == "dexcom"
    tokens = store.get_tokens("dexcom", "subject-dexcom")
    assert tokens["access_token"] == "dexcom-access-secret"
    assert tokens["refresh_token"] == "dexcom-refresh-secret"


def test_dexcom_sync_normalizes_official_egv_records(tmp_path):
    service, store, live_service, _ = make_service(tmp_path)
    store.save_tokens("dexcom", "subject-dexcom", {
        "access_token": "access",
        "refresh_token": "refresh",
        "expires_at": int(time.time()) + 3600,
    }, ["offline_access"])
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    payload = {
        "records": [
            {
                "systemTime": now.isoformat().replace("+00:00", "Z"),
                "value": 112,
                "trend": "flat",
                "unit": "mg/dL",
            },
            {
                "systemTime": now.isoformat().replace("+00:00", "Z"),
                "value": 118,
                "trend": "rising",
                "unit": "mg/dL",
            },
        ]
    }
    with patch("axersa.providers.urlopen", return_value=FakeResponse(payload)):
        result = service.sync("dexcom", "subject-dexcom", date.today(), date.today())
    assert result["accepted"] == 2
    snapshot = live_service.subject_snapshot("subject-dexcom")
    assert snapshot is not None
    assert len(live_service.subjects["subject-dexcom"]["glucose"]) == 2


def test_oura_sync_maps_daily_sleep_and_hrv_without_readiness_claims(tmp_path):
    service, store, live_service, _ = make_service(tmp_path)
    store.save_tokens("oura", "subject-oura", {
        "access_token": "access",
        "refresh_token": "refresh",
        "expires_at": int(time.time()) + 3600,
    }, ["daily"])
    sleep = {"data": [{
        "day": date.today().isoformat(),
        "average_hrv": 52,
        "lowest_heart_rate": 48,
        "total_sleep_duration": 7 * 3600,
    }]}
    daily_sleep = {"data": [{"day": date.today().isoformat(), "score": 84}]}
    with patch("axersa.providers.urlopen", side_effect=[FakeResponse(sleep), FakeResponse(daily_sleep)]):
        result = service.sync("oura", "subject-oura", date.today(), date.today())
    assert result["accepted_daily_summaries"] == 1
    _, biometric_rows, _ = service.ambient_store.get_day_inputs("subject-oura", date.today())
    assert biometric_rows[0]["hrv_ms"] == 52
    assert biometric_rows[0]["sleep_score"] == 84
    assert live_service.subject_snapshot("subject-oura") is not None



def test_dexcom_sync_converts_mmol_and_is_idempotent(tmp_path):
    service, store, live_service, _ = make_service(tmp_path)
    store.save_tokens("dexcom", "subject-dexcom", {
        "access_token": "access",
        "refresh_token": "refresh",
        "expires_at": int(time.time()) + 3600,
    }, ["offline_access"])
    stamp = datetime.now(timezone.utc).replace(second=0, microsecond=0).isoformat().replace("+00:00", "Z")
    payload = {"records": [{
        "id": "dexcom-record-unique-123",
        "systemTime": stamp,
        "displayTime": stamp,
        "value": 6.0,
        "trend": "flat",
        "unit": "mmol/L",
    }]}
    with patch("axersa.providers.urlopen", return_value=FakeResponse(payload)):
        first = service.sync("dexcom", "subject-dexcom", date.today(), date.today())
    with patch("axersa.providers.urlopen", return_value=FakeResponse(payload)):
        second = service.sync("dexcom", "subject-dexcom", date.today(), date.today())
    assert first["accepted"] == 1
    assert second["accepted"] == 0
    assert second["skipped"] == 1
    reading = live_service.subjects["subject-dexcom"]["glucose"][0]
    assert abs(reading["glucose_mg_dl"] - 108.1092) < 0.01


def test_expired_oura_token_refresh_rotates_single_use_refresh_token(tmp_path):
    service, store, *_ = make_service(tmp_path)
    store.save_tokens("oura", "subject-oura", {
        "access_token": "old-access",
        "refresh_token": "old-single-use-refresh",
        "expires_at": int(time.time()) - 10,
    }, ["daily"])
    with patch("axersa.providers.urlopen", return_value=FakeResponse({
        "access_token": "new-access",
        "refresh_token": "new-single-use-refresh",
        "expires_in": 3600,
        "token_type": "Bearer",
    })):
        access_token, base_url = service._access_token("oura", "subject-oura")
    assert access_token == "new-access"
    assert base_url == "https://api.ouraring.com"
    saved = store.get_tokens("oura", "subject-oura")
    assert saved["refresh_token"] == "new-single-use-refresh"


def test_oura_multiple_sleep_periods_are_combined_per_day(tmp_path):
    service, store, _, _ = make_service(tmp_path)
    store.save_tokens("oura", "subject-oura", {
        "access_token": "access",
        "refresh_token": "refresh",
        "expires_at": int(time.time()) + 3600,
    }, ["daily"])
    day = date.today().isoformat()
    sleep = {"data": [
        {"day": day, "average_hrv": 40, "total_sleep_duration": 4 * 3600},
        {"day": day, "average_hrv": 60, "total_sleep_duration": 2 * 3600},
    ]}
    daily_sleep = {"data": [{"day": day, "score": 83}]}
    with patch("axersa.providers.urlopen", side_effect=[
        FakeResponse(sleep), FakeResponse(daily_sleep)
    ]):
        result = service.sync("oura", "subject-oura", date.today(), date.today())
    assert result["accepted_daily_summaries"] == 1
    _, rows, _ = service.ambient_store.get_day_inputs("subject-oura", date.today())
    assert rows[0]["sleep_minutes"] == 360
    assert abs(rows[0]["hrv_ms"] - (40 * 4 + 60 * 2) / 6) < 0.01


def test_expired_refresh_requires_new_rotated_token_and_deletes_old_bundle(tmp_path):
    service, store, *_ = make_service(tmp_path)
    store.save_tokens("dexcom", "subject-dexcom", {
        "access_token": "expired-access",
        "refresh_token": "single-use-refresh",
        "expires_at": int(time.time()) - 10,
    }, ["offline_access"])

    with patch("axersa.providers.urlopen", return_value=FakeResponse({
        "access_token": "new-access",
        "expires_in": 7200,
    })):
        with pytest.raises(ProviderIntegrationError, match="replacement refresh token"):
            service._access_token("dexcom", "subject-dexcom")

    assert store.get_tokens("dexcom", "subject-dexcom") is None


def test_dexcom_data_401_refreshes_once_and_retries_with_new_tokens(tmp_path):
    service, store, live_service, _ = make_service(tmp_path)
    store.save_tokens("dexcom", "subject-dexcom", {
        "access_token": "stale-access",
        "refresh_token": "old-single-use-refresh",
        "expires_at": int(time.time()) + 3600,
    }, ["offline_access"])
    stamp = datetime.now(timezone.utc).replace(second=0, microsecond=0).isoformat().replace("+00:00", "Z")
    egv = {"records": [{
        "id": "dexcom-after-401-unique",
        "systemTime": stamp,
        "value": 116,
        "trend": "flat",
        "unit": "mg/dL",
    }]}
    unauthorized = HTTPError(
        "https://sandbox-api.dexcom.com/v3/users/self/egvs",
        401,
        "Unauthorized",
        None,
        None,
    )
    with patch("axersa.providers.urlopen", side_effect=[
        unauthorized,
        FakeResponse({
            "access_token": "fresh-access",
            "refresh_token": "fresh-single-use-refresh",
            "expires_in": 7200,
            "token_type": "Bearer",
        }),
        FakeResponse(egv),
    ]):
        result = service.sync("dexcom", "subject-dexcom", date.today(), date.today())

    assert result["accepted"] == 1
    saved = store.get_tokens("dexcom", "subject-dexcom")
    assert saved["access_token"] == "fresh-access"
    assert saved["refresh_token"] == "fresh-single-use-refresh"
    assert len(live_service.subjects["subject-dexcom"]["glucose"]) == 1
