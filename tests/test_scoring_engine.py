from datetime import date, datetime, timezone

from axersa.scoring_engine import compute_daily_metabolic_score


def test_empty_day_returns_zero_sparse_context():
    score = compute_daily_metabolic_score("subject-01", date(2027, 1, 1), [], [], [])
    assert score.overall_score == 0
    assert score.status_label == "SPARSE_CONTEXT"
    assert score.status_color == "neutral"
    assert score.data_origin == "none"


def test_coverage_score_uses_presence_not_biometric_values():
    day = date(2027, 1, 1)
    stamp = datetime(2027, 1, 1, 8, tzinfo=timezone.utc).isoformat()
    glucose = [
        {"timestamp": datetime(2027, 1, 1, hour, tzinfo=timezone.utc).isoformat(),
         "glucose_mg_dl": 88 + hour, "source": "demo"}
        for hour in range(24)
    ]
    biometrics = [{
        "summary_date": day.isoformat(),
        "hrv_ms": 0.5,
        "resting_heart_rate_bpm": 249,
        "sleep_score": 1,
        "sleep_minutes": 1,
        "strain_score": 99,
        "source": "demo",
    }]
    ambient = [
        {"timestamp": stamp, "category": category}
        for category in ("meal", "exercise", "sleep", "stress")
    ]
    score = compute_daily_metabolic_score("subject-01", day, glucose, biometrics, ambient)
    assert score.overall_score == 100
    assert score.status_label == "WELL_COVERED"
    assert score.status_color == "blue"
    assert score.data_origin == "synthetic"
    assert sum(score.components.values()) == score.overall_score


def test_score_changes_with_coverage_not_metric_magnitude():
    day = date(2027, 1, 1)
    low = [{"timestamp": datetime(2027, 1, 1, 4, tzinfo=timezone.utc).isoformat(),
            "glucose_mg_dl": 50, "source": "custom"}]
    high_value = [{"timestamp": datetime(2027, 1, 1, 4, tzinfo=timezone.utc).isoformat(),
                   "glucose_mg_dl": 500, "source": "custom"}]
    left = compute_daily_metabolic_score("subject-01", day, low, [], [])
    right = compute_daily_metabolic_score("subject-01", day, high_value, [], [])
    assert left.overall_score == right.overall_score
