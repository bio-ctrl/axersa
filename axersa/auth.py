"""Single-tenant admin session primitives for Axersa's secured deployment mode.

This is a first protective layer, not a substitute for an identity provider,
tenant authorization, edge rate limiting, or an independent security review.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from typing import Any


PBKDF2_ITERATIONS = 310_000
MAX_LOGIN_FAILURES = 6
LOCKOUT_SECONDS = 300
SESSION_TTL_SECONDS = 8 * 60 * 60


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    if len(password) < 12:
        raise ValueError("admin password must be at least 12 characters")
    chosen_salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), chosen_salt, PBKDF2_ITERATIONS, dklen=32
    )
    return "pbkdf2_sha256$" + str(PBKDF2_ITERATIONS) + "$" + _b64encode(chosen_salt) + "$" + _b64encode(digest)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, rounds, salt_text, digest_text = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(rounds)
        if iterations < 100_000 or iterations > 2_000_000:
            return False
        expected = _b64decode(digest_text)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), _b64decode(salt_text), iterations,
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, UnicodeError):
        return False


class AuthManager:
    def __init__(self, password_hash: str, session_secret: str):
        if len(session_secret.encode("utf-8")) < 32:
            raise ValueError("AXERSA_SESSION_SECRET must contain at least 32 bytes")
        self.password_hash = password_hash
        self._secret = session_secret.encode("utf-8")
        self._lock = threading.Lock()
        self._failures: dict[str, tuple[int, float]] = {}

    def authenticate(self, password: str, remote_key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            failures, blocked_until = self._failures.get(remote_key, (0, 0.0))
            if blocked_until > now:
                return False
        valid = verify_password(password, self.password_hash)
        with self._lock:
            failures, _ = self._failures.get(remote_key, (0, 0.0))
            if valid:
                self._failures.pop(remote_key, None)
                return True
            failures += 1
            blocked = now + LOCKOUT_SECONDS if failures >= MAX_LOGIN_FAILURES else 0.0
            self._failures[remote_key] = (failures, blocked)
        return False

    def issue_session(self, *, now: int | None = None) -> tuple[str, str]:
        issued_at = int(time.time() if now is None else now)
        csrf = secrets.token_urlsafe(32)
        payload = {
            "sub": "axersa-admin",
            "iat": issued_at,
            "exp": issued_at + SESSION_TTL_SECONDS,
            "csrf": csrf,
            "jti": secrets.token_urlsafe(18),
        }
        encoded = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
        signature = _b64encode(hmac.new(self._secret, encoded.encode(), hashlib.sha256).digest())
        return encoded + "." + signature, csrf

    def verify_session(self, token: str | None, *, now: int | None = None) -> dict[str, Any] | None:
        if not token or len(token) > 4096:
            return None
        try:
            encoded, signature = token.split(".", 1)
            expected = _b64encode(
                hmac.new(self._secret, encoded.encode(), hashlib.sha256).digest()
            )
            if not hmac.compare_digest(signature, expected):
                return None
            payload = json.loads(_b64decode(encoded))
            current = int(time.time() if now is None else now)
            if payload.get("sub") != "axersa-admin":
                return None
            if not isinstance(payload.get("exp"), int) or payload["exp"] <= current:
                return None
            if not isinstance(payload.get("iat"), int) or payload["iat"] > current + 60:
                return None
            if not isinstance(payload.get("csrf"), str) or len(payload["csrf"]) < 32:
                return None
            return payload
        except (ValueError, TypeError, KeyError, json.JSONDecodeError):
            return None

    @staticmethod
    def valid_csrf(session: dict[str, Any], cookie_value: str | None, header_value: str | None) -> bool:
        expected = str(session.get("csrf") or "")
        return bool(
            expected and cookie_value and header_value
            and hmac.compare_digest(expected, cookie_value)
            and hmac.compare_digest(expected, header_value)
        )
