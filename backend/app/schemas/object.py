import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ── Category (lightweight, used inside object responses) ─────────────────────

class CategoryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    icon: Optional[str] = None


# ── Observation (lightweight, used inside object responses) ──────────────────

class ObservationBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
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


# ── Object schemas ───────────────────────────────────────────────────────────

class ObjectCreate(BaseModel):
    user_name: Optional[str] = Field(None, max_length=255)
    auto_label: Optional[str] = Field(None, max_length=100)
    category_id: Optional[int] = None
    track_id: Optional[str] = Field(None, max_length=100)


class ObjectUpdate(BaseModel):
    user_name: Optional[str] = Field(None, max_length=255)
    auto_label: Optional[str] = Field(None, max_length=100)
    category_id: Optional[int] = None
    is_active: Optional[bool] = None
    track_id: Optional[str] = Field(None, max_length=100)


class ObjectNameRequest(BaseModel):
    user_name: str = Field(..., min_length=1, max_length=255)


class ObjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_name: Optional[str] = None
    auto_label: Optional[str] = None
    category_id: Optional[int] = None
    category: Optional[CategoryBrief] = None
    is_active: bool
    track_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    # Enriched fields (computed at query time)
    is_currently_visible: bool = False
    observation_count: int = 0
    last_observation: Optional[ObservationBrief] = None


class ObjectDetail(ObjectResponse):
    """Extended response including embedding count."""

    embedding_count: int = 0


class ObjectListResponse(BaseModel):
    items: list[ObjectResponse]
    total: int
    page: int
    page_size: int
