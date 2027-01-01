"""Append-only, hash-chained SQLite audit ledger.

The chain makes accidental or unsophisticated edits detectable. It is not a
substitute for signed remote checkpoints or protected backups.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken


GENESIS_HASH = "0" * 64


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class AuditLedger:
    def __init__(self, path: str | Path, encryption_key: str | None = None):
        try:
            self._fernet = Fernet(encryption_key.encode("ascii")) if encryption_key else None
        except (ValueError, UnicodeError) as exc:
            raise ValueError("AXERSA_DATA_ENCRYPTION_KEY must be a valid Fernet key") from exc
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(
            str(self.path), check_same_thread=False, isolation_level=None, timeout=15
        )
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute("PRAGMA foreign_keys=ON")
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    subject_id TEXT,
                    source TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    payload_encrypted INTEGER NOT NULL DEFAULT 0,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE
                );
                CREATE INDEX IF NOT EXISTS idx_audit_subject_id
                    ON audit_events(subject_id, id DESC);
                CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                BEFORE UPDATE ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'audit ledger is append-only');
                END;
                CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                BEFORE DELETE ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'audit ledger is append-only');
                END;
                """
            )
            columns = {
                row["name"] for row in self._db.execute("PRAGMA table_info(audit_events)").fetchall()
            }
            if "payload_encrypted" not in columns:
                self._db.execute(
                    "ALTER TABLE audit_events ADD COLUMN payload_encrypted INTEGER NOT NULL DEFAULT 0"
                )

    @staticmethod
    def _hash(
        previous_hash: str,
        recorded_at: str,
        event_type: str,
        subject_id: str | None,
        source: str,
        payload_json: str,
    ) -> str:
        material = "\n".join(
            [previous_hash, recorded_at, event_type, subject_id or "", source, payload_json]
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def append(
        self,
        event_type: str,
        payload: dict[str, Any],
        *,
        subject_id: str | None = None,
        source: str = "system",
        recorded_at: datetime | None = None,
    ) -> dict[str, Any]:
        stamp = (recorded_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
        recorded = stamp.isoformat()
        plaintext = canonical_json(payload)
        encrypted = self._fernet is not None
        serialized = (
            self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")
            if self._fernet
            else plaintext
        )
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT event_hash FROM audit_events ORDER BY id DESC LIMIT 1"
                ).fetchone()
                previous_hash = row["event_hash"] if row else GENESIS_HASH
                event_hash = self._hash(
                    previous_hash, recorded, event_type, subject_id, source, serialized
                )
                cursor = self._db.execute(
                    """INSERT INTO audit_events
                       (recorded_at, event_type, subject_id, source, payload_json,
                        payload_encrypted, previous_hash, event_hash)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        recorded,
                        event_type,
                        subject_id,
                        source,
                        serialized,
                        int(encrypted),
                        previous_hash,
                        event_hash,
                    ),
                )
                event_id = int(cursor.lastrowid)
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
        return {
            "id": event_id,
            "recorded_at": recorded,
            "event_type": event_type,
            "subject_id": subject_id,
            "source": source,
            "payload": payload,
            "previous_hash": previous_hash,
            "event_hash": event_hash,
        }

    def list_events(self, limit: int = 100, *, before_id: int | None = None) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 500))
        query = "SELECT * FROM audit_events"
        params: list[Any] = []
        if before_id is not None:
            query += " WHERE id < ?"
            params.append(before_id)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self._db.execute(query, params).fetchall()
        return [self._decode(row) for row in reversed(rows)]

    def all_events(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM audit_events ORDER BY id ASC").fetchall()
        return [self._decode(row) for row in rows]

    def _decode(self, row: sqlite3.Row) -> dict[str, Any]:
        stored_payload = row["payload_json"]
        encrypted = bool(row["payload_encrypted"]) if "payload_encrypted" in row.keys() else False
        if encrypted:
            if self._fernet is None:
                raise RuntimeError("encrypted audit payload requires AXERSA_DATA_ENCRYPTION_KEY")
            try:
                stored_payload = self._fernet.decrypt(stored_payload.encode("ascii")).decode("utf-8")
            except (InvalidToken, UnicodeError) as exc:
                raise RuntimeError("audit payload could not be decrypted; check the data encryption key") from exc
        return {
            "id": row["id"],
            "recorded_at": row["recorded_at"],
            "event_type": row["event_type"],
            "subject_id": row["subject_id"],
            "source": row["source"],
            "payload": json.loads(stored_payload),
            "previous_hash": row["previous_hash"],
            "event_hash": row["event_hash"],
        }

    def has_unencrypted_events(self) -> bool:
        with self._lock:
            row = self._db.execute(
                "SELECT COUNT(*) AS count FROM audit_events WHERE payload_encrypted=0"
            ).fetchone()
        return bool(row["count"])

    def verify(self) -> dict[str, Any]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM audit_events ORDER BY id ASC").fetchall()
        previous_hash = GENESIS_HASH
        for row in rows:
            expected = self._hash(
                previous_hash,
                row["recorded_at"],
                row["event_type"],
                row["subject_id"],
                row["source"],
                row["payload_json"],
            )
            if row["previous_hash"] != previous_hash or row["event_hash"] != expected:
                return {
                    "valid": False,
                    "checked_events": len(rows),
                    "head_hash": previous_hash,
                    "error": f"hash-chain mismatch at event {row['id']}",
                }
            if bool(row["payload_encrypted"]):
                if self._fernet is None:
                    return {
                        "valid": False,
                        "checked_events": len(rows),
                        "head_hash": previous_hash,
                        "error": "encrypted payload exists but AXERSA_DATA_ENCRYPTION_KEY is not configured",
                    }
                try:
                    json.loads(self._fernet.decrypt(row["payload_json"].encode("ascii")))
                except (InvalidToken, UnicodeError, json.JSONDecodeError):
                    return {
                        "valid": False,
                        "checked_events": len(rows),
                        "head_hash": previous_hash,
                        "error": f"encrypted payload could not be decrypted at event {row['id']}",
                    }
            previous_hash = row["event_hash"]
        return {
            "valid": True,
            "checked_events": len(rows),
            "head_hash": previous_hash,
            "error": None,
        }

    def close(self) -> None:
        with self._lock:
            self._db.close()
