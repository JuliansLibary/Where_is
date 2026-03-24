import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class VoiceCommandRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000, description="Transcribed voice command text")
    audio_base64: Optional[str] = Field(
        None, description="Optional base64-encoded audio for future STT integration"
    )
    session_id: Optional[str] = Field(None, max_length=100)


class IntentResponse(BaseModel):
    intent: str
    confidence: float = Field(ge=0.0, le=1.0)
    slots: dict[str, Any] = {}


class VoiceCommandResponse(BaseModel):
    response_text: str
    intent: str
    slots: dict[str, Any] = {}
    data: dict[str, Any] = {}
    success: bool = True
    processing_time_ms: Optional[int] = None


class VoiceCommandLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timestamp: datetime
    raw_text: str
    intent: Optional[str] = None
    slots: Optional[dict[str, Any]] = None
    response_text: Optional[str] = None
    success: bool
    error_message: Optional[str] = None
    processing_time_ms: Optional[int] = None


class VoiceCommandLogListResponse(BaseModel):
    items: list[VoiceCommandLogResponse]
    total: int
