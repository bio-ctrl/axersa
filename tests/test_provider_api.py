import json
import time
from datetime import date, datetime, timezone
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from axersa.api import create_app
from axersa.auth import hash_password
from axersa.config import Settings


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.payload if size is None or size < 0 else self.payload[:size]


def _oura_app(tmp_path, *, authentication=False):
    settings = Settings(
        ledger_path=tmp_path / "oura-api.sqlite3",
        token_encryption_key=Fernet.generate_key().decode("ascii"),
        oura_client_id="oura-test-client",
        oura_client_secret="oura-test-secret",
        oura_redirect_uri="https://axersa.example/api/providers/oura/callback",
        admin_password_hash=(
            hash_password("test-admin-password-long-123")
            if authentication else None
        ),
        session_secret=(
            "test-session-secret-that-is-longer-than-32-bytes"
            if authentication else None
        ),
    )
    return create_app(settings)


def test_provider_config_separates_configured_from_connected(tmp_path):
    app = _oura_app(tmp_path)
    with TestClient(app) as client:
        response = client.get(
            "/api/providers/config",
            params={"subject_id": "subject-config"},
        )
        assert response.status_code == 200
        payload = response.json()
        oura = next(item for item in payload["providers"] if item["id"] == "oura")
        assert oura["configured"] is True
        assert oura["connected"] is False

        app.state.provider_store.save_tokens(
            "oura",
            "subject-config",
            {
                "access_token": "access-secret",
                "refresh_token": "refresh-secret",
                "expires_at": int(time.time()) + 3600,
            },
            ["daily"],
        )
        refreshed = client.get(
            "/api/providers/config",
            params={"subject_id": "subject-config"},
        ).json()
        connected = next(item for item in refreshed["providers"] if item["id"] == "oura")
        assert connected["configured"] is True
        assert connected["connected"] is True
        assert refreshed["token_storage"] == "Fernet-encrypted at rest"


def test_oura_oauth_http_routes_complete_pkce_callback_and_disconnect(tmp_path):
    app = _oura_app(tmp_path)
    with TestClient(app, follow_redirects=False) as client:
        start = client.get(
            "/api/providers/oura/connect",
            params={"subject_id": "subject-oauth-api"},
        )
        assert start.status_code == 302
        query = parse_qs(urlparse(start.headers["location"]).query)
        assert query["code_challenge_method"] == ["S256"]
        state = query["state"][0]

        with patch("axersa.providers.urlopen", return_value=FakeResponse({
            "access_token": "oura-access-secret",
            "refresh_token": "oura-rotating-refresh-secret",
            "expires_in": 3600,
            "token_type": "Bearer",
        })):
            callback = client.get(
                "/api/providers/oura/callback",
                params={"code": "one-time-test-code", "state": state},
            )

        assert callback.status_code == 303
        assert "provider_connected=oura" in callback.headers["location"]
        stored = app.state.provider_store.get_tokens("oura", "subject-oauth-api")
        assert stored["access_token"] == "oura-access-secret"
        assert stored["refresh_token"] == "oura-rotating-refresh-secret"

        replay = client.get(
            "/api/providers/oura/callback",
            params={"code": "one-time-test-code", "state": state},
        )
        assert replay.status_code == 400

        disconnected = client.delete(
            "/api/providers/oura",
            params={"subject_id": "subject-oauth-api"},
        )
        assert disconnected.status_code == 200
        assert disconnected.json()["disconnected"] is True
        assert app.state.provider_store.get_tokens("oura", "subject-oauth-api") is None


def test_dexcom_sync_http_route_normalizes_and_deduplicates(tmp_path):
    database = tmp_path / "dexcom-api.sqlite3"
    settings = Settings(
        ledger_path=database,
        token_encryption_key=Fernet.generate_key().decode("ascii"),
        dexcom_client_id="dexcom-test-client",
        dexcom_client_secret="dexcom-test-secret",
        dexcom_redirect_uri="https://axersa.example/api/providers/dexcom/callback",
        dexcom_region="sandbox",
    )
    app = create_app(settings)
    subject_id = "subject-dexcom-api"
    app.state.provider_store.save_tokens(
        "dexcom",
        subject_id,
        {
            "access_token": "sandbox-access",
            "refresh_token": "sandbox-refresh",
            "expires_at": int(time.time()) + 3600,
        },
        ["offline_access"],
    )
    stamp = (
        datetime.now(timezone.utc)
        .replace(second=0, microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    provider_response = {
        "records": [{
            "id": "dexcom-api-stable-record-01",
            "systemTime": stamp,
            "displayTime": stamp,
            "value": 6.0,
            "trend": "flat",
            "unit": "mmol/L",
        }]
    }
    params = {
        "subject_id": subject_id,
        "start_date": date.today().isoformat(),
        "end_date": date.today().isoformat(),
    }

    with TestClient(app) as client:
        with patch(
            "axersa.providers.urlopen",
            return_value=FakeResponse(provider_response),
        ):
            first = client.post("/api/providers/dexcom/sync", params=params)
        assert first.status_code == 200
        assert first.json()["accepted"] == 1
        assert first.json()["skipped"] == 0

        timeline = client.get("/api/timeline", params={"subject_id": subject_id})
        assert timeline.status_code == 200
        points = timeline.json()["glucose"]
        assert len(points) == 1
        assert points[0]["source"] == "dexcom"
        assert abs(points[0]["value"] - (6.0 * 18.0182)) < 0.01
        parsed_timestamp = datetime.fromisoformat(points[0]["timestamp"].replace("Z", "+00:00"))
        assert parsed_timestamp.tzinfo is not None
        assert parsed_timestamp.utcoffset() == timezone.utc.utcoffset(parsed_timestamp)

        with patch(
            "axersa.providers.urlopen",
            return_value=FakeResponse(provider_response),
        ):
            replay = client.post("/api/providers/dexcom/sync", params=params)
        assert replay.status_code == 200
        assert replay.json()["accepted"] == 0
        assert replay.json()["skipped"] == 1


def test_provider_routes_are_behind_admin_session_when_enabled(tmp_path):
    app = _oura_app(tmp_path, authentication=True)
    with TestClient(app) as client:
        blocked = client.get(
            "/api/providers/config",
            params={"subject_id": "subject-auth"},
        )
        assert blocked.status_code == 401

        login = client.post(
            "/api/auth/login",
            json={"password": "test-admin-password-long-123"},
        )
        assert login.status_code == 200

        allowed = client.get(
            "/api/providers/config",
            params={"subject_id": "subject-auth"},
        )
        assert allowed.status_code == 200
