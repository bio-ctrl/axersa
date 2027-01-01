import json
import time
from datetime import date, datetime, timezone
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from cryptography.fernet import Fernet

from axersa.ambient_store import AmbientStore
from axersa.config import Settings
from axersa.ledger import AuditLedger
from axersa.provider_store import ProviderStore
from axersa.providers import ProviderIntegrationService
from axersa.service import AxersaService


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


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
