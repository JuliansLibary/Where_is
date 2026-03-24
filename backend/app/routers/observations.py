"""
Observations router.

Endpoints consumed by the vision pipeline to record new detections,
and by the frontend to query recent sightings.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import ObjectObservation, Object
from app.schemas.observation import (
    ObservationBatchCreate,
    ObservationCreate,
    ObservationResponse,
    ObservationWithObject,
    RecentObservationsResponse,
)
from app.services import object_service

router = APIRouter(prefix="/observations", tags=["observations"])


# ── Create single observation ─────────────────────────────────────────────────

@router.post("", response_model=ObservationResponse, status_code=status.HTTP_201_CREATED)
async def create_observation(
    body: ObservationCreate,
    db: AsyncSession = Depends(get_db),
) -> ObservationResponse:
    # Verify that the referenced object exists
    stmt = select(Object).where(Object.id == body.object_id)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Object {body.object_id} not found",
        )

    obs_data = body.model_dump(exclude_none=True)
    if "timestamp" not in obs_data:
        obs_data["timestamp"] = datetime.now(timezone.utc)

    obs = ObjectObservation(**obs_data)
    db.add(obs)
    await db.flush()

    return ObservationResponse.model_validate(obs)


# ── Batch create observations ─────────────────────────────────────────────────

@router.post(
    "/batch",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    summary="Batch-insert observations from the vision pipeline",
)
async def create_observations_batch(
    body: ObservationBatchCreate,
    db: AsyncSession = Depends(get_db),
) -> dict:
    created_ids: list[str] = []
    errors: list[dict] = []

    for item in body.observations:
        try:
            # Quick existence check
            stmt = select(Object.id).where(Object.id == item.object_id)
            result = await db.execute(stmt)
            if result.scalar_one_or_none() is None:
                errors.append({
                    "object_id": str(item.object_id),
                    "error": "Object not found",
                })
                continue

            obs_data = item.model_dump(exclude_none=True)
            if "timestamp" not in obs_data:
                obs_data["timestamp"] = datetime.now(timezone.utc)

            obs = ObjectObservation(**obs_data)
            db.add(obs)
            await db.flush()
            created_ids.append(str(obs.id))
        except Exception as exc:  # noqa: BLE001
            errors.append({"object_id": str(item.object_id), "error": str(exc)})

    return {
        "created": len(created_ids),
        "errors": len(errors),
        "ids": created_ids,
        "error_details": errors,
    }


# ── Recent observations ───────────────────────────────────────────────────────

@router.get("/recent", response_model=RecentObservationsResponse)
async def get_recent_observations(
    since_seconds: int = Query(
        60, ge=1, le=86400, description="Return observations from the last N seconds"
    ),
    limit: int = Query(200, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
) -> RecentObservationsResponse:
    observations = await object_service.get_recent_observations(
        db, since_seconds=since_seconds, limit=limit
    )

    items: list[ObservationWithObject] = []
    for obs in observations:
        obj = obs.object  # loaded via selectinload in service
        items.append(
            ObservationWithObject(
                **ObservationResponse.model_validate(obs).model_dump(),
                object_user_name=obj.user_name if obj else None,
                object_auto_label=obj.auto_label if obj else None,
                object_is_active=obj.is_active if obj else True,
            )
        )

    return RecentObservationsResponse(
        items=items,
        total=len(items),
        since_seconds=since_seconds,
    )
