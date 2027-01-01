"""Additive contracts for metabolic context and user-initiated ambient notes.

These models describe observations and data coverage. They do not diagnose or
recommend treatment, medication, insulin dosing, or health actions.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AxersaModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must include a timezone")
    return value.astimezone(timezone.utc)


class GlucoseReading(AxersaModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()), min_length=8, max_length=80)
    subject_id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.:-]+$")
    timestamp: datetime
    glucose_mg_dl: float = Field(gt=0, le=1000)
    trend_arrow: str | None = Field(default=None, max_length=24)
    source: Literal["dexcom", "libre", "nightscout", "apple_healthkit", "custom", "demo"] = "custom"

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return _aware_utc(value)


class BiometricSummary(AxersaModel):
    subject_id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.:-]+$")
    summary_date: date
    hrv_ms: float | None = Field(default=None, gt=0, le=500)
    resting_heart_rate_bpm: float | None = Field(default=None, ge=20, le=250)
    sleep_score: float | None = Field(default=None, ge=0, le=100)
    sleep_minutes: int | None = Field(default=None, ge=0, le=1440)
    strain_score: float | None = Field(default=None, ge=0, le=100)
    source: Literal["apple_watch", "apple_healthkit", "oura", "garmin", "custom", "demo"] = "custom"

    @model_validator(mode="after")
    def require_a_measurement(self) -> "BiometricSummary":
        if all(
            value is None
            for value in (
                self.hrv_ms,
                self.resting_heart_rate_bpm,
                self.sleep_score,
                self.sleep_minutes,
                self.strain_score,
            )
        ):
            raise ValueError("at least one biometric measurement is required")
        return self


class AmbientEventInput(AxersaModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()), min_length=8, max_length=80)
    subject_id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.:-]+$")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    raw_text: str = Field(min_length=1, max_length=2000)
    consent_confirmed: bool
    allow_external_processing: bool = False

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return _aware_utc(value)

    @model_validator(mode="after")
    def require_explicit_consent(self) -> "AmbientEventInput":
        if not self.consent_confirmed:
            raise ValueError("explicit consent is required before storing an ambient note")
        if self.allow_external_processing and not self.consent_confirmed:
            raise ValueError("external processing requires explicit consent")
        return self


AmbientCategory = Literal[
    "meal", "exercise", "sleep", "stress", "symptom", "medication", "context", "unknown"
]


class AmbientEventAnalysis(AxersaModel):
    category: AmbientCategory
    summary: str = Field(min_length=1, max_length=240)
    event_time_hint: str = Field(default="", max_length=80)
    entities: list[str] = Field(default_factory=list, max_length=12)
    confidence: float = Field(ge=0, le=1)
    needs_review: bool
    parser: Literal["local_rules", "openai_structured_output", "local_fallback"] = "local_rules"


class DailyMetabolicScore(AxersaModel):
    subject_id: str
    score_date: date
    overall_score: int = Field(ge=0, le=100)
    status_label: Literal["SPARSE_CONTEXT", "PARTIAL_CONTEXT", "WELL_COVERED"]
    status_color: Literal["neutral", "amber", "blue"]
    components: dict[str, int]
    data_origin: Literal["none", "synthetic", "observed", "mixed"]
    formula_version: str = "coverage-v1"
    score_basis: str = (
        "Context and signal coverage only; not a measure of health, glucose control, "
        "recovery, or medical readiness."
    )
    computed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
