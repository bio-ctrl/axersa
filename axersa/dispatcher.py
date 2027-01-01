"""Conservative ambient event dispatcher.

Only emits auditable UI/workflow events on observed-state transitions. It does not
send medical recommendations, control devices, or make employment decisions.
"""

from __future__ import annotations

from typing import Any

from axersa.ledger import AuditLedger


class ActionDispatcher:
    def __init__(self, ledger: AuditLedger):
        self.ledger = ledger
        self._last_state: dict[str, str] = {}

    def restore(self, events: list[dict[str, Any]]) -> None:
        for event in events:
            if event["event_type"] == "state.changed" and event["subject_id"]:
                self._last_state[event["subject_id"]] = event["payload"]["to"]

    def dispatch(self, snapshot: dict[str, Any]) -> dict[str, Any] | None:
        subject_id = snapshot["subject_id"]
        current = snapshot["observed_state"]
        previous = self._last_state.get(subject_id)
        self._last_state[subject_id] = current
        if previous == current:
            return None

        event = self.ledger.append(
            "system.trigger",
            {
                "trigger": "observed_state_transition",
                "from": previous,
                "to": current,
                "channel": "local_command_surface",
                "action": "publish_signal_update",
                "message": f"Observed signal pattern changed to {current.replace('_', ' ').lower()}.",
                "safety": "informational_only_no_medical_action",
            },
            subject_id=subject_id,
            source="axersa.dispatcher",
        )
        return event
