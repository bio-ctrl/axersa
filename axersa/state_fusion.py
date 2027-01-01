"""Deterministic descriptive signal processing (not a clinical model)."""

from __future__ import annotations

import math
import statistics
from datetime import datetime, timedelta, timezone
from typing import Any, Sequence


def _parse_time(value: str | datetime) -> datetime:
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _linear_slope(points: Sequence[dict[str, Any]]) -> tuple[float | None, float | None]:
    """Return least-squares mg/dL per minute slope and residual standard deviation."""
    if len(points) < 2:
        return None, None
    ordered = sorted(points, key=lambda p: _parse_time(p["timestamp"]))
    origin = _parse_time(ordered[0]["timestamp"])
    xs = [(_parse_time(p["timestamp"]) - origin).total_seconds() / 60 for p in ordered]
    ys = [float(p["glucose_mg_dl"]) for p in ordered]
    mean_x, mean_y = statistics.mean(xs), statistics.mean(ys)
    variance_x = sum((x - mean_x) ** 2 for x in xs)
    if variance_x <= 0:
        return None, None
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / variance_x
    intercept = mean_y - slope * mean_x
    residuals = [y - (intercept + slope * x) for x, y in zip(xs, ys)]
    residual_sd = math.sqrt(sum(r * r for r in residuals) / max(1, len(residuals) - 2))
    return slope, residual_sd


def fuse_subject(
    subject_id: str,
    glucose_points: Sequence[dict[str, Any]],
    wearable_points: Sequence[dict[str, Any]],
    *,
    now: datetime | None = None,
    projection_minutes: int = 30,
) -> dict[str, Any]:
    """Fuse observed measurements and publish an explicitly heuristic trend snapshot."""
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    recent_cutoff = current - timedelta(hours=2)
    glucose = sorted(
        [p for p in glucose_points if _parse_time(p["timestamp"]) >= recent_cutoff],
        key=lambda p: _parse_time(p["timestamp"]),
    )
    wearable = sorted(wearable_points, key=lambda p: _parse_time(p["timestamp"]))
    latest_glucose = glucose[-1] if glucose else None
    latest_wearable = wearable[-1] if wearable else None

    slope, residual_sd = _linear_slope(glucose[-12:])
    values = [float(p["glucose_mg_dl"]) for p in glucose]
    mean_glucose = statistics.mean(values) if values else None
    glucose_sd = statistics.pstdev(values) if len(values) > 1 else 0.0
    coefficient_variation = (
        100.0 * glucose_sd / mean_glucose if mean_glucose and len(values) > 1 else None
    )
    time_in_reference_percent = (
        100.0 * sum(70 <= value <= 180 for value in values) / len(values) if values else None
    )

    hrv_values = [float(p["hrv_ms"]) for p in wearable if p.get("hrv_ms") is not None]
    hrv_latest = hrv_values[-1] if hrv_values else None
    hrv_baseline = statistics.median(hrv_values[:-1]) if len(hrv_values) >= 4 else None
    hrv_delta_pct = (
        (hrv_latest - hrv_baseline) / hrv_baseline * 100
        if hrv_latest is not None and hrv_baseline not in (None, 0)
        else None
    )
    resting_hr = next(
        (float(p["resting_heart_rate_bpm"]) for p in reversed(wearable)
         if p.get("resting_heart_rate_bpm") is not None), None
    )
    heart_rate = next(
        (float(p["heart_rate_bpm"]) for p in reversed(wearable)
         if p.get("heart_rate_bpm") is not None), None
    )
    sleep_minutes = next(
        (int(p["sleep_minutes"]) for p in reversed(wearable)
         if p.get("sleep_minutes") is not None), None
    )
    strain_score = next(
        (float(p["strain_score"]) for p in reversed(wearable)
         if p.get("strain_score") is not None), None
    )
    sleep_gap_minutes = max(0, 480 - sleep_minutes) if sleep_minutes is not None else None

    # Labels are descriptive patterns, never cognitive states or health-risk predictions.
    if len(glucose) < 2:
        observed_state = "INSUFFICIENT_DATA"
    elif slope is not None and slope >= 1.5:
        observed_state = "GLUCOSE_RISING"
    elif sleep_gap_minutes is not None and sleep_gap_minutes >= 120 and (
        hrv_delta_pct is None or hrv_delta_pct <= -15
    ):
        observed_state = "RECOVERY_SIGNAL_GAP"
    else:
        observed_state = "STABLE_SIGNALS"

    trajectory = []
    if latest_glucose is not None and slope is not None:
        last_value = float(latest_glucose["glucose_mg_dl"])
        for minute in range(5, projection_minutes + 1, 5):
            trajectory.append(
                {"minutes_ahead": minute,
                 "glucose_mg_dl": round(last_value + slope * minute, 1),
                 "method": "linear_extrapolation"}
            )

    return {
        "subject_id": subject_id,
        "observed_state": observed_state,
        "state_note": "Descriptive signal label only; not a clinical or cognitive assessment.",
        "glucose": {
            "latest_mg_dl": float(latest_glucose["glucose_mg_dl"]) if latest_glucose else None,
            "slope_mg_dl_min": round(slope, 4) if slope is not None else None,
            "variability_cv_percent": round(coefficient_variation, 2)
            if coefficient_variation is not None else None,
            "time_in_reference_percent": round(time_in_reference_percent, 1)
            if time_in_reference_percent is not None else None,
            "samples_2h": len(glucose),
            "residual_sd_mg_dl": round(residual_sd, 2) if residual_sd is not None else None,
            "source": latest_glucose.get("source") if latest_glucose else None,
            "timestamp": latest_glucose.get("timestamp") if latest_glucose else None,
        },
        "wearable": {
            "heart_rate_bpm": heart_rate,
            "hrv_ms": hrv_latest,
            "hrv_delta_percent_vs_recent_median": round(hrv_delta_pct, 1)
            if hrv_delta_pct is not None else None,
            "resting_heart_rate_bpm": resting_hr,
            "sleep_minutes": sleep_minutes,
            "strain_score": strain_score,
            "sleep_gap_vs_8h_reference_minutes": sleep_gap_minutes,
            "source": latest_wearable.get("source") if latest_wearable else None,
            "timestamp": latest_wearable.get("timestamp") if latest_wearable else None,
        },
        "trajectory_30m": trajectory,
        "projection_note": (
            "A straight-line extrapolation of recent samples; uncertainty grows with time. "
            "Not a glucose forecast or medical alert."
        ),
        "updated_at": current.isoformat(),
    }


def fuse_all(
    subjects: dict[str, dict[str, list[dict[str, Any]]]], *, now: datetime | None = None
) -> list[dict[str, Any]]:
    return [
        fuse_subject(subject_id, data["glucose"], data["wearable"], now=now)
        for subject_id, data in sorted(subjects.items())
    ]
