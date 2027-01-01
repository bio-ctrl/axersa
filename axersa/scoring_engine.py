"""Transparent daily signal/context coverage index (not a health or readiness score)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from axersa.ambient_models import DailyMetabolicScore


def compute_daily_metabolic_score(
    subject_id: str,
    score_date: date,
    glucose_readings: list[dict[str, Any]],
    biometric_summaries: list[dict[str, Any]],
    ambient_events: list[dict[str, Any]],
) -> DailyMetabolicScore:
    """Compute a 0-100 completeness index using data presence, never physiological values.

    Four equally weighted components (25 points each):
    - glucose_coverage: up to 24 timestamped readings/day;
    - biometric_coverage: presence of five optional daily biometric fields;
    - context_coverage: up to four distinct user-logged context categories;
    - time_coverage: how many of four six-hour UTC blocks contain an observation.

    Values such as glucose, HRV, resting heart rate, sleep score, and strain are
    intentionally not judged as good or bad. This score describes coverage only.
    """
    glucose_points = min(25, round(min(len(glucose_readings), 24) / 24 * 25))

    biometric_fields = (
        "hrv_ms",
        "resting_heart_rate_bpm",
        "sleep_score",
        "sleep_minutes",
        "strain_score",
    )
    present_fields = 0
    if biometric_summaries:
        latest = biometric_summaries[-1]
        present_fields = sum(latest.get(field) is not None for field in biometric_fields)
    biometric_points = round(present_fields / len(biometric_fields) * 25)

    categories = {
        str(event.get("category"))
        for event in ambient_events
        if event.get("category") and event.get("category") != "unknown"
    }
    context_points = round(min(len(categories), 4) / 4 * 25)

    observed_times: list[datetime] = []
    for row in glucose_readings:
        try:
            stamp = datetime.fromisoformat(str(row["timestamp"]))
            observed_times.append(stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc))
        except (KeyError, TypeError, ValueError):
            continue
    for row in ambient_events:
        try:
            stamp = datetime.fromisoformat(str(row["timestamp"]))
            observed_times.append(stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc))
        except (KeyError, TypeError, ValueError):
            continue
    blocks = {
        min(3, max(0, stamp.astimezone(timezone.utc).hour // 6))
        for stamp in observed_times
        if stamp.astimezone(timezone.utc).date() == score_date
    }
    time_points = round(len(blocks) / 4 * 25)

    components = {
        "glucose_coverage": glucose_points,
        "biometric_coverage": biometric_points,
        "context_coverage": context_points,
        "time_coverage": time_points,
    }
    total = max(0, min(100, sum(components.values())))
    if total < 30:
        label, color = "SPARSE_CONTEXT", "neutral"
    elif total < 70:
        label, color = "PARTIAL_CONTEXT", "amber"
    else:
        label, color = "WELL_COVERED", "blue"

    sources = {str(row.get("source")) for row in glucose_readings + biometric_summaries}
    if not sources and not ambient_events:
        origin = "none"
    elif sources and sources <= {"demo"}:
        origin = "synthetic"
    elif "demo" in sources:
        origin = "mixed"
    else:
        origin = "observed"

    return DailyMetabolicScore(
        subject_id=subject_id,
        score_date=score_date,
        overall_score=total,
        status_label=label,
        status_color=color,
        components=components,
        data_origin=origin,
        computed_at=datetime.now(timezone.utc),
    )
