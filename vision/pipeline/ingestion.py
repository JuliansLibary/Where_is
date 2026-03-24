"""
Frame ingestion from RTSP stream or synthetic mock source.

Handles:
- Real RTSP capture with automatic reconnection and exponential backoff
- Mock mode: generates synthetic BGR frames with moving colored rectangles
- Buffer draining so the pipeline always works with the latest frame
"""

from __future__ import annotations

import random
import time
from threading import Event, Lock, Thread
from typing import Optional

import cv2
import numpy as np
from loguru import logger


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_INITIAL_BACKOFF_S: float = 5.0
_MAX_BACKOFF_S: float = 60.0
_FRAME_W: int = 640
_FRAME_H: int = 480
_MOCK_FPS: float = 25.0
_MOCK_NUM_OBJECTS: int = 4


# ---------------------------------------------------------------------------
# Mock frame generator
# ---------------------------------------------------------------------------

class _MockObject:
    """A colored rectangle that moves around a synthetic frame."""

    def __init__(self, frame_w: int, frame_h: int) -> None:
        self._fw = frame_w
        self._fh = frame_h
        self.w = random.randint(40, 100)
        self.h = random.randint(40, 100)
        self.x = float(random.randint(0, frame_w - self.w))
        self.y = float(random.randint(0, frame_h - self.h))
        self.vx = random.uniform(-3.0, 3.0)
        self.vy = random.uniform(-3.0, 3.0)
        self.color = (
            random.randint(50, 255),
            random.randint(50, 255),
            random.randint(50, 255),
        )

    def step(self) -> None:
        self.x += self.vx
        self.y += self.vy
        if self.x < 0 or self.x + self.w > self._fw:
            self.vx *= -1
            self.x = max(0.0, min(self.x, float(self._fw - self.w)))
        if self.y < 0 or self.y + self.h > self._fh:
            self.vy *= -1
            self.y = max(0.0, min(self.y, float(self._fh - self.h)))


def _generate_mock_frame(
    objects: list[_MockObject], frame_w: int, frame_h: int
) -> np.ndarray:
    """Render a single mock frame."""
    frame = np.zeros((frame_h, frame_w, 3), dtype=np.uint8)
    # Gradient background
    for row in range(frame_h):
        frame[row, :] = (
            int(20 + 30 * row / frame_h),
            int(20 + 20 * row / frame_h),
            int(40 + 10 * row / frame_h),
        )
    for obj in objects:
        x1 = int(obj.x)
        y1 = int(obj.y)
        x2 = x1 + obj.w
        y2 = y1 + obj.h
        cv2.rectangle(frame, (x1, y1), (x2, y2), obj.color, -1)
        obj.step()
    return frame


# ---------------------------------------------------------------------------
# Main ingestion class
# ---------------------------------------------------------------------------

class FrameIngestion:
    """
    Captures frames from an RTSP stream (or a mock generator).

    A background thread continuously reads frames into a 1-slot buffer so
    the caller always receives the most recent frame without lag.
    """

    def __init__(
        self,
        rtsp_url: str,
        mock_mode: bool = False,
        webcam_mode: bool = False,
        webcam_device_id: int = 0,
    ) -> None:
        self._rtsp_url = rtsp_url
        self._mock_mode = mock_mode
        self._webcam_mode = webcam_mode
        self._webcam_device_id = webcam_device_id

        self._lock: Lock = Lock()
        self._latest_frame: Optional[np.ndarray] = None
        self._stop_event: Event = Event()
        self._thread: Optional[Thread] = None
        self._cap: Optional[cv2.VideoCapture] = None

        if mock_mode:
            logger.info("FrameIngestion: running in MOCK mode")
            self._mock_objects = [
                _MockObject(_FRAME_W, _FRAME_H) for _ in range(_MOCK_NUM_OBJECTS)
            ]
            self._thread = Thread(target=self._mock_loop, daemon=True, name="mock-ingestion")
        elif webcam_mode:
            logger.info("FrameIngestion: using local webcam (device {})", webcam_device_id)
            self._thread = Thread(target=self._webcam_loop, daemon=True, name="webcam-ingestion")
        else:
            logger.info("FrameIngestion: connecting to RTSP stream {}", rtsp_url)
            self._thread = Thread(target=self._rtsp_loop, daemon=True, name="rtsp-ingestion")

        self._thread.start()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_frame(self) -> Optional[np.ndarray]:
        """Return the latest frame (BGR) or None if none is available yet."""
        with self._lock:
            if self._latest_frame is None:
                return None
            return self._latest_frame.copy()

    def release(self) -> None:
        """Signal background thread to stop and release resources."""
        logger.debug("FrameIngestion.release() called")
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=10.0)
        if not self._mock_mode and self._cap is not None:
            self._cap.release()
            self._cap = None
        logger.info("FrameIngestion released")

    # ------------------------------------------------------------------
    # Background loops
    # ------------------------------------------------------------------

    def _webcam_loop(self) -> None:
        """Capture frames from a local webcam device."""
        cap = cv2.VideoCapture(self._webcam_device_id)
        if not cap.isOpened():
            logger.error(
                "FrameIngestion: could not open webcam device {}", self._webcam_device_id
            )
            return

        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        logger.info(
            "FrameIngestion: webcam {} opened ({}x{})",
            self._webcam_device_id,
            int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )

        consecutive_failures = 0
        while not self._stop_event.is_set():
            ret, frame = cap.read()
            if not ret or frame is None:
                consecutive_failures += 1
                if consecutive_failures >= 30:
                    logger.error("FrameIngestion: webcam read failed 30 times, stopping")
                    break
                time.sleep(0.05)
                continue
            consecutive_failures = 0
            with self._lock:
                self._latest_frame = frame

        cap.release()
        logger.info("FrameIngestion: webcam released")

    def _mock_loop(self) -> None:
        """Generate synthetic frames at ~_MOCK_FPS."""
        interval = 1.0 / _MOCK_FPS
        while not self._stop_event.is_set():
            frame = _generate_mock_frame(self._mock_objects, _FRAME_W, _FRAME_H)
            with self._lock:
                self._latest_frame = frame
            time.sleep(interval)

    def _rtsp_loop(self) -> None:
        """Continuously read frames from RTSP with reconnection backoff."""
        backoff = _INITIAL_BACKOFF_S
        while not self._stop_event.is_set():
            connected = self._connect()
            if not connected:
                logger.warning(
                    "FrameIngestion: could not open stream, retrying in {:.1f}s", backoff
                )
                self._stop_event.wait(timeout=backoff)
                backoff = min(backoff * 2, _MAX_BACKOFF_S)
                continue

            logger.info("FrameIngestion: stream opened successfully")
            backoff = _INITIAL_BACKOFF_S  # reset after successful connect
            consecutive_failures = 0

            while not self._stop_event.is_set():
                if self._cap is None:
                    break

                # Drain stale frames in the OS/codec buffer so we get
                # the most recent one.  On most backends a single grab()
                # call is sufficient; we try a small burst.
                for _ in range(4):
                    grabbed = self._cap.grab()
                    if not grabbed:
                        break

                ret, frame = self._cap.retrieve()
                if not ret or frame is None or frame.size == 0:
                    consecutive_failures += 1
                    if consecutive_failures >= 10:
                        logger.warning(
                            "FrameIngestion: {} consecutive read failures, reconnecting",
                            consecutive_failures,
                        )
                        break
                    time.sleep(0.05)
                    continue

                consecutive_failures = 0
                with self._lock:
                    self._latest_frame = frame

            # Stream dropped – tear down and retry
            if self._cap is not None:
                self._cap.release()
                self._cap = None

            if not self._stop_event.is_set():
                logger.warning(
                    "FrameIngestion: stream lost, reconnecting in {:.1f}s", backoff
                )
                self._stop_event.wait(timeout=backoff)
                backoff = min(backoff * 2, _MAX_BACKOFF_S)

    def _connect(self) -> bool:
        """Attempt to open the RTSP capture.  Returns True on success."""
        try:
            cap = cv2.VideoCapture(self._rtsp_url, cv2.CAP_FFMPEG)
            # Give RTSP a moment to negotiate
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if not cap.isOpened():
                cap.release()
                return False
            # Verify at least one frame is readable
            ret, frame = cap.read()
            if not ret or frame is None:
                cap.release()
                return False
            with self._lock:
                self._latest_frame = frame
            self._cap = cap
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error("FrameIngestion: exception during connect: {}", exc)
            return False
