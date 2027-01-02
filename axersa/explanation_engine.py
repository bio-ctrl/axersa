"""Explain configured descriptive state rules and linear extrapolation inputs.

This module exposes provenance for existing deterministic calculations. It does not
predict clinical outcomes or recommend medical actions.
"""
from __future__ import annotations

from typing import Any


def explain_signal_snapshot(snapshot: dict[str, Any] | None) -> dict[str, Any]:
    if not snapshot:
        return {
            "available": False,
            "observed_state": "INSUFFICIENT_DATA",
            "drivers": ["No signal snapshot is available for this subject."],
            "trajectory": {
                "method": "not_available",
                "points": 0,
                "note": "A trajectory requires timestamped glucose observations.",
            },
            "scope": "Descriptive software explanation only; not a medical assessment.",
        }

    glucose = snapshot.get("glucose") or {}
    wearable = snapshot.get("wearable") or {}
    state = str(snapshot.get("observed_state") or "INSUFFICIENT_DATA")
    sample_count = int(glucose.get("samples_2h") or 0)
    slope = glucose.get("slope_mg_dl_min")
    sleep_gap = wearable.get("sleep_gap_vs_8h_reference_minutes")
    hrv_delta = wearable.get("hrv_delta_percent_vs_recent_median")
    drivers: list[str] = []

    if state == "INSUFFICIENT_DATA":
        drivers.append(
            f"The current rule requires at least two glucose observations in the recent "
            f"two-hour window; {sample_count} were available."
        )
    elif state == "GLUCOSE_RISING":
        drivers.append(
            "The descriptive rising label was emitted because the computed linear slope "
            f"was {slope} mg/dL per minute (configured threshold: 1.5 or greater)."
        )
        drivers.append(
            f"The calculation used {sample_count} glucose samples in the recent two-hour window."
        )
    elif state == "RECOVERY_SIGNAL_GAP":
        if sleep_gap is not None and sleep_gap >= 120:
            drivers.append(
                f"Recorded sleep duration was {sleep_gap} minutes below the software's "
                "eight-hour comparison reference."
            )
        if hrv_delta is None:
            drivers.append("There were not enough HRV observations to calculate a recent median comparison.")
        elif hrv_delta <= -15:
            drivers.append(
                f"HRV was {abs(hrv_delta)}% below the recent median used by the configured rule."
            )
    elif state == "STABLE_SIGNALS":
        drivers.append(
            "The available observations did not meet the configured rising-slope or "
            "recovery-signal-gap transition rules."
        )
    else:
        drivers.append("No explanation rule is registered for this descriptive state label.")

    trajectory_points = snapshot.get("trajectory_30m") or []
    trajectory = {
        "method": "linear_extrapolation" if trajectory_points else "not_available",
        "points": len(trajectory_points),
        "sample_count": sample_count,
        "slope_mg_dl_min": slope,
        "residual_sd_mg_dl": glucose.get("residual_sd_mg_dl"),
        "note": (
            "A straight-line continuation of recent samples, not a validated glucose "
            "forecast. Uncertainty grows with time; do not use it for medical decisions."
            if trajectory_points
            else "Insufficient distinct timestamps for a linear extrapolation."
        ),
    }
    return {
        "available": True,
        "observed_state": state,
        "drivers": drivers,
        "trajectory": trajectory,
        "scope": "Descriptive software explanation only; not a medical assessment or alert.",
    }
