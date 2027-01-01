"""Versioned, additive SQLite tables for context records and daily coverage scores.

The existing audit_events table is not modified. Raw ambient text lives in a
separate, user-manageable table and is intentionally excluded from audit payloads.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from axersa.ambient_models import (
    AmbientEventAnalysis,
    AmbientEventInput,
    BiometricSummary,
    DailyMetabolicScore,
    GlucoseReading,
)


SCHEMA_VERSION = 2


class DuplicateAmbientRecordError(ValueError):
    """Raised when a caller reuses an event identifier."""


class AmbientStore:
    def __init__(self, database_path: str | Path):
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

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
            created_at TEXT NOT NULL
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
            created_at TEXT NOT NULL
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
            PRIMARY KEY(subject_id, score_date)
        );
        """
        with self._lock, self._connection() as connection:
            connection.executescript(schema)
            # Version 2 adds explicit consent-request telemetry without replacing
            # any existing ambient records or the original audit ledger.
            ambient_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(ambient_events)").fetchall()
            }
            if "external_processing_requested" not in ambient_columns:
                connection.execute(
                    "ALTER TABLE ambient_events ADD COLUMN "
                    "external_processing_requested INTEGER NOT NULL DEFAULT 0"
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

    def record_glucose(self, reading: GlucoseReading) -> dict[str, Any]:
        data = reading.model_dump(mode="json")
        try:
            with self._lock, self._connection() as connection:
                connection.execute(
                    """INSERT INTO glucose_readings
                       (event_id, subject_id, timestamp, glucose_mg_dl, trend_arrow, source, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["event_id"], data["subject_id"], data["timestamp"],
                        data["glucose_mg_dl"], data["trend_arrow"], data["source"], self._now(),
                    ),
                )
        except sqlite3.IntegrityError as exc:
            if "event_id" in str(exc).lower() or "unique" in str(exc).lower():
                raise DuplicateAmbientRecordError("glucose event_id already exists") from exc
            raise
        return data

    def record_biometrics(self, summary: BiometricSummary) -> dict[str, Any]:
        data = summary.model_dump(mode="json")
        with self._lock, self._connection() as connection:
            connection.execute(
                """INSERT INTO biometric_summaries
                   (subject_id, summary_date, hrv_ms, resting_heart_rate_bpm,
                    sleep_score, sleep_minutes, strain_score, source, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(subject_id, summary_date, source) DO UPDATE SET
                    hrv_ms=COALESCE(excluded.hrv_ms, biometric_summaries.hrv_ms),
                    resting_heart_rate_bpm=COALESCE(
                        excluded.resting_heart_rate_bpm, biometric_summaries.resting_heart_rate_bpm
                    ),
                    sleep_score=COALESCE(excluded.sleep_score, biometric_summaries.sleep_score),
                    sleep_minutes=COALESCE(excluded.sleep_minutes, biometric_summaries.sleep_minutes),
                    strain_score=COALESCE(excluded.strain_score, biometric_summaries.strain_score),
                    created_at=excluded.created_at""",
                (
                    data["subject_id"], data["summary_date"], data["hrv_ms"],
                    data["resting_heart_rate_bpm"], data["sleep_score"],
                    data["sleep_minutes"], data["strain_score"], data["source"], self._now(),
                ),
            )
        return data

    def record_ambient_event(
        self,
        event: AmbientEventInput,
        analysis: AmbientEventAnalysis,
    ) -> dict[str, Any]:
        data = event.model_dump(mode="json")
        parsed = analysis.model_dump(mode="json")
        try:
            with self._lock, self._connection() as connection:
                connection.execute(
                    """INSERT INTO ambient_events
                       (event_id, subject_id, timestamp, raw_text, category, summary,
                        event_time_hint, entities_json, confidence, needs_review, parser,
                        external_processing, external_processing_requested, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["event_id"], data["subject_id"], data["timestamp"],
                        data["raw_text"], parsed["category"], parsed["summary"],
                        parsed["event_time_hint"], json.dumps(parsed["entities"]),
                        parsed["confidence"], int(parsed["needs_review"]), parsed["parser"],
                        int(parsed["parser"] == "openai_structured_output"),
                        int(data["allow_external_processing"]), self._now(),
                    ),
                )
        except sqlite3.IntegrityError as exc:
            if "unique" in str(exc).lower():
                raise DuplicateAmbientRecordError("ambient event_id already exists") from exc
            raise
        return {
            "event_id": data["event_id"],
            "subject_id": data["subject_id"],
            "timestamp": data["timestamp"],
            "raw_text": data["raw_text"],
            **parsed,
            "external_processing": parsed["parser"] == "openai_structured_output",
            "external_processing_requested": data["allow_external_processing"],
        }

    def get_day_inputs(
        self, subject_id: str, score_date: date
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        start = datetime.combine(score_date, datetime.min.time(), tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        with self._lock, self._connection() as connection:
            glucose = connection.execute(
                """SELECT event_id, timestamp, glucose_mg_dl, trend_arrow, source
                   FROM glucose_readings WHERE subject_id=? AND timestamp>=? AND timestamp<?
                   ORDER BY timestamp""",
                (subject_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            biometrics = connection.execute(
                """SELECT summary_date, hrv_ms, resting_heart_rate_bpm, sleep_score,
                          sleep_minutes, strain_score, source
                   FROM biometric_summaries WHERE subject_id=? AND summary_date=?""",
                (subject_id, score_date.isoformat()),
            ).fetchall()
            ambient = connection.execute(
                """SELECT timestamp, category, summary
                   FROM ambient_events
                   WHERE subject_id=? AND timestamp>=? AND timestamp<?
                   ORDER BY timestamp""",
                (subject_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            has_legacy_ledger = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='audit_events'"
            ).fetchone()
            legacy_events = (
                connection.execute(
                    """SELECT event_type, source, payload_json FROM audit_events
                       WHERE subject_id=? AND event_type IN ('telemetry.cgm', 'telemetry.wearable')
                       ORDER BY id ASC""",
                    (subject_id,),
                ).fetchall()
                if has_legacy_ledger
                else []
            )

        glucose_rows = [dict(row) for row in glucose]
        seen_glucose_ids = {row["event_id"] for row in glucose_rows}
        biometric_by_source: dict[str, dict[str, Any]] = {}
        for row in biometrics:
            item = dict(row)
            source = str(item["source"])
            target = biometric_by_source.setdefault(
                source, {"summary_date": score_date.isoformat(), "source": source}
            )
            for field in (
                "hrv_ms", "resting_heart_rate_bpm", "sleep_score", "sleep_minutes", "strain_score"
            ):
                if item.get(field) is not None:
                    target[field] = item[field]

        for event in legacy_events:
            payload = json.loads(event["payload_json"])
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
                for field in (
                    "hrv_ms", "resting_heart_rate_bpm", "sleep_score",
                    "sleep_minutes", "strain_score",
                ):
                    if payload.get(field) is not None:
                        target[field] = payload[field]

        ambient_rows = [dict(row) for row in ambient]
        return (
            sorted(glucose_rows, key=lambda row: row["timestamp"]),
            list(biometric_by_source.values()),
            ambient_rows,
        )

    def list_ambient_events(self, subject_id: str, limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 100))
        with self._lock, self._connection() as connection:
            rows = connection.execute(
                """SELECT event_id, subject_id, timestamp, raw_text, category, summary,
                          event_time_hint, entities_json, confidence, needs_review, parser,
                          external_processing, external_processing_requested
                   FROM ambient_events WHERE subject_id=? ORDER BY timestamp DESC LIMIT ?""",
                (subject_id, safe_limit),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["entities"] = json.loads(item.pop("entities_json"))
            item["needs_review"] = bool(item["needs_review"])
            item["external_processing"] = bool(item["external_processing"])
            result.append(item)
        return result

    def save_daily_score(self, score: DailyMetabolicScore) -> dict[str, Any]:
        data = score.model_dump(mode="json")
        with self._lock, self._connection() as connection:
            connection.execute(
                """INSERT INTO daily_metabolic_scores
                   (subject_id, score_date, overall_score, status_label, status_color,
                    components_json, data_origin, formula_version, score_basis, computed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(subject_id, score_date) DO UPDATE SET
                    overall_score=excluded.overall_score,
                    status_label=excluded.status_label,
                    status_color=excluded.status_color,
                    components_json=excluded.components_json,
                    data_origin=excluded.data_origin,
                    formula_version=excluded.formula_version,
                    score_basis=excluded.score_basis,
                    computed_at=excluded.computed_at""",
                (
                    data["subject_id"], data["score_date"], data["overall_score"],
                    data["status_label"], data["status_color"],
                    json.dumps(data["components"], sort_keys=True), data["data_origin"],
                    data["formula_version"], data["score_basis"], data["computed_at"],
                ),
            )
        return data
