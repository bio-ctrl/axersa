"""FastAPI application: ingestion, WebSocket fan-out, audit and static UI."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from axersa.ambient_api import create_ambient_router
from axersa.ambient_store import AmbientStore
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

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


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
    ledger = AuditLedger(config.ledger_path)
    service = AxersaService(ledger)
    manager = ConnectionManager()
    ambient_store = AmbientStore(config.ledger_path)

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
    app.include_router(
        create_ambient_router(
            ambient_store,
            ledger,
            service,
            llm_api_key=config.ambient_llm_api_key,
            llm_model=config.ambient_llm_model,
        )
    )
    app.state.demo_task = None
    app.state.demo_stop = None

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
            "ledger": str(config.ledger_path),
            "ledger_integrity": ledger.verify()["valid"],
            "demo_enabled": config.demo_enabled,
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
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")
    return app


app = create_app()
