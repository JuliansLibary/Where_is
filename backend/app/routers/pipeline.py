"""
Pipeline router – consumed exclusively by the vision pipeline service.

The vision pipeline does NOT know object UUIDs in advance.  It sends raw
detection data (track_id, CLIP embedding, bbox, position, class name) and
the backend resolves / creates the corresponding Object via register_detection.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services import object_service
from app.ws import broadcast_observation

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


# ── Incoming payload schemas (vision pipeline format) ────────────────────────

class BboxPayload(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float
    cx_norm: float = 0.0
    cy_norm: float = 0.0
    w_norm: float = 0.0
    h_norm: float = 0.0


class PositionPayload(BaseModel):
    x: float
    y: float


class DetectionPayload(BaseModel):
    camera_id: Optional[str] = None
    track_id: int
    class_name: str = Field(..., max_length=100)
    confidence: float = Field(..., ge=0.0, le=1.0)
    embedding: list[float] = Field(..., min_length=1, max_length=2048)
    bbox: BboxPayload
    position: PositionPayload
    timestamp: Optional[float] = None
    is_new_track: bool = False
    track_age: int = 0


class DetectionBatchPayload(BaseModel):
    observations: list[DetectionPayload] = Field(..., min_length=1, max_length=500)


# ── Response schemas ──────────────────────────────────────────────────────────

class DetectionResult(BaseModel):
    object_id: str
    observation_id: str
    is_new_object: bool
    display_name: str


class BatchResult(BaseModel):
    created: int
    errors: int
    results: list[DetectionResult]
    error_details: list[dict]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_camera_id(raw: Optional[str]) -> Optional[uuid.UUID]:
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except (ValueError, AttributeError):
        return None


async def _process_detection(
    db: AsyncSession, item: DetectionPayload
) -> tuple[DetectionResult, None] | tuple[None, dict]:
    """Register one detection. Returns (result, None) on success or (None, error)."""
    try:
        camera_uuid = _parse_camera_id(item.camera_id)

        # Derive flattened bbox for storage: (x, y, w, h) in normalised coords
        bbox = (item.bbox.cx_norm, item.bbox.cy_norm, item.bbox.w_norm, item.bbox.h_norm)
        position = (item.position.x, item.position.y)

        was_new = False
        existing = await object_service.find_object_by_embedding(db, item.embedding)
        if existing is None:
            was_new = True

        obj = await object_service.register_detection(
            db,
            track_id=str(item.track_id),
            embedding=item.embedding,
            bbox=bbox,
            position=position,
            camera_id=camera_uuid,
            auto_label=item.class_name,
            confidence=item.confidence,
        )

        # The session is committed by get_db after the request, but we need
        # the observation id – flush ensures the id is populated.
        obs = await object_service.get_last_observation(db, obj.id)

        display_name = obj.user_name or obj.auto_label or item.class_name
        result = DetectionResult(
            object_id=str(obj.id),
            observation_id=str(obs.id) if obs else "",
            is_new_object=was_new,
            display_name=display_name,
        )

        # Broadcast to WebSocket clients (fire-and-forget)
        if obs:
            obs_data: dict[str, Any] = {
                "object_id": str(obj.id),
                "observation_id": str(obs.id),
                "display_name": display_name,
                "class_name": item.class_name,
                "confidence": item.confidence,
                "position_x": obs.position_x,
                "position_y": obs.position_y,
                "bbox_x": obs.bbox_x,
                "bbox_y": obs.bbox_y,
                "bbox_w": obs.bbox_w,
                "bbox_h": obs.bbox_h,
                "timestamp": obs.timestamp.isoformat() if obs.timestamp else None,
                "camera_id": item.camera_id,
                "is_new_object": was_new,
            }
            import asyncio
            asyncio.create_task(broadcast_observation(obs_data))

        return result, None

    except Exception as exc:
        return None, {"track_id": item.track_id, "class_name": item.class_name, "error": str(exc)}


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/detect",
    response_model=DetectionResult,
    status_code=status.HTTP_201_CREATED,
    summary="Register a single detection from the vision pipeline",
)
async def detect_single(
    body: DetectionPayload,
    db: AsyncSession = Depends(get_db),
) -> DetectionResult:
    result, error = await _process_detection(db, body)
    if error:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=error)
    return result


@router.post(
    "/detect/batch",
    response_model=BatchResult,
    status_code=status.HTTP_201_CREATED,
    summary="Register a batch of detections from the vision pipeline",
)
async def detect_batch(
    body: DetectionBatchPayload,
    db: AsyncSession = Depends(get_db),
) -> BatchResult:
    results: list[DetectionResult] = []
    errors: list[dict] = []

    for item in body.observations:
        result, error = await _process_detection(db, item)
        if result:
            results.append(result)
        else:
            errors.append(error)

    return BatchResult(
        created=len(results),
        errors=len(errors),
        results=results,
        error_details=errors,
    )
