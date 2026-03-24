"""
YOLOv8-based object detector for the Where_is vision pipeline.

Filters out persons (privacy) and restricts results to a curated list of
household / everyday COCO object classes relevant to the tracking use-case.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from loguru import logger

# ---------------------------------------------------------------------------
# COCO classes we care about (household / everyday objects, no persons)
# ---------------------------------------------------------------------------

TRACKED_CLASSES: frozenset[str] = frozenset(
    {
        "backpack",
        "umbrella",
        "handbag",
        "suitcase",
        "bottle",
        "cup",
        "fork",
        "knife",
        "spoon",
        "bowl",
        "banana",
        "apple",
        "sandwich",
        "orange",
        "book",
        "clock",
        "vase",
        "scissors",
        "teddy bear",
        "hair drier",
        "toothbrush",
        "cell phone",
        "laptop",
        "mouse",
        "remote",
        "keyboard",
        "tv",
        "microwave",
        "oven",
        "toaster",
        "sink",
        "refrigerator",
        "chair",
    }
)

# Explicit deny-list (privacy)
EXCLUDED_CLASSES: frozenset[str] = frozenset({"person"})


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class Detection:
    """
    A single detection produced by the detector before tracking assignment.

    bbox_norm  – (x, y, w, h) normalised to [0, 1] (centre-x, centre-y, w, h)
    bbox_pixels – (x1, y1, x2, y2) absolute pixel coordinates (top-left, bottom-right)
    track_id   – None at this stage; filled in by the tracker
    """

    class_name: str
    confidence: float
    frame_w: int
    frame_h: int

    # Normalised bbox (cx, cy, w, h)
    bbox_norm: tuple[float, float, float, float] = field(default=(0.0, 0.0, 0.0, 0.0))

    # Absolute pixel bbox (x1, y1, x2, y2)
    bbox_pixels: tuple[int, int, int, int] = field(default=(0, 0, 0, 0))

    # Filled in by tracker later
    track_id: Optional[int] = None

    @property
    def center_norm(self) -> tuple[float, float]:
        """Normalised (cx, cy) of the detection."""
        cx, cy, _, _ = self.bbox_norm
        return cx, cy


# ---------------------------------------------------------------------------
# Detector
# ---------------------------------------------------------------------------

class ObjectDetector:
    """
    Wraps a YOLOv8 model and exposes a simple ``detect()`` interface.

    The model is loaded on construction.  Any failure during loading raises
    immediately so the caller can decide whether to abort or fall back.
    """

    def __init__(
        self,
        model_name: str = "yolov8n.pt",
        confidence: float = 0.5,
        device: str = "cpu",
    ) -> None:
        self._confidence = confidence
        self._device = device
        self._model_name = model_name
        self._model = self._load_model(model_name, device)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """
        Run inference on *frame* (BGR, HxWx3 uint8).

        Returns a list of :class:`Detection` objects for the relevant classes,
        with persons and unknown classes filtered out.
        """
        if frame is None or frame.size == 0:
            logger.warning("ObjectDetector.detect(): received empty/null frame, skipping")
            return []

        frame_h, frame_w = frame.shape[:2]

        try:
            results = self._model(
                frame,
                conf=self._confidence,
                device=self._device,
                verbose=False,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("ObjectDetector: inference failed: {}", exc)
            return []

        detections: list[Detection] = []

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue

            for box in boxes:
                cls_id = int(box.cls[0].item())
                class_name: str = result.names.get(cls_id, "unknown").lower()

                # --- Privacy / relevance filter ---
                if class_name in EXCLUDED_CLASSES:
                    continue
                if class_name not in TRACKED_CLASSES:
                    continue

                conf = float(box.conf[0].item())

                # Absolute pixel coordinates (xyxy)
                x1, y1, x2, y2 = (int(v) for v in box.xyxy[0].tolist())
                # Clamp to frame bounds
                x1 = max(0, min(x1, frame_w - 1))
                y1 = max(0, min(y1, frame_h - 1))
                x2 = max(0, min(x2, frame_w - 1))
                y2 = max(0, min(y2, frame_h - 1))

                # Normalised (cx, cy, w, h)
                cx = ((x1 + x2) / 2.0) / frame_w
                cy = ((y1 + y2) / 2.0) / frame_h
                nw = (x2 - x1) / frame_w
                nh = (y2 - y1) / frame_h

                detections.append(
                    Detection(
                        class_name=class_name,
                        confidence=conf,
                        frame_w=frame_w,
                        frame_h=frame_h,
                        bbox_norm=(cx, cy, nw, nh),
                        bbox_pixels=(x1, y1, x2, y2),
                    )
                )

        logger.debug(
            "ObjectDetector: {} detections (after filter) in {}x{} frame",
            len(detections),
            frame_w,
            frame_h,
        )
        return detections

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _load_model(model_name: str, device: str):  # type: ignore[return]
        """Load the YOLOv8 model, raising on failure."""
        try:
            from ultralytics import YOLO  # local import to allow mocking in tests

            logger.info("Loading YOLO model '{}' on device '{}'", model_name, device)
            model = YOLO(model_name)
            model.to(device)
            logger.info("YOLO model loaded successfully")
            return model
        except Exception as exc:
            logger.critical("Failed to load YOLO model '{}': {}", model_name, exc)
            raise
