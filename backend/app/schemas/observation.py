import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ObservationCreate(BaseModel):
    object_id: uuid.UUID
    timestamp: Optional[datetime] = None
    position_x: Optional[float] = None
    position_y: Optional[float] = None
    bbox_x: Optional[float] = Field(None, ge=0)
    bbox_y: Optional[float] = Field(None, ge=0)
    bbox_w: Optional[float] = Field(None, ge=0)
    bbox_h: Optional[float] = Field(None, ge=0)
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    camera_id: Optional[uuid.UUID] = None
    snapshot_path: Optional[str] = Field(None, max_length=500)


class ObservationBatchItem(BaseModel):
    """Single item in a batch observation upload from the vision pipeline."""

    object_id: uuid.UUID
    timestamp: Optional[datetime] = None
    position_x: Optional[float] = None
    position_y: Optional[float] = None
    bbox_x: Optional[float] = None
    bbox_y: Optional[float] = None
    bbox_w: Optional[float] = None
    bbox_h: Optional[float] = None
    confidence: Optional[float] = None
    camera_id: Optional[uuid.UUID] = None
    snapshot_path: Optional[str] = None


class ObservationBatchCreate(BaseModel):
    observations: list[ObservationBatchItem] = Field(..., min_length=1, max_length=500)


class ObservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    object_id: uuid.UUID
    timestamp: datetime
    position_x: Optional[float] = None
    position_y: Optional[float] = None
    bbox_x: Optional[float] = None
    bbox_y: Optional[float] = None
    bbox_w: Optional[float] = None
    bbox_h: Optional[float] = None
    confidence: Optional[float] = None
    camera_id: Optional[uuid.UUID] = None
    snapshot_path: Optional[str] = None


class ObservationWithObject(ObservationResponse):
    """Observation enriched with minimal object metadata."""

    object_user_name: Optional[str] = None
    object_auto_label: Optional[str] = None
    object_is_active: bool = True


class RecentObservationsResponse(BaseModel):
    items: list[ObservationWithObject]
    total: int
    since_seconds: int
