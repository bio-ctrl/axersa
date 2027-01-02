"""Local-only AI companion routes for Axersa.

The companion talks only to a loopback OpenAI-compatible model server. It never
falls back to a hosted model or forwards telemetry to a remote endpoint.
"""
from __future__ import annotations

import ipaddress
import os
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from axersa.service import AxersaService


class CompanionChatRequest(BaseModel):
    subject_id: str = Field(min_length=2, max_length=80)
    message: str = Field(min_length=1, max_length=2000)


def _local_model_base_url() -> str | None:
    raw = os.getenv(
        "AXERSA_LOCAL_MODEL_BASE_URL",
        "http://127.0.0.1:8000/v1",
    ).strip().rstrip("/")
    try:
        parsed = urlsplit(raw)
        if parsed.scheme != "http" or not parsed.hostname or parsed.username or parsed.password:
            return None
        host = parsed.hostname.lower()
        if host != "localhost":
            try:
                if not ipaddress.ip_address(host).is_loopback:
                    return None
            except ValueError:
                return None
        if parsed.query or parsed.fragment:
            return None
        return raw
    except ValueError:
        return None


def _clinical_action_request(message: str) -> bool:
    import re

    pattern = (
        r"\b(insulin|dose|dosage|medication|medicine|diagnos\w*|treatment|"
        r"correction factor|hypoglyc\w*|hyperglyc\w*|emergency|"
        r"what should i (eat|take|do)|should i (eat|take|change|do)|what do i do|"
        r"how much (insulin|medicine)|change my (dose|insulin)|"
        r"interpret.{0,35}(glucose|blood sugar|reading)|"
        r"is this.{0,35}(safe|unsafe|dangerous|normal|low|high|urgent)|"
        r"am i.{0,25}(safe|okay|ok)|does this.{0,35}(mean|look like))\b"
    )
    return re.search(pattern, message, flags=re.IGNORECASE) is not None


def _safe_signal_context(snapshot: dict) -> dict:
    glucose = snapshot.get("glucose") or {}
    wearable = snapshot.get("wearable") or {}
    return {
        "subject_id": snapshot.get("subject_id"),
        "updated_at": snapshot.get("updated_at"),
        "observed_state": snapshot.get("observed_state"),
        "glucose": {
            key: glucose.get(key)
            for key in (
                "latest_mg_dl",
                "samples_2h",
                "slope_mg_dl_min",
                "variability_cv_percent",
                "source",
            )
        },
        "wearable": {
            key: wearable.get(key)
            for key in (
                "heart_rate_bpm",
                "hrv_ms",
                "sleep_minutes",
                "source",
            )
        },
        "scope": "Descriptive source observations only; not a medical assessment.",
    }


def create_companion_router(service: AxersaService) -> APIRouter:
    router = APIRouter()

    @router.get("/api/companion/status")
    async def companion_status() -> dict:
        base_url = _local_model_base_url()
        if not base_url:
            return {
                "connected": False,
                "runtime": "local_model",
                "model": None,
                "detail": "Configure a loopback-only local model endpoint.",
            }
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(2.0, connect=1.0),
                trust_env=False,
            ) as client:
                response = await client.get(base_url + "/models")
                response.raise_for_status()
                models = response.json().get("data", [])
            model_id = os.getenv("AXERSA_LOCAL_MODEL_ID") or (
                models[0].get("id") if models and isinstance(models[0], dict) else None
            )
            return {
                "connected": bool(model_id),
                "runtime": "OpenAI-compatible local model",
                "model": model_id,
                "detail": "Inference stays on this Axersa host." if model_id else "No model is published by the local runtime.",
            }
        except (httpx.HTTPError, ValueError, TypeError):
            return {
                "connected": False,
                "runtime": "local_model",
                "model": None,
                "detail": "No local model server is reachable at the configured loopback address.",
            }

    @router.post("/api/companion/chat")
    async def companion_chat(request: CompanionChatRequest) -> dict:
        snapshot = service.subject_snapshot(request.subject_id)
        if not snapshot:
            raise HTTPException(status_code=404, detail="No signal record exists for that subject.")
        if _clinical_action_request(request.message):
            return {
                "answer": (
                    "I can help organize and explain recorded information, but I can't diagnose, "
                    "recommend treatment, or advise on medication or insulin. For decisions about "
                    "care, use your established care plan and diabetes care team."
                ),
                "runtime": "Axersa safety boundary",
                "model": None,
            }

        base_url = _local_model_base_url()
        if not base_url:
            raise HTTPException(
                status_code=503,
                detail="A loopback-only local model endpoint is not configured.",
            )

        system_message = (
            "You are Axi, the Axersa diabetes data companion. You are an informational "
            "software assistant, not a clinician. Help the user understand only the supplied "
            "source observations, data coverage, timestamps, and transparent descriptive trends. "
            "Never diagnose, label a glucose value as safe or unsafe, recommend food, exercise, "
            "medication, insulin, doses, correction factors, or treatment; do not perform triage "
            "or override a care plan. If asked for any of those, say you cannot advise and direct "
            "the user to their established care plan and diabetes care team. Never invent missing "
            "measurements, thresholds, events, or provider connections. Identify synthetic/demo "
            "data as synthetic when the source says demo. Keep answers concise and kind. The "
            "provided context is sensitive and must not be repeated beyond what answers the request."
        )
        context = _safe_signal_context(snapshot)
        user_message = (
            "Current Axersa signal context (JSON):\n"
            + __import__("json").dumps(context, sort_keys=True, separators=(",", ":"))
            + "\n\nUser question: "
            + request.message
        )
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(45.0, connect=1.5),
                trust_env=False,
            ) as client:
                model_id = os.getenv("AXERSA_LOCAL_MODEL_ID")
                if not model_id:
                    models_response = await client.get(base_url + "/models")
                    models_response.raise_for_status()
                    models = models_response.json().get("data", [])
                    model_id = models[0].get("id") if models else None
                if not model_id:
                    raise HTTPException(status_code=503, detail="The local model runtime has no loaded model.")
                response = await client.post(
                    base_url + "/chat/completions",
                    json={
                        "model": model_id,
                        "messages": [
                            {"role": "system", "content": system_message},
                            {"role": "user", "content": user_message},
                        ],
                        "temperature": 0.2,
                        "max_tokens": 500,
                        "reasoning_effort": "low",
                    },
                )
                response.raise_for_status()
                payload = response.json()
            answer = payload["choices"][0]["message"]["content"]
            if isinstance(answer, list):
                answer = " ".join(
                    part.get("text", "") for part in answer if isinstance(part, dict)
                ).strip()
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("The local model returned an empty response.")
            return {"answer": answer.strip(), "runtime": "local_model", "model": model_id}
        except HTTPException:
            raise
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
            raise HTTPException(
                status_code=502,
                detail="The local model did not return a usable response. Check its local server log.",
            ) from None

    return router
