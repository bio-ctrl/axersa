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


GENESIS_HASH = "0" * 64


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class AuditLedger:
    def __init__(self, path: str | Path):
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
        serialized = canonical_json(payload)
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
                        previous_hash, event_hash)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        recorded,
                        event_type,
                        subject_id,
                        source,
                        serialized,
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

    @staticmethod
    def _decode(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "recorded_at": row["recorded_at"],
            "event_type": row["event_type"],
            "subject_id": row["subject_id"],
            "source": row["source"],
            "payload": json.loads(row["payload_json"]),
            "previous_hash": row["previous_hash"],
            "event_hash": row["event_hash"],
        }

    def verify(self) -> dict[str, Any]:
        events = self.all_events()
        previous_hash = GENESIS_HASH
        for event in events:
            expected = self._hash(
                previous_hash,
                event["recorded_at"],
                event["event_type"],
                event["subject_id"],
                event["source"],
                canonical_json(event["payload"]),
            )
            if event["previous_hash"] != previous_hash or event["event_hash"] != expected:
                return {
                    "valid": False,
                    "checked_events": len(events),
                    "head_hash": previous_hash,
                    "error": f"hash-chain mismatch at event {event['id']}",
                }
            previous_hash = event["event_hash"]
        return {
            "valid": True,
            "checked_events": len(events),
            "head_hash": previous_hash,
            "error": None,
        }

    def close(self) -> None:
        with self._lock:
            self._db.close()
