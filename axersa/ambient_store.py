"""Versioned SQLite storage for health signals, ambient context, and daily scores.

Optional Fernet encryption protects measurement values and free-text notes at rest.
Subject IDs, timestamps, source names, and limited routing metadata remain visible
for indexing and joins. This is an application-layer control, not full-disk encryption.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from cryptography.fernet import Fernet, InvalidToken

from axersa.ambient_models import (
    AmbientEventAnalysis,
    AmbientEventInput,
    BiometricSummary,
    DailyMetabolicScore,
    GlucoseReading,
)


SCHEMA_VERSION = 3
_MEASUREMENT_FIELDS = (
    "hrv_ms", "resting_heart_rate_bpm", "sleep_score", "sleep_minutes", "strain_score"
)


class DuplicateAmbientRecordError(ValueError):
    """Raised when a caller reuses an event identifier."""


class AmbientStore:
    def __init__(self, database_path: str | Path, encryption_key: str | None = None):
        try:
            self._fernet = Fernet(encryption_key.encode("ascii")) if encryption_key else None
        except (ValueError, UnicodeError) as exc:
            raise ValueError("AXERSA_DATA_ENCRYPTION_KEY must be a valid Fernet key") from exc
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

    @property
    def encryption_enabled(self) -> bool:
        return self._fernet is not None

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(str(self.path), timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _encrypt(self, value: dict[str, Any]) -> bytes | None:
        if self._fernet is None:
            return None
        return self._fernet.encrypt(
            json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )

    def _decrypt(self, value: bytes | str | None) -> dict[str, Any] | None:
        if value is None:
            return None
        if self._fernet is None:
            raise RuntimeError(
                "encrypted health records require AXERSA_DATA_ENCRYPTION_KEY"
            )
        try:
            raw = value if isinstance(value, bytes) else value.encode("ascii")
            return json.loads(self._fernet.decrypt(raw).decode("utf-8"))
        except (InvalidToken, UnicodeError, json.JSONDecodeError) as exc:
            raise RuntimeError(
                "health record could not be decrypted; check AXERSA_DATA_ENCRYPTION_KEY"
            ) from exc

    def _initialize(self) -> None:
        schema = """
        CREATE TABLE IF NOT EXISTS axersa_schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS glucose_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            subject_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            glucose_mg_dl REAL NOT NULL CHECK(glucose_mg_dl > 0 AND glucose_mg_dl <= 1000),
            trend_arrow TEXT,
            source TEXT NOT NULL,
            created_at TEXT NOT NULL,
            encrypted_payload BLOB
        );
        CREATE INDEX IF NOT EXISTS idx_glucose_subject_timestamp
            ON glucose_readings(subject_id, timestamp);

        CREATE TABLE IF NOT EXISTS biometric_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id TEXT NOT NULL,
            summary_date TEXT NOT NULL,
            hrv_ms REAL,
            resting_heart_rate_bpm REAL,
            sleep_score REAL,
            sleep_minutes INTEGER,
            strain_score REAL,
            source TEXT NOT NULL,
            created_at TEXT NOT NULL,
            encrypted_payload BLOB,
            UNIQUE(subject_id, summary_date, source)
        );
        CREATE INDEX IF NOT EXISTS idx_biometrics_subject_date
            ON biometric_summaries(subject_id, summary_date);

        CREATE TABLE IF NOT EXISTS ambient_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            subject_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            raw_text TEXT NOT NULL,
            category TEXT NOT NULL,
            summary TEXT NOT NULL,
            event_time_hint TEXT NOT NULL,
            entities_json TEXT NOT NULL,
            confidence REAL NOT NULL,
            needs_review INTEGER NOT NULL,
            parser TEXT NOT NULL,
            external_processing INTEGER NOT NULL,
            external_processing_requested INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            encrypted_payload BLOB
        );
        CREATE INDEX IF NOT EXISTS idx_ambient_subject_timestamp
            ON ambient_events(subject_id, timestamp);

        CREATE TABLE IF NOT EXISTS daily_metabolic_scores (
            subject_id TEXT NOT NULL,
            score_date TEXT NOT NULL,
            overall_score INTEGER NOT NULL CHECK(overall_score >= 0 AND overall_score <= 100),
            status_label TEXT NOT NULL,
            status_color TEXT NOT NULL,
            components_json TEXT NOT NULL,
            data_origin TEXT NOT NULL,
            formula_version TEXT NOT NULL,
            score_basis TEXT NOT NULL,
            computed_at TEXT NOT NULL,
            encrypted_payload BLOB,
            PRIMARY KEY(subject_id, score_date)
        );
        """
        with self._lock, self._connection() as connection:
            connection.executescript(schema)
            migrations = {
                "glucose_readings": {"encrypted_payload": "BLOB"},
                "biometric_summaries": {"encrypted_payload": "BLOB"},
                "ambient_events": {
                    "external_processing_requested": "INTEGER NOT NULL DEFAULT 0",
                    "encrypted_payload": "BLOB",
                },
                "daily_metabolic_scores": {"encrypted_payload": "BLOB"},
            }
            for table, columns_to_add in migrations.items():
                existing = {
                    row["name"]
                    for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
                }
                for column, declaration in columns_to_add.items():
                    if column not in existing:
                        connection.execute(
                            f"ALTER TABLE {table} ADD COLUMN {column} {declaration}"
                        )
            current = connection.execute(
                "SELECT MAX(version) AS version FROM axersa_schema_migrations"
            ).fetchone()["version"]
            if current is not None and int(current) > SCHEMA_VERSION:
                raise RuntimeError(
                    f"database schema version {current} is newer than supported {SCHEMA_VERSION}"
                )
            connection.execute(
                "INSERT OR IGNORE INTO axersa_schema_migrations(version, applied_at) VALUES (?, ?)",
                (SCHEMA_VERSION, datetime.now(timezone.utc).isoformat()),
            )

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def has_unencrypted_data(self) -> bool:
        """Return whether any legacy health/context rows still store values in plaintext."""
        with self._lock, self._connection() as connection:
            for table in (
                "glucose_readings",
                "biometric_summaries",
                "ambient_events",
                "daily_metabolic_scores",
            ):
                row = connection.execute(
                    f"SELECT COUNT(*) AS count FROM {table} WHERE encrypted_payload IS NULL"
                ).fetchone()
                if int(row["count"] or 0) > 0:
                    return True
        return False

    def record_glucose(self, reading: GlucoseReading) -> dict[str, Any]:
        data = reading.model_dump(mode="json")
        encrypted = self._encrypt(data)
        stored_value = 1.0 if encrypted is not None else data["glucose_mg_dl"]
        stored_trend = None if encrypted is not None else data["trend_arrow"]
        try:
            with self._lock, self._connection() as connection:
                connection.execute(
                    """INSERT INTO glucose_readings
                       (event_id, subject_id, timestamp, glucose_mg_dl, trend_arrow,
                        source, created_at, encrypted_payload)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["event_id"], data["subject_id"], data["timestamp"],
                        stored_value, stored_trend, data["source"], self._now(), encrypted,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            if "event_id" in str(exc).lower() or "unique" in str(exc).lower():
                raise DuplicateAmbientRecordError("glucose event_id already exists") from exc
            raise
        return data

    @staticmethod
    def _biometric_plain(row: sqlite3.Row) -> dict[str, Any]:
        return {field: row[field] for field in _MEASUREMENT_FIELDS}

    def record_biometrics(self, summary: BiometricSummary) -> dict[str, Any]:
        incoming = summary.model_dump(mode="json")
        with self._lock, self._connection() as connection:
            existing = connection.execute(
                """SELECT * FROM biometric_summaries
                   WHERE subject_id=? AND summary_date=? AND source=?""",
                (incoming["subject_id"], incoming["summary_date"], incoming["source"]),
            ).fetchone()
            merged = dict(incoming)
            if existing:
                prior = (
                    self._decrypt(existing["encrypted_payload"])
                    if existing["encrypted_payload"] is not None
                    else self._biometric_plain(existing)
                )
                for field in _MEASUREMENT_FIELDS:
                    if merged.get(field) is None:
                        merged[field] = prior.get(field)
            encrypted = self._encrypt(merged)
            measurements = (
                [None] * len(_MEASUREMENT_FIELDS)
                if encrypted is not None
                else [merged.get(field) for field in _MEASUREMENT_FIELDS]
            )
            connection.execute(
                """INSERT INTO biometric_summaries
                   (subject_id, summary_date, hrv_ms, resting_heart_rate_bpm,
                    sleep_score, sleep_minutes, strain_score, source, created_at, encrypted_payload)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(subject_id, summary_date, source) DO UPDATE SET
                    hrv_ms=excluded.hrv_ms,
                    resting_heart_rate_bpm=excluded.resting_heart_rate_bpm,
                    sleep_score=excluded.sleep_score,
                    sleep_minutes=excluded.sleep_minutes,
                    strain_score=excluded.strain_score,
                    encrypted_payload=excluded.encrypted_payload,
                    created_at=excluded.created_at""",
                (
                    merged["subject_id"], merged["summary_date"], *measurements,
                    merged["source"], self._now(), encrypted,
                ),
            )
        return merged

    def record_ambient_event(
        self,
        event: AmbientEventInput,
        analysis: AmbientEventAnalysis,
    ) -> dict[str, Any]:
        data = event.model_dump(mode="json")
        parsed = analysis.model_dump(mode="json")
        full_record = {
            **data,
            **parsed,
            "external_processing": parsed["parser"] == "openai_structured_output",
            "external_processing_requested": data["allow_external_processing"],
        }
        encrypted = self._encrypt(full_record)
        if encrypted is not None:
            stored = {
                "raw_text": "[encrypted]",
                "category": "encrypted",
                "summary": "[encrypted]",
                "event_time_hint": "",
                "entities_json": "[]",
                "confidence": 0.0,
                "needs_review": 1,
                "parser": "encrypted",
            }
        else:
            stored = {
                "raw_text": data["raw_text"],
                "category": parsed["category"],
                "summary": parsed["summary"],
                "event_time_hint": parsed["event_time_hint"],
                "entities_json": json.dumps(parsed["entities"]),
                "confidence": parsed["confidence"],
                "needs_review": int(parsed["needs_review"]),
                "parser": parsed["parser"],
            }
        try:
            with self._lock, self._connection() as connection:
                connection.execute(
                    """INSERT INTO ambient_events
                       (event_id, subject_id, timestamp, raw_text, category, summary,
                        event_time_hint, entities_json, confidence, needs_review, parser,
                        external_processing, external_processing_requested, created_at,
                        encrypted_payload)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["event_id"], data["subject_id"], data["timestamp"],
                        stored["raw_text"], stored["category"], stored["summary"],
                        stored["event_time_hint"], stored["entities_json"], stored["confidence"],
                        stored["needs_review"], stored["parser"],
                        int(full_record["external_processing"]),
                        int(full_record["external_processing_requested"]),
                        self._now(), encrypted,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            if "unique" in str(exc).lower():
                raise DuplicateAmbientRecordError("ambient event_id already exists") from exc
            raise
        return full_record

    def get_day_inputs(
        self, subject_id: str, score_date: date
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        start = datetime.combine(score_date, datetime.min.time(), tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        with self._lock, self._connection() as connection:
            glucose = connection.execute(
                """SELECT event_id, subject_id, timestamp, glucose_mg_dl, trend_arrow,
                          source, encrypted_payload
                   FROM glucose_readings WHERE subject_id=? AND timestamp>=? AND timestamp<?
                   ORDER BY timestamp""",
                (subject_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            biometrics = connection.execute(
                """SELECT * FROM biometric_summaries
                   WHERE subject_id=? AND summary_date=?""",
                (subject_id, score_date.isoformat()),
            ).fetchall()
            ambient = connection.execute(
                """SELECT * FROM ambient_events
                   WHERE subject_id=? AND timestamp>=? AND timestamp<?
                   ORDER BY timestamp""",
                (subject_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            has_legacy_ledger = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='audit_events'"
            ).fetchone()
            legacy_events = (
                connection.execute(
                    """SELECT event_type, source, payload_json, payload_encrypted
                       FROM audit_events
                       WHERE subject_id=? AND event_type IN ('telemetry.cgm', 'telemetry.wearable')
                       ORDER BY id ASC""",
                    (subject_id,),
                ).fetchall()
                if has_legacy_ledger
                else []
            )

        glucose_rows: list[dict[str, Any]] = []
        seen_glucose_ids: set[str] = set()
        for row in glucose:
            item = dict(row)
            encrypted_payload = item.pop("encrypted_payload", None)
            if encrypted_payload is not None:
                item.update(self._decrypt(encrypted_payload) or {})
            glucose_rows.append(item)
            seen_glucose_ids.add(str(item["event_id"]))

        biometric_by_source: dict[str, dict[str, Any]] = {}
        for row in biometrics:
            item = dict(row)
            encrypted_payload = item.pop("encrypted_payload", None)
            if encrypted_payload is not None:
                item.update(self._decrypt(encrypted_payload) or {})
            source = str(item["source"])
            target = biometric_by_source.setdefault(
                source, {"summary_date": score_date.isoformat(), "source": source}
            )
            for field in _MEASUREMENT_FIELDS:
                if item.get(field) is not None:
                    target[field] = item[field]

        for event in legacy_events:
            raw_payload = event["payload_json"]
            if bool(event["payload_encrypted"]):
                decoded = self._decrypt(raw_payload)
                payload = decoded or {}
            else:
                payload = json.loads(raw_payload)
            stamp_value = payload.get("timestamp")
            if not stamp_value:
                continue
            try:
                stamp = datetime.fromisoformat(str(stamp_value))
                stamp = stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
                stamp = stamp.astimezone(timezone.utc)
            except ValueError:
                continue
            if stamp.date() != score_date:
                continue
            if event["event_type"] == "telemetry.cgm":
                event_id = str(payload.get("event_id", ""))
                if event_id not in seen_glucose_ids and payload.get("glucose_mg_dl") is not None:
                    glucose_rows.append({
                        "event_id": event_id,
                        "timestamp": stamp.isoformat(),
                        "glucose_mg_dl": payload["glucose_mg_dl"],
                        "trend_arrow": payload.get("trend"),
                        "source": payload.get("source") or event["source"],
                    })
                    seen_glucose_ids.add(event_id)
            elif event["event_type"] == "telemetry.wearable":
                source = str(payload.get("source") or event["source"] or "custom")
                target = biometric_by_source.setdefault(
                    source, {"summary_date": score_date.isoformat(), "source": source}
                )
                for field in _MEASUREMENT_FIELDS:
                    if payload.get(field) is not None:
                        target[field] = payload[field]

        ambient_rows: list[dict[str, Any]] = []
        for row in ambient:
            item = dict(row)
            encrypted_payload = item.pop("encrypted_payload", None)
            if encrypted_payload is not None:
                item.update(self._decrypt(encrypted_payload) or {})
            item["needs_review"] = bool(item.get("needs_review"))
            item["entities"] = (
                item.get("entities")
                if "entities" in item
                else json.loads(item.pop("entities_json", "[]"))
            )
            ambient_rows.append(item)

        return (
            sorted(glucose_rows, key=lambda row: row["timestamp"]),
            list(biometric_by_source.values()),
            ambient_rows,
        )

    def list_ambient_events(self, subject_id: str, limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 100))
        with self._lock, self._connection() as connection:
            rows = connection.execute(
                """SELECT * FROM ambient_events
                   WHERE subject_id=? ORDER BY timestamp DESC LIMIT ?""",
                (subject_id, safe_limit),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            encrypted_payload = item.pop("encrypted_payload", None)
            if encrypted_payload is not None:
                item.update(self._decrypt(encrypted_payload) or {})
            if "entities_json" in item:
                encoded_entities = json.loads(item.pop("entities_json"))
                if "entities" not in item:
                    item["entities"] = encoded_entities
            item["needs_review"] = bool(item["needs_review"])
            item["external_processing"] = bool(item["external_processing"])
            item["external_processing_requested"] = bool(item["external_processing_requested"])
            result.append(item)
        return result

    def save_daily_score(self, score: DailyMetabolicScore) -> dict[str, Any]:
        data = score.model_dump(mode="json")
        encrypted = self._encrypt(data)
        if encrypted is not None:
            stored = {
                "overall_score": 0,
                "status_label": "ENCRYPTED",
                "status_color": "neutral",
                "components_json": "{}",
                "data_origin": "encrypted",
                "score_basis": "Encrypted score; returned only after in-memory computation.",
            }
        else:
            stored = {
                "overall_score": data["overall_score"],
                "status_label": data["status_label"],
                "status_color": data["status_color"],
                "components_json": json.dumps(data["components"], sort_keys=True),
                "data_origin": data["data_origin"],
                "score_basis": data["score_basis"],
            }
        with self._lock, self._connection() as connection:
            connection.execute(
                """INSERT INTO daily_metabolic_scores
                   (subject_id, score_date, overall_score, status_label, status_color,
                    components_json, data_origin, formula_version, score_basis, computed_at,
                    encrypted_payload)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(subject_id, score_date) DO UPDATE SET
                    overall_score=excluded.overall_score,
                    status_label=excluded.status_label,
                    status_color=excluded.status_color,
                    components_json=excluded.components_json,
                    data_origin=excluded.data_origin,
                    formula_version=excluded.formula_version,
                    score_basis=excluded.score_basis,
                    computed_at=excluded.computed_at,
                    encrypted_payload=excluded.encrypted_payload""",
                (
                    data["subject_id"], data["score_date"], stored["overall_score"],
                    stored["status_label"], stored["status_color"], stored["components_json"],
                    stored["data_origin"], data["formula_version"], stored["score_basis"],
                    data["computed_at"], encrypted,
                ),
            )
        return data
