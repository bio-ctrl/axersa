"""FastAPI application: ingestion, WebSocket fan-out, audit and static UI."""

from __future__ import annotations

import asyncio
from contextlib import suppress
import ipaddress
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from axersa.ambient_api import create_ambient_router
from axersa.companion_api import create_companion_router
from axersa.ambient_store import AmbientStore
from axersa.auth import AuthManager, SESSION_TTL_SECONDS
from axersa.config import Settings
from axersa.demo import run_demo_stream
from axersa.ingestion import (
    SUPPORTED_CGM_PROVIDERS,
    parse_cgm_payload,
    parse_wearable_payload,
    verify_webhook_signature,
)
from axersa.ledger import AuditLedger
from axersa.models import IngestReceipt
from axersa.service import AxersaService, DuplicateEventError
from axersa.provider_store import ProviderStore
from axersa.providers import ProviderIntegrationService
from axersa.provider_api import create_provider_router

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
UI_DIST_DIR = WEB_DIR / "ui" / "dist"


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=1024)


def _is_loopback_host(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False



class ConnectionManager:
    def __init__(self) -> None:
        self.connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self.connections.discard(websocket)

    async def broadcast(self, message: dict[str, Any]) -> None:
        async with self._lock:
            connections = list(self.connections)
        stale: list[WebSocket] = []
        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        if stale:
            async with self._lock:
                for connection in stale:
                    self.connections.discard(connection)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings.from_env()
    loopback = _is_loopback_host(config.host)
    if not loopback and not config.data_encryption_key:
        raise RuntimeError(
            "Non-loopback binding requires AXERSA_DATA_ENCRYPTION_KEY for sensitive records"
        )
    ledger = AuditLedger(config.ledger_path, config.data_encryption_key)
    service = AxersaService(ledger)
    manager = ConnectionManager()
    ambient_store = AmbientStore(config.ledger_path, config.data_encryption_key)

    auth_enabled = bool(config.admin_password_hash)
    if config.admin_password_hash and not config.session_secret:
        raise RuntimeError("AXERSA_SESSION_SECRET is required when admin authentication is enabled")
    if not loopback and (not config.admin_password_hash or not config.session_secret):
        raise RuntimeError(
            "Non-loopback binding requires AXERSA_ADMIN_PASSWORD_HASH and AXERSA_SESSION_SECRET"
        )
    if not loopback and not config.cookie_secure:
        raise RuntimeError(
            "Non-loopback binding requires AXERSA_COOKIE_SECURE=true behind HTTPS"
        )
    if not loopback and not config.webhook_secret:
        raise RuntimeError(
            "Non-loopback binding requires AXERSA_WEBHOOK_SECRET for signed ingestion routes"
        )
    if not loopback and (
        ledger.has_unencrypted_events() or ambient_store.has_unencrypted_data()
    ):
        raise RuntimeError(
            "Non-loopback deployment blocked: legacy plaintext records exist. "
            "Use a new encrypted database or complete a reviewed offline migration first."
        )
    auth_manager = (
        AuthManager(config.admin_password_hash, config.session_secret)
        if auth_enabled and config.session_secret and config.admin_password_hash
        else None
    )

    provider_store = (
        ProviderStore(config.ledger_path, config.token_encryption_key)
        if config.token_encryption_key
        else None
    )
    provider_service = (
        ProviderIntegrationService(config, provider_store, ambient_store, service, ledger)
        if provider_store
        else None
    )

    app = FastAPI(
        title="Axersa",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url=None,
        description="Local-first biometric telemetry and descriptive signal trends.",
    )
    app.state.settings = config
    app.state.ledger = ledger
    app.state.service = service
    app.state.manager = manager
    app.state.ambient_store = ambient_store
    app.state.provider_store = provider_store
    app.state.provider_service = provider_service
    app.state.auth_enabled = auth_enabled
    app.include_router(
        create_provider_router(config, provider_service, ambient_store, service, ledger)
    )
    app.include_router(
        create_ambient_router(
            ambient_store,
            ledger,
            service,
            llm_api_key=config.ambient_llm_api_key,
            llm_model=config.ambient_llm_model,
        )
    )
    app.include_router(create_companion_router(service))
    app.state.demo_task = None
    app.state.demo_stop = None

    @app.middleware("http")
    async def authenticate_api_requests(request: Request, call_next):
        path = request.url.path
        if not auth_enabled or not path.startswith("/api/"):
            return await call_next(request)
        public_paths = {
            "/api/health",
            "/api/auth/status",
            "/api/auth/login",
        }
        signed_ingress = (
            (config.webhook_secret and (
                path.startswith("/api/ingest/cgm/")
                or path == "/api/ingest/wearable"
            ))
            or (
                path == "/api/providers/abbott/partner-ingest"
                and config.abbott_partner_ingress_secret
            )
            or (
                path == "/api/providers/garmin/partner-ingest"
                and config.garmin_partner_ingress_secret
            )
        )
        if path not in public_paths and not signed_ingress:
            session = auth_manager.verify_session(request.cookies.get("axersa_session")) if auth_manager else None
            if not session:
                return JSONResponse({"detail": "authentication required"}, status_code=401)
            if request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
                origin = request.headers.get("origin")
                host = request.headers.get("host", "")
                if origin:
                    try:
                        if urlsplit(origin).netloc.lower() != host.lower():
                            return JSONResponse({"detail": "cross-origin request rejected"}, status_code=403)
                    except ValueError:
                        return JSONResponse({"detail": "invalid request origin"}, status_code=403)
                if not auth_manager.valid_csrf(
                    session,
                    request.cookies.get("axersa_csrf"),
                    request.headers.get("X-CSRF-Token"),
                ):
                    return JSONResponse({"detail": "CSRF validation failed"}, status_code=403)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "microphone=(self), camera=(), geolocation=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; connect-src 'self' wss:; img-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
        )
        if request.url.scheme == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.get("/api/auth/status")
    async def auth_status() -> dict[str, Any]:
        return {"auth_enabled": auth_enabled}

    @app.post("/api/auth/login")
    async def auth_login(payload: LoginRequest, request: Request, response: Response):
        if not auth_manager:
            return {"authenticated": True, "auth_enabled": False}
        origin = request.headers.get("origin")
        host = request.headers.get("host", "")
        if origin and urlsplit(origin).netloc.lower() != host.lower():
            raise HTTPException(status_code=403, detail="cross-origin login rejected")
        remote_key = request.client.host if request.client else "unknown"
        if not auth_manager.authenticate(payload.password, remote_key):
            raise HTTPException(status_code=401, detail="invalid credentials or login temporarily locked")
        session_token, csrf_token = auth_manager.issue_session()
        secure_cookie = config.cookie_secure or request.url.scheme == "https"
        response.set_cookie(
            "axersa_session",
            session_token,
            httponly=True,
            secure=secure_cookie,
            samesite="lax",
            max_age=SESSION_TTL_SECONDS,
            path="/",
        )
        response.set_cookie(
            "axersa_csrf",
            csrf_token,
            httponly=False,
            secure=secure_cookie,
            samesite="strict",
            max_age=SESSION_TTL_SECONDS,
            path="/",
        )
        return {"authenticated": True, "expires_in": SESSION_TTL_SECONDS}

    @app.get("/api/auth/me")
    async def auth_me(request: Request) -> dict[str, Any]:
        if not auth_enabled:
            return {"authenticated": True, "role": "local"}
        session = auth_manager.verify_session(request.cookies.get("axersa_session")) if auth_manager else None
        if not session:
            raise HTTPException(status_code=401, detail="authentication required")
        return {"authenticated": True, "role": "admin", "expires_at": session["exp"]}

    @app.post("/api/auth/logout")
    async def auth_logout(response: Response):
        response.delete_cookie(
            "axersa_session", path="/", httponly=True, secure=config.cookie_secure,
            samesite="lax",
        )
        response.delete_cookie(
            "axersa_csrf", path="/", httponly=False, secure=config.cookie_secure,
            samesite="lax",
        )
        return {"authenticated": False}

    async def publish_snapshot(mode: str = "LIVE INGEST") -> None:
        await manager.broadcast(
            {
                "type": "snapshot",
                "mode": mode,
                "data": service.snapshot(),
                "actions": ledger.list_events(20),
            }
        )

    async def authenticate(request: Request, raw_body: bytes) -> None:
        signature = request.headers.get("X-Axersa-Signature")
        if not verify_webhook_signature(raw_body, signature, config.webhook_secret):
            raise HTTPException(status_code=401, detail="invalid webhook signature")

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "axersa",
            "ledger_integrity": ledger.verify()["valid"],
            "demo_enabled": config.demo_enabled,
            "authentication_required": auth_enabled,
        }

    @app.get("/api/config")
    async def api_config() -> dict[str, Any]:
        return {
            "demo_enabled": config.demo_enabled,
            "mode": "DEMO AVAILABLE" if config.demo_enabled else "LIVE INGEST",
            "safety": "Descriptive telemetry only; not medical or cognitive assessment.",
            "providers": sorted(SUPPORTED_CGM_PROVIDERS),
        }

    @app.get("/api/state")
    async def state() -> dict[str, Any]:
        return service.snapshot()

    @app.get("/api/fleet")
    async def fleet() -> dict[str, Any]:
        return service.fleet_summary()

    @app.get("/api/timeline")
    async def timeline(subject_id: str | None = None) -> dict[str, Any]:
        subjects = service.subjects
        if subject_id is None:
            subject_id = next(iter(sorted(subjects)), None)
        if subject_id is None or subject_id not in subjects:
            return {"subject_id": subject_id, "glucose": [], "hrv": []}
        data = subjects[subject_id]
        return {
            "subject_id": subject_id,
            "glucose": [
                {"timestamp": item["timestamp"], "value": item["glucose_mg_dl"],
                 "source": item.get("source", "unknown")}
                for item in data["glucose"][-60:]
            ],
            "hrv": [
                {"timestamp": item["timestamp"], "value": item.get("hrv_ms"),
                 "source": item.get("source", "unknown")}
                for item in data["wearable"][-60:]
                if item.get("hrv_ms") is not None
            ],
            "projection": (service.subject_snapshot(subject_id) or {}).get("trajectory_30m", []),
        }

    @app.get("/api/ledger")
    async def get_ledger(limit: int = 40, before_id: int | None = None) -> dict[str, Any]:
        events = ledger.list_events(limit=limit, before_id=before_id)
        return {"events": events, "count": len(events)}

    @app.get("/api/ledger/verify")
    async def verify_ledger() -> dict[str, Any]:
        return ledger.verify()

    @app.post("/api/ingest/cgm/{provider}")
    async def ingest_cgm(provider: str, request: Request) -> IngestReceipt:
        raw = await request.body()
        await authenticate(request, raw)
        try:
            reading, source = parse_cgm_payload(provider, raw)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors(include_url=False)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        payload = reading.model_dump(mode="json")
        payload["source"] = source
        try:
            event, _ = service.ingest_cgm(payload, source)
        except DuplicateEventError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        await publish_snapshot()
        return IngestReceipt(
            event_id=payload["event_id"],
            ledger_event_id=event["id"],
            source=source,
            recorded_at=event["recorded_at"],
        )

    @app.post("/api/ingest/wearable")
    async def ingest_wearable(request: Request) -> IngestReceipt:
        raw = await request.body()
        await authenticate(request, raw)
        try:
            reading = parse_wearable_payload(raw)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors(include_url=False)) from exc
        payload = reading.model_dump(mode="json")
        try:
            event, _ = service.ingest_wearable(payload)
        except DuplicateEventError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        await publish_snapshot()
        return IngestReceipt(
            event_id=payload["event_id"],
            ledger_event_id=event["id"],
            source=payload["source"],
            recorded_at=event["recorded_at"],
        )

    @app.post("/api/demo/start")
    async def demo_start() -> dict[str, Any]:
        if not config.demo_enabled:
            raise HTTPException(status_code=403, detail="demo stream is disabled")
        if app.state.demo_task and not app.state.demo_task.done():
            return {"running": True, "mode": "DEMO — SYNTHETIC SIGNALS"}
        stop_event = asyncio.Event()
        app.state.demo_stop = stop_event
        app.state.demo_task = asyncio.create_task(
            run_demo_stream(service, publish_snapshot, stop_event)
        )
        return {"running": True, "mode": "DEMO — SYNTHETIC SIGNALS"}

    @app.post("/api/demo/stop")
    async def demo_stop() -> dict[str, Any]:
        task = app.state.demo_task
        stop_event = app.state.demo_stop
        if stop_event:
            stop_event.set()
        if task:
            with suppress(asyncio.CancelledError):
                await task
        app.state.demo_task = None
        app.state.demo_stop = None
        await publish_snapshot("LIVE INGEST")
        return {"running": False, "mode": "LIVE INGEST"}

    @app.websocket("/ws/live")
    async def websocket_live(websocket: WebSocket) -> None:
        origin = websocket.headers.get("origin")
        host = websocket.headers.get("host", "")
        if origin:
            try:
                if urlsplit(origin).netloc.lower() != host.lower():
                    await websocket.close(code=4403)
                    return
            except ValueError:
                await websocket.close(code=4403)
                return
        if auth_enabled:
            session = auth_manager.verify_session(websocket.cookies.get("axersa_session")) if auth_manager else None
            if not session:
                await websocket.close(code=4401)
                return
        await manager.connect(websocket)
        try:
            await websocket.send_json(
                {"type": "snapshot", "mode": "CONNECTED", "data": service.snapshot(),
                 "actions": ledger.list_events(20)}
            )
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            await manager.disconnect(websocket)
        except Exception:
            await manager.disconnect(websocket)

    @app.get("/")
    async def index() -> FileResponse:
        built_index = UI_DIST_DIR / "index.html"
        return FileResponse(built_index if built_index.is_file() else WEB_DIR / "index.html")

    @app.get("/legacy", include_in_schema=False)
    async def legacy_index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")
    if UI_DIST_DIR.is_dir():
        app.mount("/ui-assets", StaticFiles(directory=UI_DIST_DIR), name="ui-assets")
    return app


app = create_app()
