"""Pydantic schemas package."""

from app.schemas.object import (
    ObjectCreate,
    ObjectUpdate,
    ObjectNameRequest,
    ObjectResponse,
    ObjectDetail,
    ObjectListResponse,
    CategoryBrief,
    ObservationBrief,
)
from app.schemas.observation import (
    ObservationCreate,
    ObservationBatchCreate,
    ObservationBatchItem,
    ObservationResponse,
    ObservationWithObject,
    RecentObservationsResponse,
)
from app.schemas.voice import (
    VoiceCommandRequest,
    VoiceCommandResponse,
    IntentResponse,
    VoiceCommandLogResponse,
    VoiceCommandLogListResponse,
)
from app.schemas.camera import (
    CameraCreate,
    CameraUpdate,
    CalibrationUpdate,
    CameraResponse,
    CameraListResponse,
)

__all__ = [
    "ObjectCreate",
    "ObjectUpdate",
    "ObjectNameRequest",
    "ObjectResponse",
    "ObjectDetail",
    "ObjectListResponse",
    "CategoryBrief",
    "ObservationBrief",
    "ObservationCreate",
    "ObservationBatchCreate",
    "ObservationBatchItem",
    "ObservationResponse",
    "ObservationWithObject",
    "RecentObservationsResponse",
    "VoiceCommandRequest",
    "VoiceCommandResponse",
    "IntentResponse",
    "VoiceCommandLogResponse",
    "VoiceCommandLogListResponse",
    "CameraCreate",
    "CameraUpdate",
    "CalibrationUpdate",
    "CameraResponse",
    "CameraListResponse",
]
