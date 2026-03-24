"""
System router.

Health checks, statistics, and overall platform status.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import Object, ObjectObservation, Camera, VoiceCommandLog, Category
from app.services.object_service import get_recent_observations

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status", response_model=dict)
async def get_system_status(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Health check endpoint.

    Returns basic counts and camera statuses. Suitable for readiness probes.
    """
    # Object counts
    total_objects_stmt = select(func.count()).select_from(Object)
    active_objects_stmt = select(func.count()).select_from(Object).where(Object.is_active == True)  # noqa: E712

    total_objects = (await db.execute(total_objects_stmt)).scalar_one()
    active_objects = (await db.execute(active_objects_stmt)).scalar_one()

    # Cameras
    cameras_stmt = select(Camera).where(Camera.is_active == True)  # noqa: E712
    cameras_result = await db.execute(cameras_stmt)
    active_cameras = cameras_result.scalars().all()

    # Recent activity (last 5 minutes)
    recent_obs = await get_recent_observations(db, since_seconds=300, limit=1)

    # DB connection check
    try:
        await db.execute(text("SELECT 1"))
        db_healthy = True
    except Exception:  # noqa: BLE001
        db_healthy = False

    return {
        "status": "healthy" if db_healthy else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": settings.VERSION,
        "database": {
            "healthy": db_healthy,
            "total_objects": total_objects,
            "active_objects": active_objects,
        },
        "cameras": [
            {
                "id": str(cam.id),
                "name": cam.name,
                "room": cam.room_name,
                "is_active": cam.is_active,
            }
            for cam in active_cameras
        ],
        "recent_activity": {
            "has_activity_last_5min": len(recent_obs) > 0,
        },
    }


@router.get("/stats", response_model=dict)
async def get_system_stats(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Aggregated statistics for dashboard display.
    """
    # Objects by category
    stmt = (
        select(
            Category.name.label("category_name"),
            Category.icon.label("category_icon"),
            func.count(Object.id).label("object_count"),
        )
        .outerjoin(Object, Object.category_id == Category.id)
        .group_by(Category.id, Category.name, Category.icon)
        .order_by(func.count(Object.id).desc())
    )
    result = await db.execute(stmt)
    categories_stats = [
        {
            "category": row.category_name,
            "icon": row.category_icon,
            "count": row.object_count,
        }
        for row in result.all()
    ]

    # Objects without category
    uncategorized_stmt = (
        select(func.count())
        .select_from(Object)
        .where(Object.category_id == None, Object.is_active == True)  # noqa: E711, E712
    )
    uncategorized = (await db.execute(uncategorized_stmt)).scalar_one()

    # Observation counts over last 24h
    from datetime import timedelta
    cutoff_24h = datetime.now(timezone.utc) - timedelta(hours=24)
    cutoff_1h = datetime.now(timezone.utc) - timedelta(hours=1)
    cutoff_5m = datetime.now(timezone.utc) - timedelta(minutes=5)

    obs_24h = (
        await db.execute(
            select(func.count())
            .select_from(ObjectObservation)
            .where(ObjectObservation.timestamp >= cutoff_24h)
        )
    ).scalar_one()

    obs_1h = (
        await db.execute(
            select(func.count())
            .select_from(ObjectObservation)
            .where(ObjectObservation.timestamp >= cutoff_1h)
        )
    ).scalar_one()

    obs_5m = (
        await db.execute(
            select(func.count())
            .select_from(ObjectObservation)
            .where(ObjectObservation.timestamp >= cutoff_5m)
        )
    ).scalar_one()

    # Voice command stats
    total_voice = (
        await db.execute(select(func.count()).select_from(VoiceCommandLog))
    ).scalar_one()

    success_voice = (
        await db.execute(
            select(func.count())
            .select_from(VoiceCommandLog)
            .where(VoiceCommandLog.success == True)  # noqa: E712
        )
    ).scalar_one()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "objects": {
            "by_category": categories_stats,
            "uncategorized": uncategorized,
        },
        "observations": {
            "last_5_minutes": obs_5m,
            "last_hour": obs_1h,
            "last_24_hours": obs_24h,
        },
        "voice_commands": {
            "total": total_voice,
            "successful": success_voice,
            "success_rate": round(success_voice / total_voice, 3) if total_voice else 0.0,
        },
    }
