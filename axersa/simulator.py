"""Deterministic, clearly labeled synthetic multi-modal demo data."""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any


def generate_dataset(
    *,
    subject_id: str = "demo-axersa-user",
    days: int = 14,
    seed: int = 17,
    end_at: datetime | None = None,
) -> dict[str, Any]:
    """Generate an exportable multi-modal dataset; never represents real people."""
    if days < 1 or days > 90:
        raise ValueError("days must be between 1 and 90")
    if not subject_id or len(subject_id) > 80:
        raise ValueError("subject_id must contain 1 to 80 characters")

    rng = random.Random(seed)
    end = (end_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    end = end.replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    glucose: list[dict[str, Any]] = []
    biometrics: list[dict[str, Any]] = []
    ambient: list[dict[str, Any]] = []
    previous_value: float | None = None

    for day_index in range(days):
        day_start = start + timedelta(days=day_index)
        day_text = day_start.date().isoformat()
        daily_phase = day_index * 0.31
        for hour in range(24):
            stamp = day_start + timedelta(hours=hour)
            meal_wave = sum(
                12 * math.exp(-((hour - meal_hour) / 1.7) ** 2)
                for meal_hour in (8, 13, 19)
            )
            value = 108 + 7 * math.sin(hour / 3.8 + daily_phase) + meal_wave
            value += rng.gauss(0, 4.0)
            value = round(max(74.0, min(178.0, value)), 1)
            arrow = "→"
            if previous_value is not None:
                delta = value - previous_value
                arrow = "↑" if delta > 2.5 else ("↓" if delta < -2.5 else "→")
            previous_value = value
            glucose.append(
                {
                    "event_id": f"sim-cgm-{day_index:02d}-{hour:02d}",
                    "subject_id": subject_id,
                    "timestamp": stamp.isoformat(),
                    "glucose_mg_dl": value,
                    "trend_arrow": arrow,
                    "source": "demo",
                }
            )

        biometrics.append(
            {
                "subject_id": subject_id,
                "summary_date": day_text,
                "hrv_ms": round(44 + 5 * math.sin(daily_phase) + rng.uniform(-2, 2), 1),
                "resting_heart_rate_bpm": round(61 + 2 * math.cos(daily_phase) + rng.uniform(-1, 1), 1),
                "sleep_score": round(76 + 8 * math.sin(daily_phase + 0.8) + rng.uniform(-3, 3), 1),
                "sleep_minutes": int(405 + 35 * math.sin(daily_phase + 1.1) + rng.uniform(-18, 18)),
                "strain_score": round(34 + 12 * abs(math.sin(daily_phase + 0.3)) + rng.uniform(-3, 3), 1),
                "source": "demo",
            }
        )

        ambient.extend(
            [
                {
                    "event_id": f"sim-note-{day_index:02d}-meal",
                    "subject_id": subject_id,
                    "timestamp": (day_start + timedelta(hours=8, minutes=10)).isoformat(),
                    "raw_text": "Synthetic demo note: breakfast context logged.",
                    "consent_confirmed": True,
                    "allow_external_processing": False,
                },
                {
                    "event_id": f"sim-note-{day_index:02d}-exercise",
                    "subject_id": subject_id,
                    "timestamp": (day_start + timedelta(hours=17, minutes=30)).isoformat(),
                    "raw_text": "Synthetic demo note: an afternoon walk was logged.",
                    "consent_confirmed": True,
                    "allow_external_processing": False,
                },
            ]
        )

    return {
        "dataset_kind": "SYNTHETIC_DEMO_ONLY",
        "subject_id": subject_id,
        "days": days,
        "generated_at": end.isoformat(),
        "source_notice": "All records are fabricated for software testing and interface demonstration.",
        "glucose_readings": glucose,
        "biometric_summaries": biometrics,
        "ambient_events": ambient,
    }
