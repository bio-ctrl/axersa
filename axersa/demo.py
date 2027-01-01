"""Clearly labeled synthetic signal generator for interface demonstrations."""

from __future__ import annotations

import asyncio
import math
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from axersa.service import AxersaService


async def run_demo_stream(
    service: AxersaService,
    publish: Callable[[dict[str, Any]], Awaitable[None]],
    stop_event: asyncio.Event,
    *,
    interval_seconds: float = 5.0,
) -> None:
    """Emit deterministic demo-only measurements; never represents field data."""
    started = datetime.now(timezone.utc)
    subjects = ("demo-alpha", "demo-bravo", "demo-charlie")
    tick = 0
    while not stop_event.is_set():
        now = datetime.now(timezone.utc)
        elapsed = (now - started).total_seconds()
        for index, subject in enumerate(subjects):
            phase = elapsed / 90.0 + index * 0.9
            glucose = 104 + 9 * math.sin(phase) + 2.5 * math.sin(phase * 2.3)
            hrv = 52 + 7 * math.cos(phase * 0.7 + index)
            heart_rate = 68 + 5 * math.sin(phase * 0.9 + index * 0.5)
            reading = {
                "event_id": f"demo-cgm-{index}-{tick}",
                "subject_id": subject,
                "timestamp": now.isoformat(),
                "glucose_mg_dl": round(glucose, 1),
                "trend": "generated_demo",
                "source": "demo",
            }
            wearable = {
                "event_id": f"demo-wearable-{index}-{tick}",
                "subject_id": subject,
                "timestamp": now.isoformat(),
                "source": "demo",
                "heart_rate_bpm": round(heart_rate, 1),
                "hrv_ms": round(hrv, 1),
                "resting_heart_rate_bpm": round(59 + index * 2, 1),
                "sleep_minutes": 420 - index * 25,
                "strain_score": round(28 + index * 17 + 6 * math.sin(phase), 1),
            }
            service.ingest_cgm(reading, "demo")
            service.ingest_wearable(wearable)
        await publish(
            {
                "type": "snapshot",
                "mode": "DEMO — SYNTHETIC SIGNALS",
                "data": service.snapshot(),
                "actions": service.ledger.list_events(12),
            }
        )
        tick += 1
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except TimeoutError:
            pass
