from datetime import datetime, timezone

from axersa.simulator import generate_dataset


def test_simulator_generates_14_days_of_labeled_multimodal_data():
    dataset = generate_dataset(
        subject_id="demo-subject",
        days=14,
        seed=7,
        end_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    assert dataset["dataset_kind"] == "SYNTHETIC_DEMO_ONLY"
    assert len(dataset["glucose_readings"]) == 14 * 24
    assert len(dataset["biometric_summaries"]) == 14
    assert len(dataset["ambient_events"]) == 14 * 2
    assert {item["source"] for item in dataset["glucose_readings"]} == {"demo"}
    assert all(item["consent_confirmed"] for item in dataset["ambient_events"])
    assert not any(item["allow_external_processing"] for item in dataset["ambient_events"])
