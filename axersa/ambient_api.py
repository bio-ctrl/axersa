"""Additive FastAPI routes for daily context and user-initiated ambient notes."""
from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import date, datetime, time, timezone
from uuid import uuid4
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from axersa.ambient_ai import parse_ambient_event
from axersa.ambient_models import (
    AmbientEventInput,
    BiometricSummary,
    GlucoseReading,
)
from axersa.ambient_store import AmbientStore, DuplicateAmbientRecordError
from axersa.ledger import AuditLedger
from axersa.explanation_engine import explain_signal_snapshot
from axersa.service import AxersaService, DuplicateEventError
from axersa.scoring_engine import compute_daily_metabolic_score


def create_ambient_router(
    store: AmbientStore,
    ledger: AuditLedger,
    service: AxersaService,
    *,
    llm_api_key: str | None = None,
    llm_model: str = "gpt-6.3-astra",
) -> APIRouter:
    router = APIRouter()

    @router.post("/api/metabolic/glucose")
    async def record_glucose(reading: GlucoseReading) -> dict[str, Any]:
        payload = reading.model_dump(mode="json")
        payload["trend"] = payload.pop("trend_arrow")
        try:
            event, snapshot = service.ingest_cgm(payload, reading.source)
        except DuplicateEventError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        try:
            store.record_glucose(reading)
        except DuplicateAmbientRecordError:
            # The hash-chained telemetry event is already durable; retain idempotent behavior.
            pass
        return {
            "accepted": True,
            "reading": payload,
            "ledger_event_id": event["id"],
            "observed_state": snapshot["observed_state"],
        }

    @router.post("/api/metabolic/biometrics")
    async def record_biometrics(summary: BiometricSummary) -> dict[str, Any]:
        saved = store.record_biometrics(summary)
        stable_fingerprint = hashlib.sha256(
            json.dumps(saved, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()[:32]
        wearable_payload = {
            "event_id": "ambient-bio-" + stable_fingerprint,
            "subject_id": summary.subject_id,
            "timestamp": datetime.combine(
                summary.summary_date, time.max, tzinfo=timezone.utc
            ).isoformat(),
            "source": summary.source,
            "hrv_ms": summary.hrv_ms,
            "resting_heart_rate_bpm": summary.resting_heart_rate_bpm,
            "sleep_minutes": summary.sleep_minutes,
            "strain_score": summary.strain_score,
        }
        if any(
            wearable_payload[field] is not None
            for field in ("hrv_ms", "resting_heart_rate_bpm", "sleep_minutes", "strain_score")
        ):
            try:
                service.ingest_wearable(wearable_payload)
            except DuplicateEventError:
                # An identical daily summary was already projected into the live signal view.
                pass
        return {"accepted": True, "summary": saved}

    @router.post("/api/ambient/events")
    async def create_ambient_event(event: AmbientEventInput) -> dict[str, Any]:
        analysis = await asyncio.to_thread(
            parse_ambient_event,
            event.raw_text,
            api_key=llm_api_key,
            model=llm_model,
            allow_external_processing=event.allow_external_processing,
        )
        try:
            saved = store.record_ambient_event(event, analysis)
        except DuplicateAmbientRecordError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        # The immutable audit record intentionally excludes raw_text and summary.
        ledger.append(
            "ambient.event.logged",
            {
                "event_id": event.event_id,
                "category": analysis.category,
                "parser": analysis.parser,
                "external_processing_requested": event.allow_external_processing,
                "external_processing_used": analysis.parser == "openai_structured_output",
                "confidence": analysis.confidence,
                "needs_review": analysis.needs_review,
            },
            subject_id=event.subject_id,
            source="axersa.ambient_ai",
        )
        return {"accepted": True, "event": saved}

    @router.get("/api/ambient/events")
    async def list_ambient_events(
        subject_id: str = Query(min_length=2, max_length=80),
        limit: int = Query(default=20, ge=1, le=100),
    ) -> dict[str, Any]:
        events = store.list_ambient_events(subject_id, limit)
        return {"subject_id": subject_id, "events": events, "count": len(events)}

    @router.get("/api/metabolic/score")
    async def daily_score(
        subject_id: str = Query(min_length=2, max_length=80),
        score_date: date | None = None,
    ) -> dict[str, Any]:
        selected_date = score_date or datetime.now(timezone.utc).date()
        glucose, biometrics, ambient = store.get_day_inputs(subject_id, selected_date)
        score = compute_daily_metabolic_score(
            subject_id, selected_date, glucose, biometrics, ambient
        )
        return store.save_daily_score(score)


    @router.get("/api/metabolic/explanation")
    async def explain_subject(
        subject_id: str = Query(min_length=2, max_length=80),
    ) -> dict[str, Any]:
        return explain_signal_snapshot(service.subject_snapshot(subject_id))

    @router.get("/api/ambient/config")
    async def ambient_config() -> dict[str, Any]:
        return {
            "parser_mode": "openai_opt_in_available" if llm_api_key else "local_rules_only",
            "external_processing_requires_per_event_opt_in": True,
            "microphone_capture": "browser SpeechRecognition is user-started and browser-controlled where supported; raw audio is not posted to or stored by Axersa",
            "voice_privacy": "The browser speech service may process audio outside Axersa; users must review transcripts and avoid recording other people without permission.",
            "safety": "Context extraction only; no diagnosis or treatment recommendations.",
        }

    return router
