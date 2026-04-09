"""
Cameras router.

CRUD for cameras and calibration parameter management.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Camera
from app.schemas.camera import (
    CalibrationUpdate,
    CameraCreate,
    CameraListResponse,
    CameraResponse,
    CameraUpdate,
)

router = APIRouter(prefix="/cameras", tags=["cameras"])


# ── List ─────────────────────────────────────────────────────────────────────

@router.get("", response_model=CameraListResponse)
async def list_cameras(
    include_inactive: bool = Query(False),
    db: AsyncSession = Depends(get_db),
) -> CameraListResponse:
    stmt = select(Camera)
    if not include_inactive:
        stmt = stmt.where(Camera.is_active == True)  # noqa: E712
    stmt = stmt.order_by(Camera.created_at)

    result = await db.execute(stmt)
    cameras = result.scalars().all()

    count_stmt = select(func.count()).select_from(Camera)
    if not include_inactive:
        count_stmt = count_stmt.where(Camera.is_active == True)  # noqa: E712
    total = (await db.execute(count_stmt)).scalar_one()

    return CameraListResponse(
        items=[CameraResponse.model_validate(c) for c in cameras],
        total=total,
    )


# ── Create ────────────────────────────────────────────────────────────────────

@router.post("", response_model=CameraResponse, status_code=status.HTTP_201_CREATED)
async def create_camera(
    body: CameraCreate,
    db: AsyncSession = Depends(get_db),
) -> CameraResponse:
    camera = Camera(**body.model_dump())
    db.add(camera)
    await db.flush()
    return CameraResponse.model_validate(camera)


# ── Get by ID ─────────────────────────────────────────────────────────────────

@router.get("/{camera_id}", response_model=CameraResponse)
async def get_camera(
    camera_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> CameraResponse:
    stmt = select(Camera).where(Camera.id == camera_id)
    result = await db.execute(stmt)
    camera = result.scalar_one_or_none()
    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found",
        )
    return CameraResponse.model_validate(camera)


# ── Update ────────────────────────────────────────────────────────────────────

@router.put("/{camera_id}", response_model=CameraResponse)
async def update_camera(
    camera_id: uuid.UUID,
    body: CameraUpdate,
    db: AsyncSession = Depends(get_db),
) -> CameraResponse:
    stmt = select(Camera).where(Camera.id == camera_id)
    result = await db.execute(stmt)
    camera = result.scalar_one_or_none()
    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found",
        )

    update_data = body.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields provided for update",
        )

    for key, value in update_data.items():
        setattr(camera, key, value)

    await db.flush()
    return CameraResponse.model_validate(camera)


# ── Delete (soft) ─────────────────────────────────────────────────────────────

@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_camera(
    camera_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    stmt = select(Camera).where(Camera.id == camera_id)
    result = await db.execute(stmt)
    camera = result.scalar_one_or_none()
    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found",
        )
    camera.is_active = False
    await db.flush()


# ── Calibration ───────────────────────────────────────────────────────────────

@router.get("/{camera_id}/calibration", response_model=dict)
async def get_calibration(
    camera_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(Camera).where(Camera.id == camera_id)
    result = await db.execute(stmt)
    camera = result.scalar_one_or_none()
    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found",
        )

    return {
        "camera_id": str(camera.id),
        "camera_name": camera.name,
        "calibration_params": camera.calibration_params or {},
        "is_calibrated": camera.calibration_params is not None,
    }


@router.put("/{camera_id}/calibration", response_model=dict)
async def update_calibration(
    camera_id: uuid.UUID,
    body: CalibrationUpdate,
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(Camera).where(Camera.id == camera_id)
    result = await db.execute(stmt)
    camera = result.scalar_one_or_none()
    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera {camera_id} not found",
        )

    camera.calibration_params = body.calibration_params
    await db.flush()

    return {
        "camera_id": str(camera.id),
        "calibration_params": camera.calibration_params,
        "message": "Calibration updated successfully",
    }
