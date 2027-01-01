from datetime import datetime, timedelta, timezone

from axersa.state_fusion import fuse_subject


def test_glucose_slope_cv_and_30_minute_extrapolation():
    now = datetime.now(timezone.utc)
    glucose = [
        {
            "timestamp": (now - timedelta(minutes=30 - 5 * i)).isoformat(),
            "glucose_mg_dl": 100 + i * 10,
            "source": "custom",
        }
        for i in range(7)
    ]
    wearable = [
        {
            "timestamp": (now - timedelta(minutes=15 - 5 * i)).isoformat(),
            "source": "oura",
            "hrv_ms": 50 + i,
            "heart_rate_bpm": 66,
            "resting_heart_rate_bpm": 58,
            "sleep_minutes": 420,
        }
        for i in range(4)
    ]
    result = fuse_subject("subject-01", glucose, wearable, now=now)
    assert result["observed_state"] == "GLUCOSE_RISING"
    assert result["glucose"]["slope_mg_dl_min"] == 2.0
    assert result["glucose"]["samples_2h"] == 7
    assert result["glucose"]["variability_cv_percent"] > 0
    assert len(result["trajectory_30m"]) == 6
    assert result["trajectory_30m"][-1]["glucose_mg_dl"] == 220.0
    assert result["trajectory_30m"][-1]["method"] == "linear_extrapolation"
    assert result["wearable"]["hrv_ms"] == 53
    assert "not a" in result["projection_note"].lower()


def test_recovery_gap_label_is_rule_transparent():
    now = datetime.now(timezone.utc)
    glucose = [
        {"timestamp": (now - timedelta(minutes=10 - 5 * i)).isoformat(),
         "glucose_mg_dl": 105 + (i % 2), "source": "custom"}
        for i in range(3)
    ]
    wearable = [
        {"timestamp": (now - timedelta(minutes=15 - 5 * i)).isoformat(),
         "source": "garmin", "hrv_ms": value, "sleep_minutes": 300}
        for i, value in enumerate([50, 51, 49, 35])
    ]
    result = fuse_subject("subject-02", glucose, wearable, now=now)
    assert result["observed_state"] == "RECOVERY_SIGNAL_GAP"
    assert result["wearable"]["sleep_gap_vs_8h_reference_minutes"] == 180
    assert result["wearable"]["hrv_delta_percent_vs_recent_median"] < -20


def test_insufficient_data_does_not_invent_metrics():
    result = fuse_subject("subject-03", [], [], now=datetime.now(timezone.utc))
    assert result["observed_state"] == "INSUFFICIENT_DATA"
    assert result["glucose"]["latest_mg_dl"] is None
    assert result["trajectory_30m"] == []


def test_wearable_only_is_not_mislabeled_as_metabolic_state():
    now = datetime.now(timezone.utc)
    wearable = [{
        "timestamp": now.isoformat(), "source": "custom", "hrv_ms": 48
    }]
    result = fuse_subject("subject-05", [], wearable, now=now)
    assert result["observed_state"] == "INSUFFICIENT_DATA"


def test_timezone_and_duplicate_timestamps_are_handled():
    now = datetime.now(timezone.utc)
    points = [
        {"timestamp": now.isoformat(), "glucose_mg_dl": 100},
        {"timestamp": now.isoformat(), "glucose_mg_dl": 110},
    ]
    result = fuse_subject("subject-04", points, [], now=now)
    assert result["glucose"]["slope_mg_dl_min"] is None
    assert result["trajectory_30m"] == []
