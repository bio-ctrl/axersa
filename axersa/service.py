"""In-memory live projection backed by the durable audit ledger."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from axersa.dispatcher import ActionDispatcher
from axersa.ledger import AuditLedger
from axersa.state_fusion import fuse_subject


class DuplicateEventError(ValueError):
    pass


class AxersaService:
    def __init__(self, ledger: AuditLedger):
        self.ledger = ledger
        self.subjects: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self.states: dict[str, dict[str, Any]] = {}
        self._event_ids: dict[str, int] = {}
        self.dispatcher = ActionDispatcher(ledger)
        events = ledger.all_events()
        self.dispatcher.restore(events)
        for event in events:
            payload = event["payload"]
            if event["event_type"] in {"telemetry.cgm", "telemetry.wearable"}:
                event_id = payload.get("event_id")
                if event_id:
                    self._event_ids[event_id] = event["id"]
                subject_id = event["subject_id"]
                if not subject_id:
                    continue
                bucket = self.subjects.setdefault(subject_id, {"glucose": [], "wearable": []})
                key = "glucose" if event["event_type"] == "telemetry.cgm" else "wearable"
                bucket[key].append(payload)
        for subject_id, data in self.subjects.items():
            self.states[subject_id] = fuse_subject(subject_id, data["glucose"], data["wearable"])

    def _record(
        self, event_type: str, payload: dict[str, Any], source: str
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None]:
        event_id = payload["event_id"]
        if event_id in self._event_ids:
            raise DuplicateEventError(f"event_id already ingested (ledger event {self._event_ids[event_id]})")
        subject_id = payload["subject_id"]
        # The ledger timestamp is ingestion time; the payload retains device sample time.
        event = self.ledger.append(
            event_type, payload, subject_id=subject_id, source=source
        )
        self._event_ids[event_id] = event["id"]
        bucket = self.subjects.setdefault(subject_id, {"glucose": [], "wearable": []})
        key = "glucose" if event_type == "telemetry.cgm" else "wearable"
        bucket[key].append(payload)
        snapshot = fuse_subject(subject_id, bucket["glucose"], bucket["wearable"])
        previous_state = self.states.get(subject_id, {}).get("observed_state")
        self.states[subject_id] = snapshot
        state_event = None
        if previous_state != snapshot["observed_state"]:
            state_event = self.ledger.append(
                "state.changed",
                {
                    "from": previous_state,
                    "to": snapshot["observed_state"],
                    "signals": snapshot,
                    "classification_scope": "descriptive_only",
                },
                subject_id=subject_id,
                source="axersa.state_fusion",
            )
            self.dispatcher.dispatch(snapshot)
        return event, snapshot, state_event

    def ingest_cgm(self, payload: dict[str, Any], source: str) -> tuple[dict[str, Any], dict[str, Any]]:
        event, snapshot, _ = self._record("telemetry.cgm", payload, source)
        return event, snapshot

    def ingest_wearable(self, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        source = payload.get("source", "custom")
        event, snapshot, _ = self._record("telemetry.wearable", payload, source)
        return event, snapshot

    def snapshot(self) -> dict[str, Any]:
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "subjects": sorted(
                self.states.values(), key=lambda item: item["subject_id"]
            ),
            "safety": "Descriptive telemetry only; not medical or cognitive assessment.",
        }

    def subject_snapshot(self, subject_id: str) -> dict[str, Any] | None:
        return self.states.get(subject_id)

    def fleet_summary(self) -> dict[str, Any]:
        subjects = list(self.states.values())
        return {
            "subject_count": len(subjects),
            "states": {
                state: sum(1 for row in subjects if row["observed_state"] == state)
                for state in sorted({row["observed_state"] for row in subjects})
            },
            "subjects": [
                {
                    "subject_id": row["subject_id"],
                    "observed_state": row["observed_state"],
                    "last_glucose_mg_dl": row["glucose"]["latest_mg_dl"],
                    "last_heart_rate_bpm": row["wearable"]["heart_rate_bpm"],
                    "updated_at": row["updated_at"],
                }
                for row in subjects
            ],
            "scope": "Pseudonymous operations overview, not employee ranking or fitness-for-duty.",
        }
