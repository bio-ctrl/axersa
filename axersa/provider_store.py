"""Encrypted OAuth token storage and expiring, one-use OAuth state storage."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from cryptography.fernet import Fernet, InvalidToken


class ProviderStoreError(RuntimeError):
    pass


class ProviderStore:
    def __init__(self, database_path: str | Path, encryption_key: str):
        try:
            self._fernet = Fernet(encryption_key.encode("ascii"))
        except (ValueError, UnicodeError) as exc:
            raise ValueError("AXERSA_TOKEN_ENCRYPTION_KEY must be a valid Fernet key") from exc
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(str(self.path), timeout=15)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._lock, self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS provider_tokens (
                    provider TEXT NOT NULL,
                    subject_id TEXT NOT NULL,
                    encrypted_bundle BLOB NOT NULL,
                    scopes TEXT NOT NULL,
                    expires_at TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(provider, subject_id)
                );
                CREATE TABLE IF NOT EXISTS provider_oauth_states (
                    state_hash TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    subject_id TEXT NOT NULL,
                    encrypted_verifier BLOB,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_provider_state_expiry
                    ON provider_oauth_states(expires_at);
                """
            )
            connection.execute(
                "DELETE FROM provider_oauth_states WHERE expires_at <= ?",
                (datetime.now(timezone.utc).isoformat(),),
            )

    @staticmethod
    def _state_hash(state: str) -> str:
        return hashlib.sha256(state.encode("utf-8")).hexdigest()

    def save_oauth_state(
        self,
        state: str,
        provider: str,
        subject_id: str,
        verifier: str | None,
        *,
        ttl_seconds: int = 600,
    ) -> None:
        now = datetime.now(timezone.utc)
        encrypted_verifier = (
            self._fernet.encrypt(verifier.encode("utf-8")) if verifier else None
        )
        with self._lock, self._connection() as connection:
            connection.execute(
                """INSERT INTO provider_oauth_states
                   (state_hash, provider, subject_id, encrypted_verifier, expires_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    self._state_hash(state), provider, subject_id, encrypted_verifier,
                    (now + timedelta(seconds=ttl_seconds)).isoformat(), now.isoformat(),
                ),
            )

    def consume_oauth_state(self, state: str, expected_provider: str) -> dict[str, Any] | None:
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM provider_oauth_states WHERE state_hash=?",
                (self._state_hash(state),),
            ).fetchone()
            connection.execute(
                "DELETE FROM provider_oauth_states WHERE state_hash=?",
                (self._state_hash(state),),
            )
        if not row or row["provider"] != expected_provider:
            return None
        if datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc):
            return None
        verifier = None
        if row["encrypted_verifier"] is not None:
            try:
                verifier = self._fernet.decrypt(row["encrypted_verifier"]).decode("utf-8")
            except (InvalidToken, UnicodeError) as exc:
                raise ProviderStoreError("OAuth verifier could not be decrypted") from exc
        return {"provider": row["provider"], "subject_id": row["subject_id"], "verifier": verifier}

    def save_tokens(
        self,
        provider: str,
        subject_id: str,
        token_bundle: dict[str, Any],
        scopes: list[str],
    ) -> None:
        encrypted = self._fernet.encrypt(
            json.dumps(token_bundle, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        expires_at = token_bundle.get("expires_at")
        with self._lock, self._connection() as connection:
            connection.execute(
                """INSERT INTO provider_tokens
                   (provider, subject_id, encrypted_bundle, scopes, expires_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(provider, subject_id) DO UPDATE SET
                     encrypted_bundle=excluded.encrypted_bundle,
                     scopes=excluded.scopes,
                     expires_at=excluded.expires_at,
                     updated_at=excluded.updated_at""",
                (
                    provider, subject_id, encrypted, " ".join(sorted(set(scopes))),
                    expires_at, datetime.now(timezone.utc).isoformat(),
                ),
            )

    def get_tokens(self, provider: str, subject_id: str) -> dict[str, Any] | None:
        with self._lock, self._connection() as connection:
            row = connection.execute(
                """SELECT encrypted_bundle FROM provider_tokens
                   WHERE provider=? AND subject_id=?""",
                (provider, subject_id),
            ).fetchone()
        if not row:
            return None
        try:
            return json.loads(self._fernet.decrypt(row["encrypted_bundle"]))
        except (InvalidToken, json.JSONDecodeError, UnicodeError) as exc:
            raise ProviderStoreError("stored provider credentials could not be decrypted") from exc

    def list_connections(self, subject_id: str) -> list[dict[str, Any]]:
        with self._lock, self._connection() as connection:
            rows = connection.execute(
                """SELECT provider, scopes, expires_at, updated_at
                   FROM provider_tokens WHERE subject_id=? ORDER BY provider""",
                (subject_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_tokens(self, provider: str, subject_id: str) -> bool:
        with self._lock, self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM provider_tokens WHERE provider=? AND subject_id=?",
                (provider, subject_id),
            )
            return cursor.rowcount > 0
