"""
Configuration for the Where_is vision pipeline.
All settings are loaded from environment variables with sensible defaults.
"""

from __future__ import annotations

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Vision pipeline configuration loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Camera / stream ---
    RTSP_URL: str = "rtsp://localhost:554/stream"
    CAMERA_ID: str  # UUID string, required

    # --- Backend ---
    BACKEND_URL: str = "http://backend:8000/api/v1"

    # --- Frame processing ---
    FRAME_SKIP: int = 2  # Process every Nth frame

    # --- Detection ---
    DETECTION_CONFIDENCE: float = 0.5
    YOLO_MODEL: str = "yolov8n.pt"

    # --- Embedding ---
    CLIP_MODEL: str = "openai/clip-vit-base-patch32"
    EMBEDDING_SIMILARITY_THRESHOLD: float = 0.85

    # --- Tracking ---
    MAX_DISAPPEARED_FRAMES: int = 30

    # --- Room geometry ---
    ROOM_WIDTH_M: float = 5.0
    ROOM_HEIGHT_M: float = 4.0

    # --- Testing ---
    MOCK_MODE: bool = False  # Generate synthetic frames instead of reading RTSP

    # --- Webcam (local device, alternative to RTSP) ---
    WEBCAM_MODE: bool = False   # Use local webcam instead of RTSP
    WEBCAM_DEVICE_ID: int = 0   # OpenCV device index (0 = default webcam)

    @field_validator("FRAME_SKIP")
    @classmethod
    def frame_skip_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("FRAME_SKIP must be >= 1")
        return v

    @field_validator("DETECTION_CONFIDENCE")
    @classmethod
    def confidence_range(cls, v: float) -> float:
        if not 0.0 < v < 1.0:
            raise ValueError("DETECTION_CONFIDENCE must be in (0, 1)")
        return v

    @field_validator("EMBEDDING_SIMILARITY_THRESHOLD")
    @classmethod
    def similarity_range(cls, v: float) -> float:
        if not 0.0 < v <= 1.0:
            raise ValueError("EMBEDDING_SIMILARITY_THRESHOLD must be in (0, 1]")
        return v

    @field_validator("MAX_DISAPPEARED_FRAMES")
    @classmethod
    def max_disappeared_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("MAX_DISAPPEARED_FRAMES must be >= 1")
        return v
