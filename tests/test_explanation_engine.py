from axersa.explanation_engine import explain_signal_snapshot


def test_rising_state_explains_rule_threshold_and_trajectory_inputs():
    explanation = explain_signal_snapshot({
        "observed_state": "GLUCOSE_RISING",
        "glucose": {
            "samples_2h": 8,
            "slope_mg_dl_min": 1.8,
            "residual_sd_mg_dl": 2.1,
        },
        "wearable": {},
        "trajectory_30m": [{"minutes_ahead": 5, "glucose_mg_dl": 126}],
    })
    assert explanation["available"] is True
    assert explanation["observed_state"] == "GLUCOSE_RISING"
    assert "1.5 or greater" in explanation["drivers"][0]
    assert explanation["trajectory"]["method"] == "linear_extrapolation"
    assert "not a validated" in explanation["trajectory"]["note"]


def test_insufficient_state_explains_missing_observations():
    explanation = explain_signal_snapshot({
        "observed_state": "INSUFFICIENT_DATA",
        "glucose": {"samples_2h": 1},
        "wearable": {},
        "trajectory_30m": [],
    })
    assert "1 were available" in explanation["drivers"][0]
    assert explanation["trajectory"]["method"] == "not_available"


def test_missing_snapshot_returns_safe_explanation():
    explanation = explain_signal_snapshot(None)
    assert explanation["available"] is False
    assert explanation["trajectory"]["points"] == 0
