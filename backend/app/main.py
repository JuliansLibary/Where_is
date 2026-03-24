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
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal, engine
from app.models import Base, Category, Camera
from app.routers import cameras, objects, observations, system, voice, pipeline
from app.ws import manager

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


# ConnectionManager lives in app.ws to avoid circular imports.


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create tables and seed default categories. Shutdown: dispose engine."""
    logger.info("Starting Where_is backend (version %s)...", settings.VERSION)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed default categories + default camera
    async with SessionLocal() as db:
        result = await db.execute(select(Category))
        if result.scalars().first() is None:
            for cat_data in DEFAULT_CATEGORIES:
                db.add(Category(**cat_data))
            await db.commit()
            logger.info("Seeded %d default categories.", len(DEFAULT_CATEGORIES))

        # Ensure the default camera (used by vision pipeline) exists
        default_cam_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
        cam_result = await db.execute(select(Camera).where(Camera.id == default_cam_id))
        if cam_result.scalar_one_or_none() is None:
            db.add(Camera(
                id=default_cam_id,
                name="Hauptkamera",
                rtsp_url="",
                room_name="Hauptraum",
                is_active=True,
            ))
            await db.commit()
            logger.info("Created default camera (ID: %s).", default_cam_id)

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
    app.include_router(pipeline.router, prefix=prefix)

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


# broadcast_observation lives in app.ws — import from there.
