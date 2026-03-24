"""
Where_is Vision Pipeline – entry point.

Pipeline stages
---------------
RTSP camera / mock frames
    → FrameIngestion          (background thread, always-latest-frame buffer)
    → ObjectDetector          (YOLOv8, every FRAME_SKIP frames)
    → ObjectTracker           (ByteTrack-style IoU tracker)
    → ObjectEmbedder          (CLIP, cached per track, refresh every 30 frames)
    → PositionMapper          (homography or normalised coords)
    → BackendPublisher        (async httpx, circuit-breaker, in-memory buffer)

Operational characteristics
----------------------------
- Graceful shutdown on SIGTERM / SIGINT (asyncio signal handlers)
- FPS and detection count logged every 30 seconds
- All log output via loguru (structured, coloured in development)
"""

from __future__ import annotations

import asyncio
import signal
import sys
import time
from typing import Optional

import numpy as np
from loguru import logger

from .config import Settings
from .detector import ObjectDetector
from .embedder import ObjectEmbedder
from .ingestion import FrameIngestion
from .position import PositionMapper
from .publisher import BackendPublisher
from .tracker import ObjectTracker


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def _configure_logging() -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level="INFO",
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> – "
            "<level>{message}</level>"
        ),
        colorize=True,
        enqueue=True,  # thread-safe
    )
    logger.add(
        "vision_pipeline.log",
        level="DEBUG",
        rotation="50 MB",
        retention="7 days",
        compression="gz",
        enqueue=True,
    )


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

class _Metrics:
    """Rolling FPS and detection counter for periodic reporting."""

    def __init__(self, report_interval_s: float = 30.0) -> None:
        self._interval = report_interval_s
        self._frame_count: int = 0
        self._detection_count: int = 0
        self._publish_count: int = 0
        self._last_report: float = time.monotonic()

    def record_frame(self) -> None:
        self._frame_count += 1

    def record_detections(self, n: int) -> None:
        self._detection_count += n

    def record_publishes(self, n: int) -> None:
        self._publish_count += n

    def maybe_report(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_report
        if elapsed < self._interval:
            return
        fps = self._frame_count / elapsed if elapsed > 0 else 0.0
        dps = self._detection_count / elapsed if elapsed > 0 else 0.0
        logger.info(
            "Metrics | FPS: {:.1f} | detections/s: {:.2f} | published: {} in last {:.0f}s",
            fps,
            dps,
            self._publish_count,
            elapsed,
        )
        self._frame_count = 0
        self._detection_count = 0
        self._publish_count = 0
        self._last_report = now


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

class VisionPipeline:
    """
    Orchestrates all pipeline components.

    Usage::

        pipeline = VisionPipeline(settings)
        await pipeline.run()          # blocks until shutdown signal
    """

    def __init__(self, settings: Settings) -> None:
        self._cfg = settings
        self._stop_event = asyncio.Event()
        self._metrics = _Metrics(report_interval_s=30.0)

        # Determine compute device
        try:
            import torch
            self._device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            self._device = "cpu"
        logger.info("VisionPipeline: using device '{}'", self._device)

        # ---- Instantiate components ----
        logger.info("Initialising FrameIngestion …")
        self._ingestion = FrameIngestion(
            rtsp_url=self._cfg.RTSP_URL,
            mock_mode=self._cfg.MOCK_MODE,
            webcam_mode=self._cfg.WEBCAM_MODE,
            webcam_device_id=self._cfg.WEBCAM_DEVICE_ID,
        )

        logger.info("Initialising ObjectDetector …")
        self._detector = ObjectDetector(
            model_name=self._cfg.YOLO_MODEL,
            confidence=self._cfg.DETECTION_CONFIDENCE,
            device=self._device,
        )

        logger.info("Initialising ObjectTracker …")
        self._tracker = ObjectTracker(
            max_disappeared=self._cfg.MAX_DISAPPEARED_FRAMES,
        )

        logger.info("Initialising ObjectEmbedder (lazy load) …")
        self._embedder = ObjectEmbedder(
            model_name=self._cfg.CLIP_MODEL,
            device=self._device,
        )

        logger.info("Initialising PositionMapper …")
        self._mapper = PositionMapper(calibration_params=None)
        # Override room dimensions from config
        self._mapper.update_room_dimensions(
            width_m=self._cfg.ROOM_WIDTH_M,
            height_m=self._cfg.ROOM_HEIGHT_M,
        )

        logger.info("Initialising BackendPublisher …")
        self._publisher = BackendPublisher(
            backend_url=self._cfg.BACKEND_URL,
            camera_id=self._cfg.CAMERA_ID,
        )

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------

    async def run(self) -> None:
        """Start the async pipeline loop and block until shutdown."""
        await self._publisher.start()
        self._register_signals()

        logger.info(
            "VisionPipeline started | camera_id={} | mock={}",
            self._cfg.CAMERA_ID,
            self._cfg.MOCK_MODE,
        )

        try:
            await self._loop()
        except asyncio.CancelledError:
            logger.info("VisionPipeline: main loop cancelled")
        finally:
            logger.info("VisionPipeline: shutting down …")
            self._ingestion.release()
            await self._publisher.close()
            logger.info("VisionPipeline: shutdown complete")

    # ------------------------------------------------------------------
    # Signal handling
    # ------------------------------------------------------------------

    def _register_signals(self) -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(sig, self._handle_signal)
            except (NotImplementedError, RuntimeError):
                # Windows / some environments don't support add_signal_handler
                signal.signal(sig, lambda s, f: self._handle_signal())

    def _handle_signal(self) -> None:
        logger.info("VisionPipeline: received shutdown signal")
        self._stop_event.set()

    # ------------------------------------------------------------------
    # Main async loop
    # ------------------------------------------------------------------

    async def _loop(self) -> None:
        frame_counter: int = 0

        while not self._stop_event.is_set():
            frame = self._ingestion.get_frame()

            if frame is None:
                # No frame yet – back-off briefly to avoid busy-wait
                await asyncio.sleep(0.05)
                continue

            frame_counter += 1
            self._metrics.record_frame()

            # -- Detection runs every FRAME_SKIP frames --
            if frame_counter % self._cfg.FRAME_SKIP != 0:
                await asyncio.sleep(0)  # yield to event loop
                self._metrics.maybe_report()
                continue

            frame_h, frame_w = frame.shape[:2]

            # ---- Stage 1: Detection ----
            detections = await asyncio.get_event_loop().run_in_executor(
                None, self._detector.detect, frame
            )
            self._metrics.record_detections(len(detections))

            # ---- Stage 2: Tracking ----
            tracked_objects = await asyncio.get_event_loop().run_in_executor(
                None, self._tracker.update, detections, frame
            )

            if not tracked_objects:
                self._metrics.maybe_report()
                await asyncio.sleep(0)
                continue

            # ---- Stage 3: Embed + map + publish (per tracked object) ----
            observations: list[dict] = []

            active_track_ids = {t.track_id for t in tracked_objects}
            self._embedder.evict_stale(active_track_ids)

            for obj in tracked_objects:
                embedding = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda o=obj: self._embedder.embed(
                        frame,
                        o.bbox_pixels,
                        track_id=o.track_id,
                        frame_number=frame_counter,
                    ),
                )

                # ---- Stage 4: Position mapping ----
                cx_px = (obj.bbox_pixels[0] + obj.bbox_pixels[2]) / 2.0
                cy_px = (obj.bbox_pixels[1] + obj.bbox_pixels[3]) / 2.0
                position = self._mapper.map(cx_px, cy_px, frame_w, frame_h)

                bbox_dict = {
                    "x1": obj.bbox_pixels[0],
                    "y1": obj.bbox_pixels[1],
                    "x2": obj.bbox_pixels[2],
                    "y2": obj.bbox_pixels[3],
                    "cx_norm": float(obj.bbox_norm[0]),
                    "cy_norm": float(obj.bbox_norm[1]),
                    "w_norm": float(obj.bbox_norm[2]),
                    "h_norm": float(obj.bbox_norm[3]),
                }

                obs = {
                    "camera_id": self._cfg.CAMERA_ID,
                    "track_id": obj.track_id,
                    "class_name": obj.class_name,
                    "confidence": round(obj.confidence, 4),
                    "embedding": embedding.tolist(),
                    "bbox": bbox_dict,
                    "position": {
                        "x": round(position[0], 4),
                        "y": round(position[1], 4),
                    },
                    "timestamp": time.time(),
                    "is_new_track": obj.is_new,
                    "track_age": obj.age,
                }
                observations.append(obs)

            # ---- Stage 5: Publish batch ----
            if observations:
                await self._publisher.publish_batch(observations)
                self._metrics.record_publishes(len(observations))
                logger.debug(
                    "Published {} observations (frame {})",
                    len(observations),
                    frame_counter,
                )

            self._metrics.maybe_report()

            # Yield control to allow other coroutines / signal handlers to run
            await asyncio.sleep(0)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def _async_main() -> None:
    _configure_logging()
    logger.info("Where_is Vision Pipeline starting …")

    try:
        settings = Settings()  # type: ignore[call-arg]
    except Exception as exc:
        logger.critical("Failed to load configuration: {}", exc)
        sys.exit(1)

    logger.info(
        "Config | RTSP={} | CAMERA_ID={} | BACKEND={} | FRAME_SKIP={} | MOCK={}",
        settings.RTSP_URL,
        settings.CAMERA_ID,
        settings.BACKEND_URL,
        settings.FRAME_SKIP,
        settings.MOCK_MODE,
    )

    pipeline = VisionPipeline(settings)
    await pipeline.run()


def main() -> None:
    """Synchronous wrapper used by the Dockerfile CMD / console_scripts."""
    asyncio.run(_async_main())


if __name__ == "__main__":
    main()
