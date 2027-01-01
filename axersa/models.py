"""Validated, vendor-neutral telemetry contracts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TelemetryBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    event_id: str = Field(default_factory=lambda: str(uuid4()), min_length=8, max_length=80)
    subject_id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.:-]+$")
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value.astimezone(timezone.utc)


class CGMReading(TelemetryBase):
    glucose_mg_dl: float = Field(gt=0, le=1000)
    trend: str | None = Field(default=None, max_length=40)


class WearableReading(TelemetryBase):
    source: Literal["apple_watch", "apple_healthkit", "oura", "garmin", "custom", "demo"] = "custom"
    heart_rate_bpm: float | None = Field(default=None, ge=20, le=250)
    hrv_ms: float | None = Field(default=None, gt=0, le=500)
    resting_heart_rate_bpm: float | None = Field(default=None, ge=20, le=250)
    sleep_minutes: int | None = Field(default=None, ge=0, le=1440)
    strain_score: float | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def require_measurement(self) -> "WearableReading":
        if all(
            value is None
            for value in (
                self.heart_rate_bpm,
                self.hrv_ms,
                self.resting_heart_rate_bpm,
                self.sleep_minutes,
                self.strain_score,
            )
        ):
            raise ValueError("at least one wearable measurement is required")
        return self


class IngestReceipt(BaseModel):
    accepted: bool = True
    event_id: str
    ledger_event_id: int
    source: str
    recorded_at: datetime


class LedgerVerification(BaseModel):
    valid: bool
    checked_events: int
    head_hash: str
    error: str | None = None
