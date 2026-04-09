"""
Where_is FastAPI application.

Entry point for the object-tracking backend.  Sets up:
- CORS middleware
- API routers under /api/v1
- WebSocket hub for real-time observation broadcasts
- Lifespan: DB initialisation + default category seeding
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal, engine
from app.database import Base
from app.models import Category
from app.routers import cameras, objects, observations, system, voice

logger = logging.getLogger(__name__)

# ── Default categories seeded on first boot ───────────────────────────────────

DEFAULT_CATEGORIES = [
    {"name": "Schlüssel", "icon": "🔑"},
    {"name": "Elektronik", "icon": "💻"},
    {"name": "Kleidung", "icon": "👕"},
    {"name": "Dokumente", "icon": "📄"},
    {"name": "Haushalt", "icon": "🏠"},
    {"name": "Sport", "icon": "⚽"},
    {"name": "Sonstiges", "icon": "📦"},
]


# ── WebSocket connection manager ──────────────────────────────────────────────

class ConnectionManager:
    """Manages active WebSocket connections and broadcasts messages."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections.append(websocket)
        logger.info("WebSocket client connected. Total: %d", len(self.active_connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)
        logger.info("WebSocket client disconnected. Total: %d", len(self.active_connections))

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Send a JSON message to all connected clients. Silently drops failed sends."""
        if not self.active_connections:
            return

        payload = json.dumps(message, default=str)
        dead: list[WebSocket] = []

        async with self._lock:
            connections = list(self.active_connections)

        for ws in connections:
            try:
                await ws.send_text(payload)
            except Exception:  # noqa: BLE001
                dead.append(ws)

        if dead:
            async with self._lock:
                for ws in dead:
                    if ws in self.active_connections:
                        self.active_connections.remove(ws)

    async def send_personal(self, websocket: WebSocket, message: dict[str, Any]) -> None:
        await websocket.send_text(json.dumps(message, default=str))


manager = ConnectionManager()


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create tables and seed default categories. Shutdown: dispose engine."""
    logger.info("Starting Where_is backend (version %s)...", settings.VERSION)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed default categories if the table is empty
    async with SessionLocal() as db:
        result = await db.execute(select(Category))
        existing = result.scalars().first()
        if existing is None:
            for cat_data in DEFAULT_CATEGORIES:
                db.add(Category(**cat_data))
            await db.commit()
            logger.info("Seeded %d default categories.", len(DEFAULT_CATEGORIES))

    logger.info("Where_is backend is ready.")
    yield

    await engine.dispose()
    logger.info("Where_is backend shut down.")


# ── Application factory ───────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=(
            "Where_is – Household object tracking via ceiling camera "
            "with a Jarvis-like German voice interface."
        ),
        openapi_url=f"{settings.API_PREFIX}/openapi.json",
        docs_url=f"{settings.API_PREFIX}/docs",
        redoc_url=f"{settings.API_PREFIX}/redoc",
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ───────────────────────────────────────────────────────────────
    prefix = settings.API_PREFIX
    app.include_router(objects.router, prefix=prefix)
    app.include_router(observations.router, prefix=prefix)
    app.include_router(voice.router, prefix=prefix)
    app.include_router(system.router, prefix=prefix)
    app.include_router(cameras.router, prefix=prefix)

    # ── Root health check ─────────────────────────────────────────────────────
    @app.get("/", include_in_schema=False)
    async def root() -> JSONResponse:
        return JSONResponse(
            {"service": settings.PROJECT_NAME, "version": settings.VERSION, "status": "ok"}
        )

    @app.get("/health", include_in_schema=False)
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    # ── WebSocket ─────────────────────────────────────────────────────────────
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await manager.connect(websocket)
        try:
            # Send welcome message
            await manager.send_personal(
                websocket,
                {
                    "type": "connected",
                    "message": "Verbunden mit Where_is Echtzeit-Feed",
                    "version": settings.VERSION,
                },
            )

            # Keep-alive loop: client may send pings or subscribe to filters
            while True:
                try:
                    raw = await asyncio.wait_for(
                        websocket.receive_text(),
                        timeout=settings.WS_HEARTBEAT_INTERVAL,
                    )
                    try:
                        data = json.loads(raw)
                    except json.JSONDecodeError:
                        data = {"type": "raw", "text": raw}

                    if data.get("type") == "ping":
                        await manager.send_personal(websocket, {"type": "pong"})

                except asyncio.TimeoutError:
                    # Send heartbeat
                    await manager.send_personal(websocket, {"type": "heartbeat"})

        except WebSocketDisconnect:
            pass
        except Exception as exc:  # noqa: BLE001
            logger.warning("WebSocket error: %s", exc)
        finally:
            await manager.disconnect(websocket)

    return app


app = create_app()


# ── Expose broadcast helper for use in routers / services ────────────────────

async def broadcast_observation(observation_data: dict[str, Any]) -> None:
    """Broadcast a new observation to all WebSocket clients."""
    await manager.broadcast(
        {
            "type": "new_observation",
            "data": observation_data,
        }
    )
