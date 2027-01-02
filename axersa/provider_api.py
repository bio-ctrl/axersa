"""Provider connection routes and partner-authorized normalized ingress contracts."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from axersa.ambient_models import BiometricSummary, GlucoseReading
from axersa.ambient_store import AmbientStore
from axersa.config import Settings
from axersa.ledger import AuditLedger
from axersa.providers import ProviderIntegrationError, ProviderIntegrationService
from axersa.service import AxersaService


def _verify_hmac(raw: bytes, header_value: str | None, secret: str | None) -> bool:
    if not secret or not header_value or not header_value.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header_value[7:], expected)


def create_provider_router(
    settings: Settings,
    provider_service: ProviderIntegrationService | None,
    ambient_store: AmbientStore,
    service: AxersaService,
    ledger: AuditLedger,
) -> APIRouter:
    router = APIRouter()

    @router.get("/api/providers/config")
    async def provider_config(
        subject_id: str | None = Query(default=None, min_length=2, max_length=80),
    ) -> dict[str, Any]:
        encryption_ready = bool(settings.token_encryption_key and provider_service)
        connections = (
            provider_service.token_store.list_connections(subject_id)
            if provider_service and subject_id
            else []
        )
        connected = {item["provider"] for item in connections}
        return {
            "providers": [
                {
                    "id": "dexcom",
                    "name": "Dexcom",
                    "type": "official_oauth",
                    "configured": bool(
                        encryption_ready and settings.dexcom_client_id
                        and settings.dexcom_client_secret and settings.dexcom_redirect_uri
                    ),
                    "connected": "dexcom" in connected,
                    "access_note": "Requires a registered Dexcom Developer app; live-data access is subject to Dexcom's review.",
                },
                {
                    "id": "oura",
                    "name": "Oura",
                    "type": "official_oauth",
                    "configured": bool(
                        encryption_ready and settings.oura_client_id
                        and settings.oura_client_secret and settings.oura_redirect_uri
                    ),
                    "connected": "oura" in connected,
                    "access_note": "Requires an Oura API application and user-granted daily data scope.",
                },
                {
                    "id": "abbott",
                    "name": "Abbott FreeStyle Libre",
                    "type": "authorized_partner_ingress",
                    "configured": bool(settings.abbott_partner_ingress_secret),
                    "connected": False,
                    "access_note": "No public self-service OAuth connector is exposed here. Direct sharing requires Abbott authorization/whitelisting; the enabled route is a signed normalized partner feed only.",
                },
                {
                    "id": "garmin",
                    "name": "Garmin Health",
                    "type": "authorized_partner_ingress",
                    "configured": bool(settings.garmin_partner_ingress_secret),
                    "connected": False,
                    "access_note": "Garmin Health API access is a partner program; the enabled route accepts normalized data from an approved relay only.",
                },
                {
                    "id": "apple_healthkit",
                    "name": "Apple HealthKit",
                    "type": "native_ios_bridge",
                    "configured": False,
                    "connected": False,
                    "access_note": "Requires the iOS companion target, HealthKit entitlement, and per-data-type user authorization.",
                },
            ],
            "connections": connections,
            "token_storage": "Fernet-encrypted at rest" if encryption_ready else "disabled until AXERSA_TOKEN_ENCRYPTION_KEY is configured",
            "note": "Source labels and normalized ingress are not vendor account connections unless the vendor OAuth/partner flow is enabled and verified.",
        }

    @router.get("/api/providers/{provider}/connect")
    async def begin_provider_connect(
        provider: str,
        subject_id: str = Query(min_length=2, max_length=80),
    ) -> RedirectResponse:
        if provider_service is None:
            raise HTTPException(status_code=503, detail="encrypted provider storage is not configured")
        try:
            authorization_url = provider_service.start_connect(provider, subject_id)
        except ProviderIntegrationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return RedirectResponse(authorization_url, status_code=302)

    @router.get("/api/providers/{provider}/callback")
    async def finish_provider_connect(
        provider: str,
        code: str | None = None,
        state: str | None = None,
        error: str | None = None,
    ) -> RedirectResponse:
        if provider_service is None:
            raise HTTPException(status_code=503, detail="encrypted provider storage is not configured")
        if error:
            # Consume the one-time state even when the user declines authorization.
            provider_service.token_store.consume_oauth_state(state or "", provider)
            return RedirectResponse(
                "/?provider_error=authorization_denied",
                status_code=303,
            )
        try:
            result = provider_service.finish_connect(provider, code or "", state or "")
        except ProviderIntegrationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return RedirectResponse(
            "/?" + urlencode({
                "provider_connected": result["provider"],
                "subject_id": result["subject_id"],
            }),
            status_code=303,
        )

    @router.post("/api/providers/{provider}/sync")
    async def sync_provider(
        provider: str,
        subject_id: str = Query(min_length=2, max_length=80),
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, Any]:
        if provider_service is None:
            raise HTTPException(status_code=503, detail="encrypted provider storage is not configured")
        selected_end = end_date or datetime.now(timezone.utc).date()
        selected_start = start_date or selected_end.replace(day=1)
        try:
            result = await asyncio.to_thread(
                provider_service.sync, provider, subject_id, selected_start, selected_end
            )
        except ProviderIntegrationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return result

    @router.delete("/api/providers/{provider}")
    async def disconnect_provider(
        provider: str,
        subject_id: str = Query(min_length=2, max_length=80),
    ) -> dict[str, Any]:
        if provider_service is None:
            raise HTTPException(status_code=503, detail="encrypted provider storage is not configured")
        if provider not in {"dexcom", "oura"}:
            raise HTTPException(status_code=404, detail="unknown OAuth provider")
        removed = provider_service.disconnect(provider, subject_id)
        return {"provider": provider, "disconnected": removed}

    @router.post("/api/providers/abbott/partner-ingest")
    async def ingest_abbott_partner_data(request: Request) -> dict[str, Any]:
        if not settings.abbott_partner_ingress_secret:
            raise HTTPException(status_code=503, detail="Abbott partner ingress is not configured")
        raw = await request.body()
        signature = request.headers.get("X-Axersa-Partner-Signature")
        if not _verify_hmac(raw, signature, settings.abbott_partner_ingress_secret):
            raise HTTPException(status_code=401, detail="invalid partner signature")
        try:
            payload = json.loads(raw.decode("utf-8"))
            subject_id = str(payload["subject_id"])
            readings = payload["readings"]
            if not isinstance(readings, list):
                raise ValueError("readings must be a list")
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail="invalid normalized Abbott feed") from exc
        accepted = 0
        skipped = 0
        for row in readings:
            try:
                reading = GlucoseReading(
                    event_id=str(row.get("event_id") or "libre-" + hashlib.sha256(
                        json.dumps(row, sort_keys=True).encode()
                    ).hexdigest()[:24]),
                    subject_id=subject_id,
                    timestamp=row["timestamp"],
                    glucose_mg_dl=row["glucose_mg_dl"],
                    trend_arrow=row.get("trend"),
                    source="libre",
                )
                if row.get("subject_id") not in (None, subject_id):
                    raise ValueError("subject mismatch")
                data = reading.model_dump(mode="json")
                data["trend"] = data.pop("trend_arrow")
                service.ingest_cgm(data, "libre")
                accepted += 1
            except (ValueError, TypeError, KeyError):
                skipped += 1
        ledger.append(
            "partner_ingest.completed",
            {"provider": "abbott_libre", "accepted": accepted, "skipped": skipped,
             "integration_type": "authorized_partner_normalized_feed"},
            subject_id=subject_id,
            source="axersa.partner_ingress",
        )
        return {"provider": "abbott_libre", "accepted": accepted, "skipped": skipped}

    @router.post("/api/providers/garmin/partner-ingest")
    async def ingest_garmin_partner_data(request: Request) -> dict[str, Any]:
        secret = settings.garmin_partner_ingress_secret
        if not secret:
            raise HTTPException(status_code=503, detail="Garmin partner ingress is not configured")
        authorization = request.headers.get("Authorization", "")
        expected = "Bearer " + secret
        if not hmac.compare_digest(authorization, expected):
            raise HTTPException(status_code=401, detail="invalid partner authorization")
        try:
            payload = await request.json()
            summaries = payload["summaries"]
            subject_id = str(payload["subject_id"])
            if not isinstance(summaries, list):
                raise ValueError("summaries must be a list")
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail="invalid normalized Garmin feed") from exc
        accepted = 0
        skipped = 0
        for row in summaries:
            try:
                summary = BiometricSummary(
                    subject_id=subject_id,
                    summary_date=row["summary_date"],
                    hrv_ms=row.get("hrv_ms"),
                    resting_heart_rate_bpm=row.get("resting_heart_rate_bpm"),
                    sleep_score=row.get("sleep_score"),
                    sleep_minutes=row.get("sleep_minutes"),
                    strain_score=row.get("strain_score"),
                    source="garmin",
                )
                saved = ambient_store.record_biometrics(summary)
                wearable_payload = {
                    "subject_id": subject_id,
                    "timestamp": datetime.combine(
                        summary.summary_date, datetime.max.time(), tzinfo=timezone.utc
                    ).isoformat(),
                    "source": "garmin",
                    "hrv_ms": saved.get("hrv_ms"),
                    "resting_heart_rate_bpm": saved.get("resting_heart_rate_bpm"),
                    "sleep_minutes": saved.get("sleep_minutes"),
                    "strain_score": saved.get("strain_score"),
                }
                if any(
                    wearable_payload[field] is not None
                    for field in ("hrv_ms", "resting_heart_rate_bpm", "sleep_minutes", "strain_score")
                ):
                    fingerprint = hashlib.sha256(
                        json.dumps(saved, sort_keys=True, separators=(",", ":")).encode("utf-8")
                    ).hexdigest()[:32]
                    wearable_payload["event_id"] = "garmin-" + fingerprint
                    try:
                        service.ingest_wearable(wearable_payload)
                    except ValueError:
                        # A previously accepted identical summary is safe to replay.
                        pass
                accepted += 1
            except (ValueError, TypeError, KeyError):
                skipped += 1
        ledger.append(
            "partner_ingest.completed",
            {"provider": "garmin_health", "accepted": accepted, "skipped": skipped,
             "integration_type": "authorized_partner_normalized_relay"},
            subject_id=subject_id,
            source="axersa.partner_ingress",
        )
        return {"provider": "garmin_health", "accepted": accepted, "skipped": skipped}

    return router
