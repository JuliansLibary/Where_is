import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class CameraCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    rtsp_url: Optional[str] = Field(None, max_length=500)
    room_name: Optional[str] = Field(None, max_length=100)
    calibration_params: Optional[dict[str, Any]] = None
    is_active: bool = True


class CameraUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    rtsp_url: Optional[str] = Field(None, max_length=500)
    room_name: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None


class CalibrationUpdate(BaseModel):
    calibration_params: dict[str, Any] = Field(
        ...,
        description=(
            "Homography matrix and related calibration data. "
            "Expected keys: 'homography_matrix' (3x3 list), "
            "'image_width', 'image_height', 'room_width_m', 'room_height_m'."
        ),
    )


class CameraResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    rtsp_url: Optional[str] = None
    room_name: Optional[str] = None
    calibration_params: Optional[dict[str, Any]] = None
    is_active: bool
    created_at: datetime


class CameraListResponse(BaseModel):
    items: list[CameraResponse]
    total: int
