"""
Objects router.

CRUD and query endpoints for tracked household objects.
"""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.object import (
    ObjectCreate,
    ObjectDetail,
    ObjectListResponse,
    ObjectNameRequest,
    ObjectResponse,
    ObjectUpdate,
    ObservationBrief,
)
from app.services import object_service

router = APIRouter(prefix="/objects", tags=["objects"])


# ── List ─────────────────────────────────────────────────────────────────────

@router.get("", response_model=ObjectListResponse)
async def list_objects(
    category_id: Optional[int] = Query(None, description="Filter by category ID"),
    include_inactive: bool = Query(False, description="Include soft-deleted objects"),
    visible_only: bool = Query(False, description="Only return currently visible objects"),
    search: Optional[str] = Query(None, min_length=1, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> ObjectListResponse:
    skip = (page - 1) * page_size

    if search:
        objects = await object_service.search_objects(
            db, search, include_inactive=include_inactive, limit=page_size
        )
        total = len(objects)
    else:
        objects, total = await object_service.get_all_objects(
            db,
            include_inactive=include_inactive,
            category_id=category_id,
            skip=skip,
            limit=page_size,
        )

    enriched = []
    for obj in objects:
        is_visible = await object_service.is_currently_visible(db, obj.id)
        last_obs = await object_service.get_last_observation(db, obj.id)
        _, obs_total = await object_service.get_object_observations(db, obj.id, skip=0, limit=1)
        item = ObjectResponse(
            **{
                k: v
                for k, v in ObjectResponse.model_validate(obj).model_dump().items()
                if k not in ("is_currently_visible", "observation_count", "last_observation")
            },
            is_currently_visible=is_visible,
            observation_count=obs_total,
            last_observation=ObservationBrief.model_validate(last_obs) if last_obs else None,
        )
        enriched.append(item)

    if visible_only:
        enriched = [o for o in enriched if o.is_currently_visible]

    return ObjectListResponse(
        items=enriched,
        total=total,
        page=page,
        page_size=page_size,
    )


# ── Create ────────────────────────────────────────────────────────────────────

@router.post("", response_model=ObjectResponse, status_code=status.HTTP_201_CREATED)
async def create_object(
    body: ObjectCreate,
    db: AsyncSession = Depends(get_db),
) -> ObjectResponse:
    obj = await object_service.create_object(db, body.model_dump(exclude_none=True))
    return ObjectResponse.model_validate(obj)


# ── Get by ID ─────────────────────────────────────────────────────────────────

@router.get("/{object_id}", response_model=ObjectDetail)
async def get_object(
    object_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ObjectDetail:
    obj = await object_service.get_object_by_id(db, object_id)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Object {object_id} not found",
        )

    last_obs = await object_service.get_last_observation(db, obj.id)
    is_visible = await object_service.is_currently_visible(db, obj.id)
    _, obs_total = await object_service.get_object_observations(db, obj.id, skip=0, limit=1)

    return ObjectDetail(
        **{
            k: v
            for k, v in ObjectResponse.model_validate(obj).model_dump().items()
            if k not in ("is_currently_visible", "observation_count", "last_observation")
        },
        last_observation=ObservationBrief.model_validate(last_obs) if last_obs else None,
        embedding_count=len(obj.embeddings),
        observation_count=obs_total,
        is_currently_visible=is_visible,
    )


# ── Update ────────────────────────────────────────────────────────────────────

@router.put("/{object_id}", response_model=ObjectResponse)
async def update_object(
    object_id: uuid.UUID,
    body: ObjectUpdate,
    db: AsyncSession = Depends(get_db),
) -> ObjectResponse:
    update_data = body.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields provided for update",
        )

    obj = await object_service.update_object(db, object_id, update_data)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Object {object_id} not found",
        )
    return ObjectResponse.model_validate(obj)


# ── Soft delete ───────────────────────────────────────────────────────────────

@router.delete("/{object_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_object(
    object_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    obj = await object_service.soft_delete_object(db, object_id)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Object {object_id} not found",
        )


# ── Set user name ─────────────────────────────────────────────────────────────

@router.post("/{object_id}/name", response_model=ObjectResponse)
async def set_object_name(
    object_id: uuid.UUID,
    body: ObjectNameRequest,
    db: AsyncSession = Depends(get_db),
) -> ObjectResponse:
    try:
        obj = await object_service.name_object(db, object_id, body.user_name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ObjectResponse.model_validate(obj)


# ── Observations ──────────────────────────────────────────────────────────────

@router.get("/{object_id}/observations", response_model=dict)
async def get_object_observations(
    object_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    # Verify the object exists first
    obj = await object_service.get_object_by_id(db, object_id)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Object {object_id} not found",
        )

    skip = (page - 1) * page_size
    observations, total = await object_service.get_object_observations(
        db, object_id, skip=skip, limit=page_size
    )

    return {
        "items": [ObservationBrief.model_validate(o).model_dump() for o in observations],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# ── Visibility check ──────────────────────────────────────────────────────────

@router.get("/{object_id}/visible", response_model=dict)
async def check_object_visible(
    object_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    obj = await object_service.get_object_by_id(db, object_id)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Object {object_id} not found",
        )

    is_visible = await object_service.is_currently_visible(db, obj.id)
    last_obs = await object_service.get_last_observation(db, obj.id)

    return {
        "object_id": str(object_id),
        "is_currently_visible": is_visible,
        "last_observation": (
            ObservationBrief.model_validate(last_obs).model_dump() if last_obs else None
        ),
    }
