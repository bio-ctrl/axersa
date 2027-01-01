from fastapi.testclient import TestClient

from axersa.api import create_app
from axersa.auth import AuthManager, hash_password, verify_password
from axersa.config import Settings


def test_password_hash_uses_pbkdf2_and_verifies():
    hashed = hash_password("not-a-real-password-123")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("not-a-real-password-123", hashed)
    assert not verify_password("wrong-password-123", hashed)


def test_signed_session_detects_tampering_and_expiration():
    manager = AuthManager(hash_password("another-fake-password-123"), "s" * 48)
    token, csrf = manager.issue_session(now=1000)
    session = manager.verify_session(token, now=1001)
    assert session is not None
    assert manager.valid_csrf(session, csrf, csrf)
    assert not manager.valid_csrf(session, csrf, "wrong-token")
    assert manager.verify_session(token + "x", now=1001) is None
    assert manager.verify_session(token, now=1000 + 8 * 60 * 60) is None


def test_admin_routes_require_login_and_csrf_for_mutations(tmp_path):
    password_hash = hash_password("a-very-long-test-password-123")
    app = create_app(Settings(
        ledger_path=tmp_path / "secure.sqlite3",
        demo_enabled=False,
        admin_password_hash=password_hash,
        session_secret="test-session-secret-that-is-longer-than-32-bytes",
    ))
    with TestClient(app) as client:
        assert client.get("/api/auth/status").json()["auth_enabled"] is True
        assert client.get("/api/state").status_code == 401

        login = client.post("/api/auth/login", json={"password": "a-very-long-test-password-123"})
        assert login.status_code == 200
        assert "axersa_session" in client.cookies
        assert client.get("/api/state").status_code == 200

        rejected = client.post("/api/auth/logout")
        assert rejected.status_code == 403

        csrf = client.cookies.get("axersa_csrf")
        logout = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
        assert logout.status_code == 200
        assert client.get("/api/state").status_code == 401


def test_network_binding_requires_authentication(tmp_path):
    try:
        create_app(Settings(
            host="0.0.0.0",
            ledger_path=tmp_path / "network.sqlite3",
        ))
    except RuntimeError as exc:
        assert "Non-loopback binding requires" in str(exc)
    else:
        raise AssertionError("non-loopback deployment must not start without admin auth")


def test_non_loopback_requires_secure_cookies_and_data_encryption(tmp_path):
    password_hash = hash_password("deployment-password-for-tests-123")
    base = dict(
        host="0.0.0.0",
        ledger_path=tmp_path / "network.sqlite3",
        admin_password_hash=password_hash,
        session_secret="test-session-secret-that-is-longer-than-32-bytes",
        data_encryption_key="",
        cookie_secure=False,
    )
    try:
        create_app(Settings(**base))
    except RuntimeError as exc:
        assert "AXERSA_DATA_ENCRYPTION_KEY" in str(exc)
    else:
        raise AssertionError("network binding must require data encryption")

    try:
        create_app(Settings(
            **{**base, "data_encryption_key": __import__("cryptography.fernet").fernet.Fernet.generate_key().decode()}
        ))
    except RuntimeError as exc:
        assert "AXERSA_COOKIE_SECURE" in str(exc)
    else:
        raise AssertionError("network binding must require Secure cookies")



def test_oauth_return_uses_lax_session_cookie_and_signed_ingress_is_not_open(tmp_path):
    password_hash = hash_password("oauth-session-test-password-123")
    app = create_app(Settings(
        ledger_path=tmp_path / "oauth-secure.sqlite3",
        admin_password_hash=password_hash,
        session_secret="test-session-secret-that-is-longer-than-32-bytes",
    ))
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            json={"password": "oauth-session-test-password-123"},
        )
        assert response.status_code == 200
        cookie_header = response.headers.get("set-cookie", "")
        assert "axersa_session=" in cookie_header
        assert "samesite=lax" in cookie_header.lower()
        # With authenticated local mode and no webhook secret, ingress is protected by
        # the same session + CSRF gate as other data mutations.
        denied = client.post("/api/ingest/cgm/custom", json={
            "event_id": "oauth-session-ingress-01",
            "subject_id": "subject-auth",
            "timestamp": "2027-01-01T10:00:00+00:00",
            "glucose_mg_dl": 110,
            "trend": "flat",
        })
        assert denied.status_code == 403


def test_network_binding_requires_signed_webhook_secret(tmp_path):
    from cryptography.fernet import Fernet

    try:
        create_app(Settings(
            host="0.0.0.0",
            ledger_path=tmp_path / "network-ingress.sqlite3",
            data_encryption_key=Fernet.generate_key().decode(),
            admin_password_hash=hash_password("network-password-for-tests-123"),
            session_secret="test-session-secret-that-is-longer-than-32-bytes",
            cookie_secure=True,
        ))
    except RuntimeError as exc:
        assert "AXERSA_WEBHOOK_SECRET" in str(exc)
    else:
        raise AssertionError("network binding must protect all ingestion routes")
