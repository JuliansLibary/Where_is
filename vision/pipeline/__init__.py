"""
Where_is vision pipeline package.

Exposes the primary public interfaces so callers can import directly from
``vision.pipeline`` without traversing the submodule hierarchy.
"""

from .config import Settings
from .detector import Detection, ObjectDetector, TRACKED_CLASSES
from .embedder import ObjectEmbedder
from .ingestion import FrameIngestion
from .position import PositionMapper
from .publisher import BackendPublisher
from .tracker import ObjectTracker, TrackedObject

__all__ = [
    "Settings",
    "Detection",
    "ObjectDetector",
    "TRACKED_CLASSES",
    "ObjectEmbedder",
    "FrameIngestion",
    "PositionMapper",
    "BackendPublisher",
    "ObjectTracker",
    "TrackedObject",
]
